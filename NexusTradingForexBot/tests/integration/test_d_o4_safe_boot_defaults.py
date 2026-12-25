"""D-O4 — safe boot defaults (owner order 2026-12-25).

"The shipped or generated runtime configuration must never default to LIVE...
A persisted LIVE setting must not silently activate execution. Restart and
recovery must preserve safe defaults."

OFFLINE tests through production seams (RepairEngine, SettingsDatabase,
LiveEngine, the shipped config files). No broker, no orders, no LIVE
activation. Fixtures isolate the settings DB and the mandate journal.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from unittest.mock import patch

import pytest

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Isolate settings DB + rejection journal + live.yaml projection."""
    import nexus_scalp.settings.paths as settings_paths
    import nexus_scalp.settings.service as settings_service

    settings_dir = tmp_path / "settings"
    settings_dir.mkdir()
    fake_settings = lambda: settings_dir / "app_settings.db"  # noqa: E731
    p1 = patch.object(settings_paths, "settings_db_path", fake_settings)
    p2 = patch.object(settings_service, "settings_db_path", fake_settings)
    p1.start()
    p2.start()
    monkeypatch.setenv("NEXUS_MANDATE_REJECTION_LOG", str(tmp_path / "rejections.jsonl"))
    monkeypatch.setenv("NEXUS_LIVE_YAML", str(tmp_path / "live.yaml"))
    try:
        yield settings_dir
    finally:
        p2.stop()
        p1.stop()


def _plant_persisted_live(settings_dir: Path) -> None:
    from nexus_scalp.settings.service import SettingsDatabase

    db = SettingsDatabase(settings_dir / "app_settings.db")
    db.set("execution.mode", "LIVE", source="WEB_CONFIG", actor="operator")
    db.close()


class TestShippedAndGeneratedDefaultsAreNeverLive:
    def test_shipped_base_yaml_defaults_paper_and_unarmed(self) -> None:
        import yaml as _yaml

        raw = _yaml.safe_load((REPO / "configs/base.yaml").read_text(encoding="utf-8"))
        assert raw["execution"]["mode"] == "PAPER"  # D-O4: never LIVE
        assert raw["execution"]["live"]["auto_arm"] is False

    def test_shipped_live_yaml_example_defaults_paper(self) -> None:
        import yaml as _yaml

        raw = _yaml.safe_load((REPO / "configs/live.yaml.example").read_text(encoding="utf-8"))
        assert raw["execution"]["mode"] == "PAPER"

    def test_library_defaults_paper_unarmed_deny_all(self) -> None:
        from nexus_scalp.configuration.config import AppConfig, ExecutionMode

        cfg = AppConfig()
        assert cfg.execution.mode is ExecutionMode.PAPER
        assert cfg.execution.live_arming_enabled is False
        assert cfg.execution.live.auto_arm is False
        assert cfg.execution.require_local_authorization is False  # fail-closed digest gate
        assert cfg.execution.authorization_mandate_digest == ""

    def test_first_run_generated_config_is_loadable_and_paper(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Clean installation: the repair template generates a PAPER config."""
        import nexus_scalp.release.paths as rpaths
        from nexus_scalp.configuration.config import AppConfig
        from nexus_scalp.release import repair as rrepair

        user_cfg = tmp_path / "NexusScalpEngine" / "config" / "nexus.yaml"
        monkeypatch.setattr(rpaths, "get_user_config_path", lambda: user_cfg)
        monkeypatch.setattr(rpaths, "app_data_root", lambda: tmp_path / "NexusScalpEngine")
        eng = rrepair.RepairEngine(
            workspace=tmp_path, data_root=tmp_path,
            template_config=REPO / "configs/base.yaml",
        )
        res = eng.repair_configuration()
        assert res.status == "OK", res.detail
        cfg = AppConfig.load_from_yaml(user_cfg)
        assert cfg.execution.mode.value == "PAPER"  # never LIVE on first run
        assert cfg.execution.live.auto_arm is False


class TestPersistedLiveNeverSilentlyActivates:
    def test_resolver_refuses_persisted_live_and_keeps_override_authority(self) -> None:
        from nexus_scalp.application.boot_mode import resolve_boot_execution_mode as r
        from nexus_scalp.domain.enums import ExecutionMode as E

        d = r(explicit_override=None, config_mode=E.PAPER, persisted_value="LIVE")
        assert d.mode is E.PAPER and d.persisted_live_refused is True
        # explicit LIVE for THIS boot remains possible (engine_boot confirms it):
        d2 = r(explicit_override=E.LIVE, config_mode=E.PAPER, persisted_value=None)
        assert d2.mode is E.LIVE and d2.persisted_live_refused is False
        # persisted SAFE modes keep the UI-authority contract:
        d3 = r(explicit_override=None, config_mode=E.PAPER, persisted_value="SHADOW")
        assert d3.mode is E.SHADOW

    def test_engine_boot_with_persisted_live_stays_paper_and_records(
        self, isolated_env: Path, tmp_path: Path
    ) -> None:
        from nexus_scalp.application.live_engine import LiveEngine
        from nexus_scalp.configuration.config import AppConfig, ModelConfig

        _plant_persisted_live(isolated_env)

        class MockPort:
            def __init__(self) -> None:
                self.positions = []

        cfg = AppConfig(
            execution={"symbol": "XAUUSD", "mode": "PAPER", "timeframe": "M1"},
            model=ModelConfig(confidence_threshold=0.35,
                              model_artifact_path=str(tmp_path / "model.pt")),
            telegram={"enabled": False},
        )
        engine = LiveEngine(config=cfg, adapter=MockPort(), force_fresh_model=True)
        assert engine.config.execution.mode.value == "PAPER"  # fail closed
        journal = (tmp_path / "rejections.jsonl").read_text(encoding="utf-8")
        assert "PERSISTED_LIVE_REFUSED_AT_BOOT" in journal

    def test_missing_settings_database_boots_paper(
        self, isolated_env: Path, tmp_path: Path
    ) -> None:
        from nexus_scalp.application.live_engine import LiveEngine
        from nexus_scalp.configuration.config import AppConfig, ModelConfig

        class MockPort:
            def __init__(self) -> None:
                self.positions = []

        cfg = AppConfig(
            execution={"symbol": "XAUUSD", "mode": "PAPER", "timeframe": "M1"},
            model=ModelConfig(confidence_threshold=0.35,
                              model_artifact_path=str(tmp_path / "model.pt")),
            telegram={"enabled": False},
        )
        # no settings DB file exists at all (clean install / deleted DB)
        engine = LiveEngine(config=cfg, adapter=MockPort(), force_fresh_model=True)
        assert engine.config.execution.mode.value == "PAPER"

    def test_corrupted_settings_database_boots_paper(
        self, isolated_env: Path, tmp_path: Path
    ) -> None:
        from nexus_scalp.application.live_engine import LiveEngine
        from nexus_scalp.configuration.config import AppConfig, ModelConfig

        (isolated_env / "app_settings.db").write_bytes(b"THIS IS NOT A SQLITE DATABASE" * 40)

        class MockPort:
            def __init__(self) -> None:
                self.positions = []

        cfg = AppConfig(
            execution={"symbol": "XAUUSD", "mode": "PAPER", "timeframe": "M1"},
            model=ModelConfig(confidence_threshold=0.35,
                              model_artifact_path=str(tmp_path / "model.pt")),
            telegram={"enabled": False},
        )
        engine = LiveEngine(config=cfg, adapter=MockPort(), force_fresh_model=True)
        assert engine.config.execution.mode.value == "PAPER"  # corruption -> fail closed

    def test_restart_and_recovery_preserve_safe_defaults(
        self, isolated_env: Path, tmp_path: Path
    ) -> None:
        """Two consecutive boots with a persisted LIVE row: BOTH stay PAPER."""
        from nexus_scalp.application.live_engine import LiveEngine
        from nexus_scalp.configuration.config import AppConfig, ModelConfig

        _plant_persisted_live(isolated_env)

        class MockPort:
            def __init__(self) -> None:
                self.positions = []

        for _boot in range(2):  # restart / crash-recovery cycle
            cfg = AppConfig(
                execution={"symbol": "XAUUSD", "mode": "PAPER", "timeframe": "M1"},
                model=ModelConfig(confidence_threshold=0.35,
                                  model_artifact_path=str(tmp_path / "model.pt")),
                telegram={"enabled": False},
            )
            engine = LiveEngine(config=cfg, adapter=MockPort(), force_fresh_model=True)
            assert engine.config.execution.mode.value == "PAPER"


class TestSourcePins:
    def test_wizard_launcher_and_cli_keep_live_behind_confirmation(self) -> None:
        wizard = (REPO / "src/nexus_scalp/cli/wizard.py").read_text(encoding="utf-8")
        assert 'default="PAPER"' in wizard  # wizard prompt defaults PAPER
        boot = (REPO / "src/nexus_scalp/cli/engine_boot.py").read_text(encoding="utf-8")
        assert '"paper", "--mode"' in boot  # typer default paper, NEVER live
        launcher = (REPO / "NexusTradingForexBot.py").read_text(encoding="utf-8")
        assert "PERSISTED_LIVE_REFUSED" in launcher  # D-O4 launcher wiring
        assert "never LIVE by default" in launcher
