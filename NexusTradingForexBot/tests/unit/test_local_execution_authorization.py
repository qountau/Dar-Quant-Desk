from __future__ import annotations

import hashlib

import pytest

from nexus_scalp.execution.local_authorization import (
    LiveExecutionAuthorization,
    LocalAuthorizationAdapter,
    account_fingerprint,
    build_local_authorization_adapter,
)
from nexus_scalp.execution.order_write import WriteOutcome, WriteResult

MANDATE_DIGEST = hashlib.sha256(b"approved Dar Quant Desk mandate").hexdigest()


def _fingerprint() -> str:
    value = account_fingerprint(
        account={
            "login": 123456,
            "server": "Broker-Demo",
            "trade_mode": 0,
            "currency": "USD",
            "company": "Broker Ltd",
        },
        terminal={"path": r"C:\Program Files\Broker MT5\terminal64.exe"},
    )
    assert value is not None
    return value


class _FakeAdapter:
    def __init__(self, provenance: str = "LIVE") -> None:
        self.current_account_source = provenance
        self.calls: list[tuple[str, tuple, dict]] = []

    def __getattr__(self, name: str):
        def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            if name in {"execute_market_order", "place_pending_order", "cancel_all_pending_orders"}:
                return 71 if name != "cancel_all_pending_orders" else 1
            if name in {"write_market_order", "write_pending_order"}:
                return WriteResult(WriteOutcome.SUCCESS, ticket=71)
            return True

        return call


def _authorization() -> LiveExecutionAuthorization:
    auth = LiveExecutionAuthorization(mandate_digest=MANDATE_DIGEST)
    auth.observe_account(_fingerprint())
    auth.approve_account(
        fingerprint=_fingerprint(),
        confirmation=LiveExecutionAuthorization.APPROVE_ACCOUNT_PHRASE,
    )
    auth.arm_live(
        fingerprint=_fingerprint(),
        mandate_digest=MANDATE_DIGEST,
        confirmation=LiveExecutionAuthorization.ARM_LIVE_PHRASE,
    )
    return auth


def test_account_fingerprint_requires_real_complete_identity_and_normalizes_path() -> None:
    first = account_fingerprint(
        account={"login": 123, "server": "Demo", "trade_mode": 0, "currency": "USD"},
        terminal={"path": r"C:\MT5\terminal64.exe", "company": "Broker"},
    )
    second = account_fingerprint(
        account={"login": 123, "server": "demo", "trade_mode": 0, "currency": "usd"},
        terminal={"path": r"c:/mt5/TERMINAL64.EXE", "company": "broker"},
    )
    assert first == second
    assert account_fingerprint(account={"login": 123}, terminal={"path": ""}) is None


def test_authorization_starts_disarmed_and_requires_separate_account_and_live_approval() -> None:
    auth = LiveExecutionAuthorization(mandate_digest=MANDATE_DIGEST)
    fp = _fingerprint()
    assert auth.status["state"] == "READ_ONLY"
    with pytest.raises(PermissionError):
        auth.arm_live(
            fingerprint=fp,
            mandate_digest=MANDATE_DIGEST,
            confirmation=auth.ARM_LIVE_PHRASE,
        )
    auth.observe_account(fp)
    with pytest.raises(PermissionError):
        auth.approve_account(fingerprint=fp, confirmation="yes")
    auth.approve_account(fingerprint=fp, confirmation=auth.APPROVE_ACCOUNT_PHRASE)
    with pytest.raises(PermissionError):
        auth.arm_live(fingerprint=fp, mandate_digest="0" * 64, confirmation=auth.ARM_LIVE_PHRASE)
    auth.arm_live(fingerprint=fp, mandate_digest=MANDATE_DIGEST, confirmation=auth.ARM_LIVE_PHRASE)
    assert auth.allows_live_execution(fingerprint=fp, mode="LIVE") is True
    assert LiveExecutionAuthorization(mandate_digest=MANDATE_DIGEST).is_armed is False


def test_account_change_disarms_and_requires_reapproval() -> None:
    auth = _authorization()
    auth.observe_account("different-account-fingerprint")
    assert auth.is_armed is False
    assert auth.status["account_approved"] is False
    assert auth.status["disarm_reason"] == "account_identity_changed"


def test_gate_blocks_all_broker_mutations_when_live_is_not_armed() -> None:
    inner = _FakeAdapter()
    auth = LiveExecutionAuthorization(mandate_digest=MANDATE_DIGEST)
    gate = LocalAuthorizationAdapter(
        inner,
        auth,
        identity_provider=_fingerprint,
        mode_provider=lambda: "LIVE",
    )
    assert gate.send_order(object()) is False
    assert gate.modify_position(1, 1.0, 2.0) is False
    assert gate.close_position(1) is False
    assert gate.execute_market_order("EURUSD", None, 0.1, 1.0, 0.9, 1.1) == 0
    assert gate.place_pending_order("EURUSD", None, 0.1, 1.0, 0.9, 1.1) == 0
    assert gate.modify_order(1, 0.9, 1.1) is False
    assert gate.cancel_pending_order(1) is False
    assert gate.cancel_all_pending_orders("EURUSD") == 0
    market = gate.write_market_order("EURUSD", None, 0.1, 1.0, 0.9, 1.1)
    pending = gate.write_pending_order("EURUSD", None, 0.1, 1.0, 0.9, 1.1)
    assert market.outcome is WriteOutcome.REJECTED
    assert pending.outcome is WriteOutcome.REJECTED
    assert inner.calls == []


def test_gate_allows_writes_only_after_local_approval_for_current_live_account() -> None:
    inner = _FakeAdapter()
    fp = _fingerprint()
    auth = _authorization()
    gate = LocalAuthorizationAdapter(
        inner,
        auth,
        identity_provider=lambda: fp,
        mode_provider=lambda: "LIVE",
    )
    assert gate.send_order(object()) is True
    assert len(inner.calls) == 1


def test_shadow_and_unapproved_identity_remain_blocked_even_after_arm() -> None:
    inner = _FakeAdapter()
    auth = _authorization()
    gate_shadow = LocalAuthorizationAdapter(
        inner,
        auth,
        identity_provider=_fingerprint,
        mode_provider=lambda: "SHADOW",
    )
    assert gate_shadow.send_order(object()) is False
    gate_changed = LocalAuthorizationAdapter(
        inner,
        auth,
        identity_provider=lambda: "different-account-fingerprint",
        mode_provider=lambda: "LIVE",
    )
    assert gate_changed.send_order(object()) is False
    assert inner.calls == []
    assert auth.is_armed is False


def test_paper_simulation_remains_operational_without_live_authorization() -> None:
    inner = _FakeAdapter(provenance="PAPER")
    auth = LiveExecutionAuthorization(mandate_digest=MANDATE_DIGEST)
    gate = LocalAuthorizationAdapter(
        inner,
        auth,
        identity_provider=lambda: None,
        mode_provider=lambda: "PAPER",
    )
    assert gate.send_order(object()) is True
    assert len(inner.calls) == 1


def test_composition_preserves_paper_and_gates_live_adapters() -> None:
    paper = _FakeAdapter(provenance="PAPER")
    paper_result, paper_auth = build_local_authorization_adapter(
        paper,
        required=True,
        mandate_digest=MANDATE_DIGEST,
        identity_provider=_fingerprint,
        mode_provider=lambda: "PAPER",
    )
    assert paper_result is paper
    assert paper_auth is None

    live = _FakeAdapter(provenance="LIVE")
    live_result, live_auth = build_local_authorization_adapter(
        live,
        required=True,
        mandate_digest=MANDATE_DIGEST,
        identity_provider=_fingerprint,
        mode_provider=lambda: "SHADOW",
    )
    assert isinstance(live_result, LocalAuthorizationAdapter)
    assert live_auth is not None and live_auth.status["state"] == "READ_ONLY"
    assert live_result.send_order(object()) is False
    assert live.calls == []


def test_live_arm_release_latch_refuses_until_mandate_verification() -> None:
    from types import SimpleNamespace

    from nexus_scalp.application.live_engine import LiveEngine

    auth = LiveExecutionAuthorization(mandate_digest=MANDATE_DIGEST)
    fake_engine = SimpleNamespace(
        execution_authorization=auth,
        config=SimpleNamespace(
            execution=SimpleNamespace(
                mode="LIVE",
                live_arming_enabled=False,
                authorization_mandate_digest=MANDATE_DIGEST,
            )
        ),
        _configured_execution_mode=lambda: "LIVE",
    )
    with pytest.raises(PermissionError, match="locked until mandate risk controls"):
        LiveEngine.arm_live_execution(fake_engine, LiveExecutionAuthorization.ARM_LIVE_PHRASE)
    assert auth.is_armed is False
