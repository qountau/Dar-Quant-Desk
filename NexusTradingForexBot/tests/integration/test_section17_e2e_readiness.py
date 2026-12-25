"""SECTION 17 — end-to-end release-readiness regression pins.

Pins added by the Section 17 audit (2026-12-24) after repairing two
cross-suite isolation defects:

  * S17-1: tests/e2e/test_download_ready_hotswitch_hotreload.py wrote
    execution.mode / model_artifact_path rows through the REAL per-user
    settings database, so later LiveEngine boots inherited a persisted
    SHADOW mode and a model path into a deleted pytest tmpdir.
  * S17-2: tests/integration/test_runtime_config_api.py persisted risk.*
    runtime-config rows via the real settings DB — observed on the audit
    sandbox with values VIOLATING the owner risk mandate (aggregate open
    risk 100%, leverage 100x, risk/trade 1%, UTC risk day), silently
    rehydrated at engine boot (live_engine.py runtime_config.rehydrate).

These pins are offline/unit evidence for the isolation seams, the
mandate-resolved configuration table (§5 report-only mandate), and the
safe boot defaults (§7 SHADOW/READ_ONLY, no LIVE arming). They are NOT
real-broker connectivity evidence.
"""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


class TestS17SettingsIsolation:
    def test_hotswitch_e2e_isolates_settings_db(self) -> None:
        src = (REPO / "tests/e2e/test_download_ready_hotswitch_hotreload.py").read_text()
        assert 'patch.object(settings_paths, "settings_db_path"' in src
        assert 'patch.object(settings_service, "settings_db_path"' in src

    def test_runtime_config_api_isolates_settings_db(self) -> None:
        src = (REPO / "tests/integration/test_runtime_config_api.py").read_text()
        assert 'patch.object(settings_paths, "settings_db_path"' in src
        assert 'patch.object(settings_service, "settings_db_path"' in src

    def test_fresh_settings_database_has_no_persisted_mode(self, tmp_path) -> None:
        from nexus_scalp.settings.service import SettingsDatabase

        db = SettingsDatabase(db_path=tmp_path / "app_settings.db")
        assert db.get("execution.mode") is None
        assert db.get("risk.risk_per_trade_pct") is None


class TestS17MandateAndBootSafety:
    def test_mandate_effective_table_pinned(self) -> None:
        """§5: the owner-approved effective risk table, report-only.

        Pins the values resolved by resolve_risk_mandate() so a silent
        drift is caught. Known divergences between the mandate text
        (30 entries/instrument, 10,000 account-day) and the repo's
        documented effective values (2 and 6) remain queued for the owner
        — this pin asserts the CURRENT documented effective table, it does
        not approve it.
        """
        from nexus_scalp.configuration.mandate import resolve_risk_mandate

        effective, _provenance, _divergences = resolve_risk_mandate()
        assert effective["risk_per_trade_pct"] == 0.25
        assert effective["daily_loss_budget_pct"] == 1.0
        assert effective["max_account_drawdown_pct"] == 5.0
        assert effective["max_aggregate_open_risk_pct"] == 0.75
        assert effective["max_effective_portfolio_leverage"] == 2.0
        assert effective["max_concurrent_positions"] == 3
        assert effective["risk_day_timezone"] == "Africa/Dar_es_Salaam"

    def test_riskconfig_defaults_are_mandate_values(self) -> None:
        """A freshly constructed RiskConfig can never boot weakened."""
        from nexus_scalp.configuration.config import RiskConfig

        cfg = RiskConfig()
        assert cfg.risk_per_trade_pct == 0.25
        assert cfg.daily_loss_budget_pct == 1.0
        assert cfg.max_account_drawdown_pct == 5.0
        assert cfg.max_aggregate_open_risk_pct == 0.75
        assert cfg.max_effective_portfolio_leverage == 2.0
        assert cfg.max_concurrent_positions == 3

    def test_boot_defaults_paper_and_no_live_arming(self) -> None:
        """§7: default configuration is PAPER with LIVE arming disabled."""
        from nexus_scalp.configuration.config import AppConfig, ExecutionMode

        cfg = AppConfig()
        assert cfg.execution.mode is ExecutionMode.PAPER
        assert cfg.execution.live_arming_enabled is False
        assert cfg.execution.require_local_authorization is False
