"""Safety contract for native MT5 verification: READ_ONLY with no trade paths."""

from __future__ import annotations

import ast
import importlib.util
from pathlib import Path
from typing import Any

import pytest

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "windows" / "mt5_native_cert.py"
_SPEC = importlib.util.spec_from_file_location("mt5_native_cert_readonly", _SCRIPT)
_MOD = importlib.util.module_from_spec(_SPEC)
assert _SPEC.loader is not None
_SPEC.loader.exec_module(_MOD)


def _called_attributes(tree: ast.AST) -> set[str]:
    return {
        node.func.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }


def test_native_cert_script_has_no_broker_mutation_or_login_calls():
    source = _SCRIPT.read_text(encoding="utf-8")
    tree = ast.parse(source)
    calls = _called_attributes(tree)
    assert not ({"order_send", "order_check", "login", "shutdown", "orders_send"} & calls)
    assert "broker_mutations_permitted" in source
    assert "--demo-trade" not in source
    assert "NSE_DEMO_TRADE_TEST" not in source


def test_readonly_verifier_delegates_only_to_evidence_reader(monkeypatch: pytest.MonkeyPatch):
    from tools.mt5_local_bridge import verify as readonly

    expected: dict[str, Any] = {"result": "PASS_READ_ONLY_EVIDENCE", "trading_enabled": False}
    seen: list[tuple[Any, ...]] = []

    def fake_verify(*args: Any) -> dict[str, Any]:
        seen.append(args)
        return dict(expected)

    monkeypatch.setattr(readonly, "verify", fake_verify)
    monkeypatch.setattr(_MOD.os, "name", "nt")
    result = _MOD.verify_read_only("C:/MT5/terminal64.exe", 0.0, "evidence.json")
    assert seen == [("C:/MT5/terminal64.exe", 0.0, "evidence.json")]
    assert result["trading_enabled"] is False
    assert result["broker_mutations_permitted"] is False


def test_native_cert_cli_has_no_demo_trade_option(capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as exc:
        _MOD.main(["--help"])
    assert exc.value.code == 0
    help_text = capsys.readouterr().out
    assert "--demo-trade" not in help_text
    assert "--history-years" in help_text


def test_non_windows_environment_is_blocked_without_importing_or_contacting_mt5(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(_MOD.os, "name", "posix")
    with pytest.raises(RuntimeError, match="requires Windows"):
        _MOD.verify_read_only()
