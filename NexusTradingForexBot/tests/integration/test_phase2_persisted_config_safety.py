"""PROGRAM AUDIT PHASE 2/4 — persisted-configuration safety integration tests
(2026-12-24, owner order: "The project must not silently rehydrate
mandate-violating risk values from the user's settings database, web tuner,
stale configuration, environment variables, or another persisted source").

Every scenario below is OFFLINE and uses real production seams
(SettingsDatabase/SettingsService, PersistentConfigStore, RuntimeConfigStore,
AppConfig.load_from_yaml, mandate_guard). Fixtures are LABELLED; no broker,
no Grok, no live orders. The S17-2 pollution scenario is reproduced verbatim
as a permanent regression test.
"""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _isolated_journal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    journal = tmp_path / "mandate_rejections.jsonl"
    monkeypatch.setenv("NEXUS_MANDATE_REJECTION_LOG", str(journal))
    return journal


def _store(tmp_path: Path, bootstrap=None):
    from nexus_scalp.configuration.config import AppConfig
    from nexus_scalp.configuration.runtime_config import (
        PersistentConfigStore,
        RuntimeConfigStore,
    )
    from nexus_scalp.settings.service import SettingsDatabase, SettingsService

    svc = SettingsService(db=SettingsDatabase(tmp_path / "app_settings.db"))
    persistent = PersistentConfigStore(svc)
    store = RuntimeConfigStore(
        persistent=persistent, bootstrap=bootstrap or AppConfig()
    )
    return store, svc, persistent


class TestS17PollutionScenarioRegression:
    """The exact S17-2 attack, forever pinned."""

    def test_tampered_settings_db_never_rehydrates_looser_values(
        self, tmp_path: Path, _isolated_journal: Path
    ) -> None:
        from nexus_scalp.settings.service import SettingsDatabase

        db = SettingsDatabase(tmp_path / "app_settings.db")
        # an attacker/stale writer plants mandate-violating rows DIRECTLY in
        # SQLite (bypassing every API — the S17-2 observed pollution):
        import sqlite3

        con = sqlite3.connect(tmp_path / "app_settings.db")
        for key, value, vtype in (
            ("risk.max_aggregate_open_risk_pct", "100.0", "float"),
            ("risk.max_effective_portfolio_leverage", "100.0", "float"),
            ("risk.risk_per_trade_pct", "1.0", "float"),
            ("risk.daily_loss_budget_pct", "2.0", "float"),
            ("risk.risk_day_timezone", "UTC", "str"),
            ("risk.max_account_drawdown_pct", "not-a-number", "str"),
        ):
            con.execute(
                "INSERT INTO application_settings (key, value, value_type, version,"
                " mutability, source, updated_at) VALUES (?, ?, ?, 1, 'HOT_RESTRICTED',"
                " 'WEB_ALGO_TUNER', 0.0)",
                (key, value, vtype),
            )
        con.commit()
        con.close()

        store, _svc, persistent = _store(tmp_path)
        store.rehydrate(persistent)
        snap = store.get_snapshot()
        # EVERY effective value is at the owner mandate — never looser:
        assert snap.risk.max_aggregate_open_risk_pct == 0.75
        assert snap.risk.max_effective_portfolio_leverage == 2.0
        assert snap.risk.risk_per_trade_pct == 0.25
        assert snap.risk.daily_loss_budget_pct == 1.0
        assert snap.risk.risk_day_timezone == "Africa/Dar_es_Salaam"
        assert snap.risk.max_account_drawdown_pct == 5.0  # garbage row -> fail closed
        # and every refusal was recorded durably with source/reason/actor:
        journal = _isolated_journal.read_text(encoding="utf-8")
        assert "PERSISTED_RESTORE" in journal and "settings_db" in journal
        assert "LOOSER_THAN_OWNER_MANDATE" in journal  # typed looser rows
        assert "TIMEZONE_NOT_MANDATE" in journal
        assert "INVALID_TYPE" in journal  # the garbage-typed row
        db.close()

    def test_safe_stricter_persisted_values_survive_restart(self, tmp_path: Path) -> None:
        store1, svc1, _p1 = _store(tmp_path)
        report = store1.apply(
            {"risk.risk_per_trade_pct": 0.1}, source="WEB_UI", actor="web"
        )
        assert report.success is True
        # a NEW store over the same DB — the restart/recovery path:
        from nexus_scalp.configuration.config import AppConfig
        from nexus_scalp.configuration.runtime_config import (
            PersistentConfigStore,
            RuntimeConfigStore,
        )
        from nexus_scalp.settings.service import SettingsDatabase, SettingsService

        svc2 = SettingsService(db=SettingsDatabase(tmp_path / "app_settings.db"))
        store2 = RuntimeConfigStore(
            persistent=PersistentConfigStore(svc2), bootstrap=AppConfig()
        )
        store2.rehydrate(PersistentConfigStore(svc2))
        assert store2.get_snapshot().risk.risk_per_trade_pct == 0.1  # stricter kept

    def test_set_many_never_persists_unsafe_values(self, tmp_path: Path) -> None:
        from nexus_scalp.settings.service import SettingsDatabase

        store, svc, persistent = _store(tmp_path)
        persistent.set_many(
            {"risk.risk_per_trade_pct": 0.75, "risk.max_spread_points": 40},
            source="WEB_ALGO_TUNER",
            actor="web",
        )
        db = SettingsDatabase(tmp_path / "app_settings.db")
        assert db.get("risk.risk_per_trade_pct") is None  # unsafe NEVER persisted
        assert db.get("risk.max_spread_points").value == 40  # safe value persisted


class TestAllMutationPathsRefuseLooser:
    def test_web_tuner_path_refused_and_recorded(self, tmp_path: Path) -> None:
        store, _svc, _p = _store(tmp_path)
        report = store.apply(
            {"risk.max_account_drawdown_pct": 10.0},
            source="WEB_ALGO_TUNER",
            actor="web",
        )
        assert report.success is False
        assert report.mandate_rejections
        assert report.mandate_rejections[0]["actor"] == "web"
        assert store.get_snapshot().risk.max_account_drawdown_pct == 5.0

    def test_agent_path_refused_and_recorded(self, tmp_path: Path) -> None:
        store, _svc, _p = _store(tmp_path)
        report = store.apply(
            {"risk.max_effective_portfolio_leverage": 50.0},
            source="AGENT_STRATEGY_TUNER",
            actor="ai-agent",
        )
        assert report.success is False
        assert report.mandate_rejections[0]["source"] == "AGENT_STRATEGY_TUNER"
        assert store.get_snapshot().risk.max_effective_portfolio_leverage == 2.0

    def test_direct_settings_write_refused(self, tmp_path: Path) -> None:
        _store_, svc, _p = _store(tmp_path)
        with pytest.raises(ValueError, match="mandate guard refused"):
            svc.db.set("risk.max_aggregate_open_risk_pct", 5.0, source="PROBE", actor="probe")

    def test_yaml_file_and_env_paths_clamp_to_mandate(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from nexus_scalp.configuration.config import AppConfig

        yaml_path = tmp_path / "live.yaml"
        yaml_path.write_text(
            "execution:\n  symbol: XAUUSD\n  mode: PAPER\n  timeframe: M1\n"
            "risk:\n  risk_per_trade_pct: 0.75\n  max_account_drawdown_pct: 9.0\n",
            encoding="utf-8",
        )
        # env override attempt on top (documented NSE_ precedence path):
        monkeypatch.setenv("NSE_RISK__RISK_PER_TRADE_PCT", "5.0")
        cfg = AppConfig.load_from_yaml(yaml_path)
        # BOTH the YAML value and the env override failed closed to mandate:
        assert cfg.risk.risk_per_trade_pct == 0.25
        assert cfg.risk.max_account_drawdown_pct == 5.0

    def test_shipped_live_yaml_is_mandate_compliant(self) -> None:
        """D-O2 regression pin: the shipped profile can never ship looser again."""
        import yaml as _yaml

        raw = _yaml.safe_load((REPO / "configs/live.yaml").read_text(encoding="utf-8"))
        risk = raw.get("risk") or {}
        assert float(risk.get("risk_per_trade_pct")) <= 0.25
        assert float(risk.get("max_account_drawdown_pct", 0)) <= 5.0
        assert int(risk.get("max_concurrent_positions", 1)) <= 3


class TestRuntimeExposureAndConcurrency:
    def test_diagnostics_expose_effective_mandate_and_rejections(self, tmp_path: Path) -> None:
        store, _svc, _p = _store(tmp_path)
        store.apply({"risk.risk_per_trade_pct": 3.0}, source="WEB_UI", actor="web")
        diag = store.diagnostics()
        mandate = diag["mandate"]
        assert mandate["mandate_effective"]["risk_per_trade_pct"] == 0.25
        assert any(
            r["key"] == "risk.risk_per_trade_pct" for r in mandate["recent_rejections"]
        )

    def test_concurrent_mutation_attempts_never_observe_looser(self, tmp_path: Path) -> None:
        """Thread-storm: mixed looser/stricter/racing writers; no snapshot read
        may EVER observe a value looser than the mandate (owner requirement:
        concurrent processing must not open a window)."""
        store, _svc, _p = _store(tmp_path)
        violations: list[str] = []

        def worker(i: int) -> None:
            value = 0.75 if i % 2 == 0 else 0.1 + (i % 5) * 0.01
            store.apply(
                {"risk.risk_per_trade_pct": value}, source=f"STORM_{i}", actor=f"t{i}"
            )
            snap = store.get_snapshot()
            if snap.risk.risk_per_trade_pct > 0.25 + 1e-12:
                violations.append(f"observed {snap.risk.risk_per_trade_pct}")

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(24)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert violations == []
        assert store.get_snapshot().risk.risk_per_trade_pct <= 0.25


class TestS175LiveYamlProjectionIsolation:
    """S17-5: test runs must NEVER rewrite the operator's real boot profile."""

    def test_projection_path_env_override_redirects_writes(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from nexus_scalp.configuration.runtime_config import (
            live_yaml_projection_path,
        )

        target = tmp_path / "live.yaml"
        target.write_text("execution:\n  symbol: XAUUSD\n  mode: PAPER\n  timeframe: M1\n", encoding="utf-8")
        monkeypatch.setenv("NEXUS_LIVE_YAML", str(target))
        assert live_yaml_projection_path() == target
        # an apply through a hermetic engine projects ONLY to the override:
        store, _svc, _p = _store(tmp_path)
        report = store.apply({"algo.giveback_arm_r": 0.7}, source="WEB_UI", actor="web")
        assert report.success is True  # store-internal; the web projection seam
        # is exercised for real by test_runtime_config_api under the same env

    def test_isolated_api_flow_never_touches_repo_profile(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Hash the REAL repo profile, drive the same API flow the runtime
        config suite drives (through a tmp NEXUS_LIVE_YAML override), and
        prove the real file is byte-identical afterwards."""
        import hashlib

        real = REPO / "configs/live.yaml"
        before = hashlib.sha256(real.read_bytes()).hexdigest() if real.exists() else None
        target = tmp_path / "live.yaml"
        target.write_text(
            "execution:\n  symbol: XAUUSD\n  mode: PAPER\n  timeframe: M1\n"
            "risk:\n  risk_per_trade_pct: 0.25\n",
            encoding="utf-8",
        )
        monkeypatch.setenv("NEXUS_LIVE_YAML", str(target))
        store, _svc, _p = _store(tmp_path)
        store.apply({"risk.max_spread_points": 33}, source="WEB_CONFIG", actor="web")
        after = hashlib.sha256(real.read_bytes()).hexdigest() if real.exists() else None
        assert before == after  # the real boot profile was never touched

    def test_shipped_profile_stays_mandate_compliant_after_any_isolated_apply(self) -> None:
        import yaml as _yaml

        raw = _yaml.safe_load((REPO / "configs/live.yaml").read_text(encoding="utf-8"))
        risk = raw.get("risk") or {}
        assert float(risk.get("risk_per_trade_pct")) <= 0.25
        assert float(risk.get("max_account_drawdown_pct", 0)) <= 5.0
        assert risk.get("enforce_stop_loss") is True
        assert str(risk.get("risk_day_timezone", "")).casefold() == "africa/dar_es_salaam"
