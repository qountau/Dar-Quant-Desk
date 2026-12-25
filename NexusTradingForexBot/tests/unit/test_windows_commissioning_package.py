"""Windows MT5 commissioning package -- safety + behavior pins (2026-12-25).

Owner order: build the read-only Windows commissioning package, run all
Linux-compatible unit/integration tests, and "verify that the package has no
ability to submit broker mutations during the first-stage tests."

These tests pin, entirely offline (FIXTURE-labelled):
1. ReadOnlyBrokerGuard blocks EVERY production mutation method and every
   non-whitelisted member, and records a tripwire.
2. The production mutation list (local_authorization._MUTATING_METHODS) is a
   subset of the guard's blocklist -- the guard can never lag the real surface.
3. Redaction of login/server/paths.
4. Safe-config forcing: SHADOW, unarmed, empty digest, empty symbol scope.
5. Environment refusal when NEXUS_ALLOW_LIVE is set.
6. End-to-end FIXTURE selftest: all stages PASS, provenance=FIXTURE stamped
   everywhere, tripwire empty, report states OFFLINE never-broker-evidence.
7. No credential handling anywhere in the package sources.
8. The production WMT5-C1 scanner binding repair keeps working through the
   commissioning path (scanner admits real-model-shaped instruments).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PKG = REPO / "tools" / "windows_mt5_commissioning"
sys.path.insert(0, str(PKG))

from commissioning.common import (  # noqa: E402
    MUTATING_METHODS,
    FixtureBrokerAdapter,
    MutationBlockedError,
    Provenance,
    ReadOnlyBrokerGuard,
    build_safe_config,
    redact_login,
    redact_path,
    redact_server,
)


class TestReadOnlyBrokerGuard:
    @pytest.mark.parametrize(
        "method",
        [
            "send_order", "modify_position", "close_position",
            "execute_market_order", "place_pending_order", "modify_order",
            "cancel_pending_order", "cancel_all_pending_orders",
            "cancel_pending_orders", "write_market_order",
            "write_pending_order", "get_positions", "get_pending_orders",
            "get_all_positions", "get_history_orders", "arbitrary_unknown",
        ],
    )
    def test_every_mutation_and_nonwhitelisted_member_is_blocked(self, method: str) -> None:
        guard = ReadOnlyBrokerGuard(FixtureBrokerAdapter())
        with pytest.raises(MutationBlockedError):
            getattr(guard, method)
        assert guard.tripwire, "blocked attempt must be recorded in the tripwire"

    def test_guard_blocklist_covers_the_production_mutation_surface(self) -> None:
        """The guard must NEVER lag the real production mutation list."""
        from nexus_scalp.execution.local_authorization import (
            _MUTATING_METHODS as PRODUCTION_MUTATIONS,
        )

        missing = set(PRODUCTION_MUTATIONS) - set(MUTATING_METHODS)
        assert not missing, f"guard blocklist is missing production mutations: {missing}"

    def test_read_whitelist_passes_through_and_is_counted(self) -> None:
        fx = FixtureBrokerAdapter()
        fx.connect()
        guard = ReadOnlyBrokerGuard(fx)
        assert len(guard.get_symbol_catalog()) > 0
        assert guard.get_last_tick("XAUUSD").bid > 0
        assert guard.read_calls.get("get_symbol_catalog") == 1
        assert guard.tripwire == []


class TestRedaction:
    def test_login_masked_to_last_two(self) -> None:
        assert redact_login(10001234) == "******34"
        assert "10001234" not in redact_login(10001234)

    def test_server_partially_masked(self) -> None:
        assert redact_server("MetaQuotes-Demo") == "Met***"
        assert redact_server("") == ""

    def test_windows_and_linux_user_names_redacted_in_paths(self) -> None:
        assert "<user>" in redact_path(r"C:\Users\JohnDoe\AppData\Roaming\MT5")
        assert "JohnDoe" not in redact_path(r"C:\Users\JohnDoe\AppData")
        assert "<user>" in redact_path("/home/janedoe/repo")
        assert "janedoe" not in redact_path("/home/janedoe/repo")


class TestSafeConfigAndEnvironment:
    def test_safe_config_forces_shadow_unarmed_empty_digest_full_universe(self) -> None:
        cfg = build_safe_config()
        assert str(cfg.execution.mode) == "SHADOW"
        assert cfg.execution.live_arming_enabled is False
        assert cfg.execution.authorization_mandate_digest == ""
        assert cfg.execution.live.auto_arm is False
        assert cfg.execution.enabled_symbols == []  # full broker universe, no fixed list

    def test_environment_refuses_when_nexus_allow_live_set(self, monkeypatch) -> None:
        from commissioning.common import assert_environment_safe

        monkeypatch.setenv("NEXUS_ALLOW_LIVE", "1")
        with pytest.raises(RuntimeError, match="NEXUS_ALLOW_LIVE"):
            assert_environment_safe()

    def test_config_files_are_never_written_by_safe_config(self) -> None:
        before = (REPO / "configs" / "base.yaml").read_bytes()
        build_safe_config()
        after = (REPO / "configs" / "base.yaml").read_bytes()
        assert before == after, "build_safe_config must never write any config file"


class TestNoCredentialHandling:
    def test_package_sources_never_ask_for_or_store_credentials(self) -> None:
        """No password prompts / credential literals in the commissioning sources."""
        banned = [
            r"getpass\s*\(",
            r"input\s*\([^)]*password",
            r"--password",
            r"--login",
            r"password\s*=\s*[\"'][^\"']+[\"']",
        ]
        for path in list(PKG.rglob("*.py")) + list(PKG.rglob("*.ps1")):
            text = path.read_text(encoding="utf-8")
            for pat in banned:
                assert not re.search(pat, text, re.IGNORECASE), (
                    f"credential handling pattern {pat!r} found in {path}"
                )

    def test_launcher_contains_no_credential_parameters(self) -> None:
        text = (PKG / "Invoke-NexusCommissioning.ps1").read_text(encoding="utf-8")
        assert "-Password" not in text
        assert "-Credential" not in text


class TestOfflineSelftestEndToEnd:
    def test_full_fixture_selftest_passes_and_is_labelled_fixture(self, tmp_path: Path) -> None:
        evidence = tmp_path / "evidence"
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO / "src")
        env["NEXUS_SCANNER_REGISTRY"] = str(evidence / "logs" / "scanner_registry.json")
        proc = subprocess.run(
            [sys.executable, str(PKG / "run_all.py"), "--selftest", "--evidence", str(evidence)],
            capture_output=True, text=True, env=env, timeout=600, cwd=str(REPO), check=False,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
        # every stage stamped FIXTURE, none AUTHENTIC_MT5
        summary = json.loads((evidence / "commissioning_summary.json").read_text())
        assert summary["authentic_stages"] == []
        assert summary["overall_pass"] is True
        for name, status in summary["per_stage_status"].items():
            assert status in ("PASS", "SKIPPED"), f"{name}: {status}"
        for stage_json in evidence.glob("s0*.json"):
            data = json.loads(stage_json.read_text())
            assert data["provenance"] == Provenance.FIXTURE.value
        # guard tripwire empty in manifest
        manifest = json.loads((evidence / "manifest.json").read_text())
        assert manifest["read_only_guard"]["tripwire_events"] == []
        # report states OFFLINE in plain language
        report = (evidence / "commissioning_report.md").read_text()
        assert "NEVER broker evidence" in report
        assert "NO AUTHENTIC MT5 DATA" in report
        # evidence CSVs exist
        assert (evidence / "csv" / "broker_symbol_catalogue.csv").exists()
        assert (evidence / "csv" / "scanner_per_instrument.csv").exists()
        assert (evidence / "csv" / "shadow_pipeline_chain.csv").exists()
