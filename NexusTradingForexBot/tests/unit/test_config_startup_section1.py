"""SECTION 1 — Configuration, Settings and Application Startup (2026-12-22).

Pins the Section 1 acceptance criteria at the unit level:

* the effective risk configuration is the OWNER'S approved mandate
  (mandate E) resolved stricter-wins against configs/dar_quant_desk_mandate.yaml,
  with per-value provenance and divergences RECORDED, never silently changed;
* the active instrument universe is DYNAMICALLY DISCOVERED from the broker
  catalogue — a static nine-pair list never silently overrides it, and the
  engine never silently reverts to XAUUSD-only or excludes gold;
* an explicit operator scope (``execution.enabled_symbols``) restricts LOUDLY
  (``OPERATOR_RESTRICTED`` + WARN + report), never silently;
* PAPER is the config default mode (never silent LIVE);
* invalid values are refused atomically; missing env vars leave defaults
  intact; conflicting sources resolve deterministically (env > yaml > default);
* unavailable Grok (xAI) credentials resolve to BLOCKED states — never
  fabricated (mandate F).

Restart/reload persistence is pinned by tests/unit/test_runtime_config_hot_reload.py
and tests/unit/test_runtime_config_partial_edit.py (the same store classes).
All adapters here are FIXTURE stubs — never broker data.
"""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar

import yaml

from nexus_scalp.configuration.config import (
    AppConfig,
    ExecutionConfig,
    GrokConfig,
    RiskConfig,
)
from nexus_scalp.configuration.mandate import (
    APPROVED_TABLE,
    TABLE_LABEL,
    resolve_risk_mandate,
)
from nexus_scalp.configuration.runtime_config import (
    _empty_values,
    build_runtime_configuration,
)
from nexus_scalp.execution import order_manager as om_mod
from nexus_scalp.signals import policy as pol_mod


# ---------------------------------------------------------------------------
# 1. Mandate resolution (mandate E) — stricter-wins, provenance, divergences
# ---------------------------------------------------------------------------
class TestRiskMandateResolution:
    def test_effective_table_matches_owner_mandate(self) -> None:
        eff, prov, div = resolve_risk_mandate()
        assert float(eff["risk_per_trade_pct"]) == 0.25
        assert float(eff["daily_loss_budget_pct"]) == 1.0
        assert float(eff["max_account_drawdown_pct"]) == 5.0
        assert float(eff["max_aggregate_open_risk_pct"]) == 0.75
        assert float(eff["max_effective_portfolio_leverage"]) == 2.0
        assert int(eff["max_concurrent_positions"]) == 3
        assert str(eff["risk_day_timezone"]) == "Africa/Dar_es_Salaam"

    def test_entry_caps_resolve_stricter_wins_and_record_divergence(self) -> None:
        """The prompt table says 30/instr + 10,000/day; the shipped
        configs/dar_quant_desk_mandate.yaml says 2/instr + 6/day. The
        resolver must pick the STRICTER value and RECORD the divergence —
        never silently change either owner source."""
        eff, prov, div = resolve_risk_mandate()
        assert int(eff["max_entries_per_symbol_per_eat_day"]) == 2  # stricter
        assert int(eff["max_entries_per_eat_day"]) == 6  # stricter
        assert "stricter_wins" in prov["max_entries_per_symbol_per_eat_day"]
        assert "stricter_wins" in prov["max_entries_per_eat_day"]
        assert len(div) == 2
        assert any("max_entries_per_symbol_per_eat_day" in d for d in div)
        assert any("max_entries_per_eat_day" in d for d in div)
        # the table label is stable for the report/register
        assert TABLE_LABEL == "approved_mandate_table_2026-12-22"
        assert "max_entries_per_eat_day" in APPROVED_TABLE

    def test_risk_defaults_everywhere_are_the_resolved_mandate(self) -> None:
        """RiskConfig / _empty_values / RiskSnapshot must not drift apart."""
        eff, _p, _d = resolve_risk_mandate()
        rc = RiskConfig()
        assert rc.risk_per_trade_pct == float(eff["risk_per_trade_pct"])
        assert rc.daily_loss_budget_pct == float(eff["daily_loss_budget_pct"])
        assert rc.max_account_drawdown_pct == float(eff["max_account_drawdown_pct"])
        assert rc.max_concurrent_positions == int(eff["max_concurrent_positions"])
        assert rc.max_entries_per_eat_day == int(eff["max_entries_per_eat_day"])
        assert rc.max_entries_per_symbol_per_eat_day == int(
            eff["max_entries_per_symbol_per_eat_day"]
        )
        assert rc.risk_day_timezone == str(eff["risk_day_timezone"])
        ev = _empty_values()
        assert ev["risk.risk_per_trade_pct"] == float(eff["risk_per_trade_pct"])
        assert ev["risk.max_concurrent_positions"] == int(eff["max_concurrent_positions"])
        assert ev["risk.risk_day_timezone"] == str(eff["risk_day_timezone"])

    def test_snapshot_carries_mandate_and_provenance(self) -> None:
        res = build_runtime_configuration(
            version=1, base=None, bootstrap=AppConfig(), updates=None, source="SYSTEM_BOOTSTRAP"
        )
        assert res.errors == []
        snap = res.snapshot
        assert snap.risk.risk_per_trade_pct == 0.25
        assert snap.risk.max_concurrent_positions == 3
        assert snap.risk.risk_day_timezone == "Africa/Dar_es_Salaam"
        prov = snap.field_provenance
        assert prov["risk.risk_per_trade_pct"].startswith("mandate:")
        assert prov["risk.max_entries_per_eat_day"].startswith("mandate:stricter_wins")
        assert prov["execution.enabled_symbols"] == "code_default(empty_scope=full_broker_catalogue)"

    def test_exposure_constant_is_owner_resolved_three(self) -> None:
        assert pol_mod.MAX_TOTAL_EXPOSURE == 3  # mandate E resolved 1-vs-3
        assert om_mod.MAX_TOTAL_EXPOSURE == pol_mod.MAX_TOTAL_EXPOSURE


# ---------------------------------------------------------------------------
# 2. Universe — broker catalogue is the universe (mandate D)
# ---------------------------------------------------------------------------
class TestDynamicUniverse:
    def test_default_scope_is_empty_never_xauusd_only(self) -> None:
        assert ExecutionConfig().enabled_symbols == []
        assert _empty_values()["execution.enabled_symbols"] == ()
        from nexus_scalp.application.live.multi_symbol import owner_universe

        assert owner_universe(None) == []  # the 9-pair fallback is GONE

    def test_discover_enumerates_catalogue_and_restricts_loudly(self) -> None:
        from nexus_scalp.application.live.multi_scanner import MultiInstrumentScanner

        class _Adapter:
            CATALOG: ClassVar[list[str]] = ["EURUSDm", "GBPUSDm", "XAUUSDm"]  # FIXTURE

            def _list_broker_symbols(self):
                return list(self.CATALOG)

            def resolve_symbol(self, name):
                return name[:-1] if name.endswith("m") else name

            def get_symbol_info(self, name):
                return {"digits": 5, "contract_size": 100000, "trade_mode": 4}

        # No scope -> the whole broker catalogue is the universe; gold kept.
        sc = MultiInstrumentScanner(_Adapter())
        rep = sc.discover()
        assert rep["discovered"] == 3 and rep["eligible"] == 3
        assert set(sc.registry) == {"EURUSDm", "GBPUSDm", "XAUUSDm"}
        assert any("XAU" in s.upper() for s in sc.registry)  # gold never excluded

        # Explicit scope -> LOUD restriction (recorded reason + WARN log).
        import logging

        sc2 = MultiInstrumentScanner(_Adapter(), allowlist=["EURUSDm"])
        with _CaplogProbe(logging.WARNING) as lines:
            rep2 = sc2.discover()
        assert rep2["summary"]["restricted_count"] == 2
        assert rep2["ineligible"]["GBPUSDm"] == "OPERATOR_RESTRICTED"
        assert rep2["ineligible"]["XAUUSDm"] == "OPERATOR_RESTRICTED"
        assert rep2["eligible"] == 1
        assert any("scanner.universe.restricted" in ln for ln in lines)  # never silent

    def test_govern_universe_injects_catalogue_into_policy(self) -> None:
        """No silent XAUUSD-only reversion: after governance the policy gate
        admits the broker-resolved universe, gold included."""
        from types import SimpleNamespace

        from nexus_scalp.application.live.multi_scanner import MultiInstrumentScanner
        from nexus_scalp.application.live.scanner_integration import govern_universe

        class _Adapter:
            def _list_broker_symbols(self):
                return ["EURUSDm", "GBPUSDm", "XAUUSDm"]

            def resolve_symbol(self, name):
                return name[:-1] if name.endswith("m") else name

            def get_symbol_info(self, name):
                return {"digits": 5, "contract_size": 100000, "trade_mode": 4}

        engine = SimpleNamespace(
            config=SimpleNamespace(execution=SimpleNamespace(enabled_symbols=[])),
            signal_policy=SimpleNamespace(enabled_symbols=["XAUUSD"]),
            audit=None,
        )
        sc = MultiInstrumentScanner(engine.config and _Adapter())
        rep = govern_universe(engine, sc)
        pol = engine.signal_policy.enabled_symbols
        assert set(pol) == {"EURUSD", "EURUSDm", "GBPUSD", "GBPUSDm", "XAUUSD", "XAUUSDm"}
        assert any("XAU" in s.upper() for s in pol)  # gold present — never excluded
        assert rep["scope_source"] is None  # no silent scope

    def test_structural_gates_stay_legitimate_restrictions(self) -> None:
        from nexus_scalp.application.live.multi_scanner import MultiInstrumentScanner

        class _Adapter:
            def _list_broker_symbols(self):
                return ["GOOD", "DISABLED", "NOINFO"]

            def get_symbol_info(self, name):
                if name == "NOINFO":
                    return None
                info = {"digits": 5, "contract_size": 100000, "trade_mode": 4}
                if name == "DISABLED":
                    # Real adapters compute the explicit gate flag
                    # (trade_mode_ok) — a broker-disabled instrument must be
                    # excluded as a legitimate broker restriction.
                    info["trade_mode_ok"] = False
                return info

        sc = MultiInstrumentScanner(_Adapter())
        rep = sc.discover()
        assert rep["ineligible"].get("DISABLED") == "TRADE_DISABLED"
        assert rep["ineligible"].get("NOINFO") == "NO_SPECS"
        assert rep["eligible"] == 1


# ---------------------------------------------------------------------------
# 3. Provenance (D3), precedence, invalid values, missing env
# ---------------------------------------------------------------------------
class TestProvenanceAndPrecedence:
    def _tmp_yaml(self, tmp_path: Path, data: dict) -> Path:
        p = tmp_path / "live.yaml"
        p.write_text(yaml.safe_dump(data), encoding="utf-8")
        return p

    def test_yaml_env_and_override_sources_are_recorded(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        monkeypatch.delenv("NSE_RISK__RISK_PER_TRADE_PCT", raising=False)
        path = self._tmp_yaml(tmp_path, {"risk": {"risk_per_trade_pct": 0.1}})
        cfg = AppConfig.load_from_yaml(path)
        res = build_runtime_configuration(
            version=1, base=None, bootstrap=cfg, updates={"risk.max_concurrent_positions": 2},
            source="UI",
        )
        prov = res.snapshot.field_provenance
        assert prov["risk.risk_per_trade_pct"] == f"yaml:{path}"
        assert prov["risk.max_concurrent_positions"] == "settings_db_or_ui_override"
        assert prov["risk.daily_loss_budget_pct"].startswith("mandate:")

    def test_conflicting_sources_env_beats_yaml(self, tmp_path: Path, monkeypatch) -> None:
        path = self._tmp_yaml(tmp_path, {"risk": {"risk_per_trade_pct": 0.1}})
        monkeypatch.setenv("NSE_RISK__RISK_PER_TRADE_PCT", "0.2")
        cfg = AppConfig.load_from_yaml(path)
        res = build_runtime_configuration(
            version=1, base=None, bootstrap=cfg, updates=None, source="SYSTEM_BOOTSTRAP"
        )
        snap = res.snapshot
        assert snap.risk.risk_per_trade_pct == 0.2  # env wins deterministically
        assert snap.field_provenance["risk.risk_per_trade_pct"] == (
            "env:NSE_RISK__RISK_PER_TRADE_PCT"
        )

    def test_missing_env_vars_leave_mandate_defaults_intact(self, monkeypatch) -> None:
        monkeypatch.delenv("NSE_RISK__RISK_PER_TRADE_PCT", raising=False)
        res = build_runtime_configuration(
            version=1, base=None, bootstrap=AppConfig(), updates=None, source="SYSTEM_BOOTSTRAP"
        )
        assert res.snapshot.risk.risk_per_trade_pct == 0.25  # mandate default

    def test_invalid_values_are_refused_atomically(self) -> None:
        base = build_runtime_configuration(
            version=1, base=None, bootstrap=AppConfig(), updates=None, source="SYSTEM_BOOTSTRAP"
        ).snapshot
        res = build_runtime_configuration(
            version=2, base=base, updates={"risk.risk_per_trade_pct": -5.0}, source="UI"
        )
        assert res.snapshot is None  # fail closed — never a half-applied config
        assert any("risk.risk_per_trade_pct" in e for e in res.errors)

    def test_mode_default_is_paper_never_silent_live(self) -> None:
        assert ExecutionConfig().mode.value == "PAPER"
        res = build_runtime_configuration(
            version=1, base=None, bootstrap=AppConfig(), updates=None, source="SYSTEM_BOOTSTRAP"
        )
        assert res.snapshot.execution.mode == "PAPER"


# ---------------------------------------------------------------------------
# 4. Grok configuration (mandate F) — BLOCKED, never fabricated
# ---------------------------------------------------------------------------
class TestGrokConfig:
    def test_defaults_resolve_blocked_missing_model(self) -> None:
        state, detail = GrokConfig().resolve_credential()
        assert state == "BLOCKED_MISSING_MODEL"

    def test_missing_credential_is_blocked_never_fabricated(self, monkeypatch) -> None:
        monkeypatch.delenv("XAI_API_KEY", raising=False)
        cfg = GrokConfig(model="grok-4", api_key_source="env:XAI_API_KEY")
        state, detail = cfg.resolve_credential()
        assert state == "BLOCKED_MISSING_CREDENTIAL"
        assert "never fabricated" in detail

    def test_credential_via_env_resolves_configured(self, monkeypatch) -> None:
        monkeypatch.setenv("XAI_API_KEY", "test-key-not-real")
        cfg = GrokConfig(model="grok-4", api_key_source="env:XAI_API_KEY")
        state, _detail = cfg.resolve_credential()
        assert state == "CONFIGURED"

    def test_mandate_f_surface_defaults(self) -> None:
        # Owner directive 2026-12-24: current official Grok docs specify the
        # global host api.grok.com (OpenAI-compatible base /v1, Responses
        # endpoint /responses). Expectations updated by explicit owner
        # instruction; base URL and model remain configurable.
        cfg = GrokConfig()
        assert cfg.api_base_url == "https://api.grok.com/v1"
        assert cfg.responses_path == "/responses"
        assert cfg.api_key_source == "env:XAI_API_KEY"
        assert (
            cfg.api_base_url.rstrip("/") + cfg.responses_path
            == "https://api.grok.com/v1/responses"
        )


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
class _CaplogProbe:
    """Capture log records at ``level`` on the nexus_scalp logger tree (tiny)."""

    def __init__(self, level: int) -> None:
        self.level = level
        self.lines: list[str] = []

    def __enter__(self):
        import logging

        class _H(logging.Handler):
            def __init__(self, sink, lvl):
                super().__init__(lvl)
                self._sink = sink

            def emit(self, record):
                self._sink.append(record.getMessage())

        self._h = _H(self.lines, self.level)
        logging.getLogger("nexus_scalp").addHandler(self._h)
        logging.getLogger("nexus_scalp").setLevel(self.level)
        return self.lines

    def __exit__(self, *exc):
        import logging

        logging.getLogger("nexus_scalp").removeHandler(self._h)
        return False
