"""Arm-live gate matrix + handler error codes + no-auto-arm on restart."""
import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("NSE_WEB_AUTH_TOKEN", "tf-verify-token-123")
TOKEN = {"X-NSE-Token": "tf-verify-token-123"}
DIGEST = "a" * 64


class _Snap:
    available = True
    login, server, trade_mode, currency, company = 477970701, "Exness-MT5Trial9", 1, "USD", "Exness"


class _Adapter:
    def get_account_snapshot(self):
        return _Snap()

    def get_terminal_state(self):
        return {"available": True, "path": "C:\\MT5\\terminal64.exe"}


class Shell:  # hosts the REAL engine methods
    from nexus_scalp.application.live_engine import LiveEngine as _live_engine
    arm_live_execution = _live_engine.arm_live_execution
    disarm_live_execution = _live_engine.disarm_live_execution
    approve_connected_account = _live_engine.approve_connected_account
    _configured_execution_mode = _live_engine._configured_execution_mode
    _current_execution_account_fingerprint = _live_engine._current_execution_account_fingerprint
    _audit_authorization = _live_engine._audit_authorization

    def __init__(self, mode="PAPER", flag=False, auth=True):
        self.config = SimpleNamespace(execution=SimpleNamespace(
            mode=SimpleNamespace(value=mode), live_arming_enabled=flag,
            authorization_mandate_digest=DIGEST))
        from nexus_scalp.execution.local_authorization import LiveExecutionAuthorization
        self.execution_authorization = (
            LiveExecutionAuthorization(mandate_digest=DIGEST) if auth else None)
        self._authorization_identity_adapter = _Adapter()


def _approve(shell):
    fp = shell._current_execution_account_fingerprint()
    shell.execution_authorization.observe_account(fp)
    shell.execution_authorization.approve_account(
        fingerprint=fp, confirmation="APPROVE DAR QUANT ACCOUNT")
    return fp


def _client(shell):
    from nexus_scalp.web.server import create_app
    return TestClient(create_app(engine_ref=shell))


def _loopback(monkeypatch):
    import ipaddress

    import nexus_scalp.web.diagnostics_state_routes as dsr
    monkeypatch.setattr(dsr.ipaddress, "ip_address",
                        lambda x: SimpleNamespace(is_loopback=True))
    # DL-017: pin the auth token inside the test's own monkeypatch scope so the
    # request headers match under BOTH run modes (conftest's auth-session
    # isolation fixture re-scopes NSE_WEB_AUTH_TOKEN per test; the module-level
    # setdefault alone was 401-ing under conftest).
    monkeypatch.setenv("NSE_WEB_AUTH_TOKEN", "tf-verify-token-123")


def test_domain_gate_matrix(monkeypatch, tmp_path):
    from nexus_scalp.execution.local_authorization import (
        AuthorizationUnavailableError,
        ConfirmationMismatchError,
        IllegalStateError,
    )
    monkeypatch.setenv("NEXUS_AUTH_AUDIT_LOG", str(tmp_path / "audit.jsonl"))
    monkeypatch.delenv("NEXUS_ALLOW_LIVE", raising=False)

    with pytest.raises(AuthorizationUnavailableError):
        Shell(auth=False).arm_live_execution("ARM LIVE")
    with pytest.raises(IllegalStateError):
        Shell(mode="PAPER", flag=True).arm_live_execution("ARM LIVE")
    with pytest.raises(PermissionError, match="locked"):
        Shell(mode="LIVE", flag=False).arm_live_execution("ARM LIVE")
    s_env = Shell(mode="LIVE", flag=True)      # flag ON, env gate still missing
    _approve(s_env)
    with pytest.raises(PermissionError, match="NEXUS_ALLOW_LIVE"):
        s_env.arm_live_execution("ARM LIVE")
    monkeypatch.setenv("NEXUS_ALLOW_LIVE", "1")
    s = Shell(mode="LIVE", flag=True)
    _approve(s)
    with pytest.raises(ConfirmationMismatchError):
        s.arm_live_execution("ARM DAR QUANT LIVE")   # old phrase is now WRONG
    assert s.execution_authorization.is_armed is False
    st = s.arm_live_execution("ARM LIVE")            # all three gates -> armed
    assert st["state"] == "LIVE_ARMED"
    assert s.execution_authorization.is_armed is True
    rows = (tmp_path / "audit.jsonl").read_text().strip().splitlines()
    assert any('"arm_live"' in r and '"ARMED"' in r for r in rows)


def test_disarm_and_no_auto_arm_on_restart(monkeypatch, tmp_path):
    monkeypatch.setenv("NEXUS_AUTH_AUDIT_LOG", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("NEXUS_ALLOW_LIVE", "1")
    s = Shell(mode="LIVE", flag=True)
    _approve(s)
    s.arm_live_execution("ARM LIVE")
    st = s.disarm_live_execution("test_disarm")
    assert st["state"] == "READ_ONLY"
    # restart simulation: fresh state object on a fresh engine shell — never armed
    s2 = Shell(mode="LIVE", flag=True)
    assert s2.execution_authorization.is_armed is False
    assert s2.execution_authorization.status["armed_on_start"] is False


def test_handler_error_matrix(monkeypatch, tmp_path):
    monkeypatch.setenv("NEXUS_AUTH_AUDIT_LOG", str(tmp_path / "audit.jsonl"))
    monkeypatch.delenv("NEXUS_ALLOW_LIVE", raising=False)
    _loopback(monkeypatch)
    body = {"confirmation": "ARM LIVE"}

    r = _client(Shell(auth=False)).post("/api/engine/authorization/arm-live",
                                        json=body, headers=TOKEN)
    assert r.status_code == 503 and r.json()["detail"]["error"] == "AUTHORIZATION_UNAVAILABLE"
    r = _client(Shell(mode="PAPER", flag=True)).post("/api/engine/authorization/arm-live",
                                                     json=body, headers=TOKEN)
    assert r.status_code == 409 and r.json()["detail"]["error"] == "ILLEGAL_STATE"
    r = _client(Shell(mode="LIVE", flag=False)).post("/api/engine/authorization/arm-live",
                                                     json=body, headers=TOKEN)
    assert r.status_code == 403 and r.json()["detail"]["error"] == "LIVE_NOT_AUTHORIZED"

    monkeypatch.setenv("NEXUS_ALLOW_LIVE", "1")
    s = Shell(mode="LIVE", flag=True)
    _approve(s)
    r = _client(s).post("/api/engine/authorization/arm-live",
                        json={"confirmation": "nope"}, headers=TOKEN)
    assert r.status_code == 422 and r.json()["detail"]["error"] == "CONFIRMATION_MISMATCH"
    r = _client(s).post("/api/engine/authorization/arm-live", json=body, headers=TOKEN)
    assert r.status_code == 200 and r.json()["state"] == "LIVE_ARMED"
    r = _client(s).post("/api/engine/authorization/disarm", headers=TOKEN)
    assert r.status_code == 200 and r.json()["state"] == "READ_ONLY"


def test_wrong_token_is_401(monkeypatch):
    _loopback(monkeypatch)
    r = _client(Shell()).post("/api/engine/authorization/arm-live",
                              json={"confirmation": "ARM LIVE"},
                              headers={"X-NSE-Token": "WRONG"})
    assert r.status_code == 401
