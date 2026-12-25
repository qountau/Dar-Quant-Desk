"""PROGRAM AUDIT PHASE 2 — owner risk-mandate guard unit tests (2026-12-24).

Owner order under test: the approved risk mandate is authoritative;
persisted/stale/invalid values fail closed; the system never silently
weakens risk controls; rejections carry source/timestamp/reason/actor;
the mandate itself is NEVER altered.

OFFLINE evidence (mandate §7): pure configuration-layer tests, no broker.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from nexus_scalp.configuration.mandate_guard import (
    effective_mandate_report,
    enforce_app_config_risk,
    mandate_ceilings,
    recent_rejections,
    screen_risk_updates,
    validate_risk_value,
)


@pytest.fixture(autouse=True)
def _isolated_journal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    journal = tmp_path / "rejections.jsonl"
    monkeypatch.setenv("NEXUS_MANDATE_REJECTION_LOG", str(journal))
    return journal


LOOSER_CASES = [
    ("risk.risk_per_trade_pct", 0.26),
    ("risk.daily_loss_budget_pct", 1.01),
    ("risk.max_account_drawdown_pct", 5.01),
    ("risk.max_aggregate_open_risk_pct", 0.76),
    ("risk.max_effective_portfolio_leverage", 2.01),
    ("risk.max_concurrent_positions", 4),
    ("risk.max_entries_per_symbol_per_eat_day", 3),
    ("risk.max_entries_per_eat_day", 7),
]


class TestLooserThanMandateFailsClosed:
    @pytest.mark.parametrize(("key", "value"), LOOSER_CASES)
    def test_every_mandate_field_refuses_looser_values(self, key: str, value) -> None:
        verdict = validate_risk_value(key, value)
        assert verdict.accepted is False
        assert verdict.reason == "LOOSER_THAN_OWNER_MANDATE"
        assert verdict.effective_value == mandate_ceilings()[key.split(".", 1)[1]]

    def test_stricter_values_are_accepted(self) -> None:
        assert validate_risk_value("risk.risk_per_trade_pct", 0.1).accepted is True
        assert validate_risk_value("risk.daily_loss_budget_pct", 0.5).accepted is True
        assert validate_risk_value("risk.max_concurrent_positions", 2).accepted is True
        assert validate_risk_value("risk.max_entries_per_eat_day", 1).accepted is True

    def test_exact_mandate_values_are_accepted(self) -> None:
        ceilings = mandate_ceilings()
        for key, value in LOOSER_CASES:
            field = key.split(".", 1)[1]
            verdict = validate_risk_value(key, ceilings[field])
            assert verdict.accepted is True, key


class TestInvalidValuesFailClosed:
    @pytest.mark.parametrize("bad", ["abc", None, float("nan"), float("inf"), -1.0, 0.0, True])
    def test_garbage_nonpositive_and_bool_are_refused(self, bad) -> None:
        verdict = validate_risk_value("risk.risk_per_trade_pct", bad)
        assert verdict.accepted is False

    def test_wrong_timezone_refused_and_mandate_timezone_accepted(self) -> None:
        assert validate_risk_value("risk.risk_day_timezone", "UTC").accepted is False
        assert validate_risk_value("risk.risk_day_timezone", "africa/dar_es_salaam").accepted is True

    def test_stop_loss_disable_refused(self) -> None:
        assert validate_risk_value("risk.enforce_stop_loss", False).accepted is False
        assert validate_risk_value("risk.enforce_stop_loss", True).accepted is True

    def test_min_lot_override_refused_by_owner_mandate_yaml(self) -> None:
        # configs/dar_quant_desk_mandate.yaml:90 minimum_lot_must_not_override_risk_limit: true
        assert validate_risk_value("risk.allow_min_lot_risk_override", True).accepted is False
        assert validate_risk_value("risk.allow_min_lot_risk_override", False).accepted is True

    def test_unknown_risk_field_refused_nonrisk_untouched(self) -> None:
        assert validate_risk_value("risk.invented_limit", 1).accepted is False
        assert validate_risk_value("risk.invented_limit", 1).reason == "UNKNOWN_RISK_FIELD"
        verdict = validate_risk_value("algo.giveback_arm_r", 1.5)
        assert verdict.accepted is True and verdict.effective_value == 1.5


class TestRejectionRecording:
    def test_rejections_carry_source_timestamp_reason_actor(self, _isolated_journal: Path) -> None:
        _clean, rejections = screen_risk_updates(
            {"risk.risk_per_trade_pct": 1.0}, source="WEB_ALGO_TUNER", actor="web-tuner"
        )
        assert len(rejections) == 1
        entry = rejections[0].to_dict()
        assert entry["source"] == "WEB_ALGO_TUNER"
        assert entry["actor"] == "web-tuner"
        assert entry["reason"] == "LOOSER_THAN_OWNER_MANDATE"
        assert entry["timestamp_utc"].endswith("Z")
        assert entry["attempted_value"] == 1.0
        assert entry["effective_value"] == 0.25
        # durable journal line on disk (survives restart / DB recovery)
        lines = _isolated_journal.read_text(encoding="utf-8").strip().splitlines()
        assert json.loads(lines[-1])["key"] == "risk.risk_per_trade_pct"
        # in-memory ring for runtime diagnostics
        assert any(r["key"] == "risk.risk_per_trade_pct" for r in recent_rejections())

    def test_screen_substitutes_mandate_value_never_absent(self) -> None:
        clean, _rej = screen_risk_updates(
            {"risk.max_aggregate_open_risk_pct": 100.0, "algo.giveback_arm_r": 2.0},
            source="TEST",
            actor="pytest",
        )
        assert clean["risk.max_aggregate_open_risk_pct"] == 0.75  # fail closed TO mandate
        assert clean["algo.giveback_arm_r"] == 2.0  # non-risk untouched


class TestAppConfigBootEnforcement:
    def test_looser_yaml_config_is_clamped_at_ingestion(self) -> None:
        """The live boot path: YAML/env values -> AppConfig.risk -> RiskEngine."""
        from nexus_scalp.configuration.config import AppConfig

        cfg = AppConfig(risk={"risk_per_trade_pct": 0.75, "max_account_drawdown_pct": 50.0})
        rejections = enforce_app_config_risk(cfg, source="YAML_BOOTSTRAP", actor="config_loader")
        assert cfg.risk.risk_per_trade_pct == 0.25
        assert cfg.risk.max_account_drawdown_pct == 5.0
        reasons = {r.reason for r in rejections}
        assert reasons == {"LOOSER_THAN_OWNER_MANDATE"}

    def test_mandate_itself_is_never_altered(self) -> None:
        from nexus_scalp.configuration.mandate import APPROVED_TABLE

        before = dict(APPROVED_TABLE)
        screen_risk_updates({"risk.risk_per_trade_pct": 9.0}, source="T", actor="t")
        assert dict(APPROVED_TABLE) == before
        assert APPROVED_TABLE["risk_per_trade_pct"] == 0.25


class TestRuntimeExposure:
    def test_effective_report_exposes_values_provenance_and_rejections(self) -> None:
        screen_risk_updates({"risk.risk_per_trade_pct": 5.0}, source="EXPOSE", actor="pytest")
        report = effective_mandate_report()
        assert report["mandate_effective"]["risk_per_trade_pct"] == 0.25
        assert "risk_per_trade_pct" in report["mandate_provenance"]
        assert isinstance(report["mandate_divergences"], list)
        assert any(r["source"] == "EXPOSE" for r in report["recent_rejections"])
