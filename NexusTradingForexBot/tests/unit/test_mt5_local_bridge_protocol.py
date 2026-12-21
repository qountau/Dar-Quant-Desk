from __future__ import annotations

import json
import os
from pathlib import Path

from tools.mt5_local_bridge import protocol
from tools.mt5_local_bridge.bridge import _running_mt5_terminals, app, health, terminals
from tools.mt5_local_bridge.protocol import (
    encode_chart_status,
    read_json,
    terminal_key,
    write_json_atomic,
)


def test_terminal_key_is_stable_and_casefolded() -> None:
    assert terminal_key(r"C:\Broker\terminal64.exe") == terminal_key(r"c:\broker\TERMINAL64.EXE")
    assert terminal_key(r"C:\BrokerA\terminal64.exe") != terminal_key(r"C:\BrokerB\terminal64.exe")


def test_chart_status_is_delimited_and_sanitized() -> None:
    line = encode_chart_status(
        {
            "state": "CONNECTED_DEMO",
            "mode": "DEMO",
            "company": "Broker|Name\nInjected",
            "server": "DemoServer",
            "login": 12345,
            "tradeable_symbol_count": 48,
            "heartbeat_epoch": 1_800_000_000,
        }
    )
    assert line == "CONNECTED_DEMO|DEMO|Broker/Name Injected|DemoServer|12345|48|1800000000\n"
    assert line.count("|") == 6


def test_replace_retries_transient_windows_sharing_violation(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "source.tmp"
    destination = tmp_path / "status.txt"
    source.write_text("fresh", encoding="utf-8")
    real_replace = os.replace
    failures = 0

    def intermittent_replace(src, dst):
        nonlocal failures
        failures += 1
        if failures < 3:
            raise PermissionError("simulated chart reader lock")
        real_replace(src, dst)

    monkeypatch.setattr(protocol.os, "replace", intermittent_replace)
    protocol.replace_with_retry(source, destination, retries=3)
    assert destination.read_text(encoding="utf-8") == "fresh"
    assert failures == 3


def test_status_json_replaces_atomically(tmp_path: Path) -> None:
    path = tmp_path / "bridge" / "status.json"
    payload = {"state": "CONNECTED_DEMO", "trading_enabled": False}
    write_json_atomic(path, payload)
    assert read_json(path) == payload
    assert not path.with_suffix(".json.tmp").exists()
    assert json.loads(path.read_text(encoding="utf-8"))["trading_enabled"] is False


def test_bridge_api_is_read_only_and_never_authorizes_trading() -> None:
    assert health()["trading_enabled"] is False
    assert terminals()["trading_enabled"] is False
    methods = {method for route in app.routes for method in getattr(route, "methods", set())}
    assert "POST" not in methods
    assert "PUT" not in methods
    assert "DELETE" not in methods


def test_process_discovery_is_empty_off_windows() -> None:
    if os.name != "nt":
        assert _running_mt5_terminals() == []
