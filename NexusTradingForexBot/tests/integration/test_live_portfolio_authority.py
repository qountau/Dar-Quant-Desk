from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from nexus_scalp.domain.enums import OrderType
from nexus_scalp.domain.models import TradeOrder
from nexus_scalp.execution.lifecycle.dispatch import DispatchEngine
from nexus_scalp.execution.local_authorization import account_fingerprint
from nexus_scalp.risk.live_portfolio_authority import (
    DAILY_ENTRY_LIMIT,
    INSTRUMENT_ENTRY_LIMIT,
    LivePortfolioRiskAuthority,
    broker_correlation_key,
)
from nexus_scalp.risk.portfolio_guard import DurableEntryCounter, eat_day

NOW = datetime(2026, 12, 13, 10, 0, tzinfo=UTC)
ACCOUNT_RAW = SimpleNamespace(
    login=1234,
    server="Demo-Server",
    trade_mode=0,
    currency="USD",
    company="Example Broker",
    balance=10_000.0,
    equity=10_000.0,
    available=True,
)
TERMINAL_RAW = {
    "available": True,
    "connected": True,
    "path": "C:/MT5/terminal64.exe",
    "company": "Example Broker",
}


class FakeAuthorization:
    def __init__(self):
        self.observed = None
        self.approved = None

    def observe_account(self, fingerprint):
        if self.observed and self.observed != fingerprint:
            self.approved = None
        self.observed = fingerprint

    def is_account_approved(self, fingerprint):
        return bool(fingerprint and fingerprint == self.observed == self.approved)


def _catalog():
    rows = []
    for pair in (
        "EURUSD",
        "GBPUSD",
        "USDJPY",
        "USDCHF",
        "AUDUSD",
        "USDCAD",
        "NZDUSD",
        "GBPJPY",
        "EURJPY",
    ):
        rows.append(SimpleNamespace(name=pair, currency_base=pair[:3], currency_profit=pair[3:]))
    return rows


class FakeReadAdapter:
    def __init__(self):
        self.account = SimpleNamespace(**vars(ACCOUNT_RAW))
        self.terminal = dict(TERMINAL_RAW)
        self.positions = []
        self.pending = []
        self.orders = []
        self.deals = []
        self.catalog = _catalog()
        self.tick_age = 0.0
        self.fail_history = False

    def get_account_snapshot(self):
        return self.account

    def get_terminal_state(self):
        return dict(self.terminal)

    def get_symbol_catalog(self):
        return list(self.catalog)

    def get_all_positions(self):
        return list(self.positions)

    def get_pending_orders_snapshot(self):
        return list(self.pending)

    def get_history_orders(self, **_):
        if self.fail_history:
            raise RuntimeError("history IPC lost")
        return list(self.orders)

    def get_history_deals(self, **_):
        if self.fail_history:
            raise RuntimeError("history IPC lost")
        return list(self.deals)

    def get_symbol_snapshot(self, symbol):
        pair = next((p for p in _catalog() if p.name == symbol), None)
        if pair is None:
            pair = next((p for p in self.catalog if p.name == symbol), None)
        if pair is None:
            return SimpleNamespace(available=False, spec={}, tick={})
        stamp = NOW - timedelta(seconds=self.tick_age)
        return SimpleNamespace(
            available=True,
            captured_at=NOW,
            spec={
                "name": symbol,
                "currency_base": pair.currency_base,
                "currency_profit": pair.currency_profit,
                "point": 0.00001,
                "trade_contract_size": 100_000.0,
                "volume_min": 0.01,
                "volume_max": 100.0,
                "volume_step": 0.01,
            },
            tick={"bid": 1.1, "ask": 1.1, "time_utc": stamp.isoformat(), "spread_points": 0.0},
        )

    def order_calc_profit_snapshot(self, symbol, order_type, volume, price_open, price_close):
        value = (price_close - price_open) * 100_000.0 * volume
        if int(order_type) == 1:
            value *= -1
        return SimpleNamespace(available=True, value=value)


class FakeBreakers:
    def __init__(self):
        self._day = eat_day(NOW)
        self._day_start_equity = 10_000.0


class FakeRiskEngine:
    def __init__(self):
        self.breakers = FakeBreakers()
        self._kill_switch_active = False


def make_authority(tmp_path: Path, *, controls=None, adapter=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    read = adapter or FakeReadAdapter()
    auth = FakeAuthorization()
    fp = account_fingerprint(
        account={
            "login": read.account.login,
            "server": read.account.server,
            "trade_mode": read.account.trade_mode,
            "currency": read.account.currency,
            "company": read.account.company,
        },
        terminal=read.terminal,
    )
    auth.observe_account(fp)
    auth.approved = fp
    authority = LivePortfolioRiskAuthority(
        read_adapter=read,
        risk_engine=FakeRiskEngine(),
        authorization=auth,
        mandate_digest="8c6ae7d80683f0922a52f577dd4ea08b71ba81e366b9df2753949d3dd72024f5",
        ledger_path=tmp_path / "entries.sqlite3",
        clock=lambda: NOW,
        market_controls=controls,
        test_only_market_controls=controls is not None,
    )
    authority._peak_equity_provider = lambda: 10_000.0
    return authority, read, auth


def controls_for_tests():
    # Only an integration-fixture seam; LiveEngine never installs these
    # unapproved policy values. Risk limits always come from mandate constants.
    return {
        "broker_session_ok": True,
        "news_clear": True,
        "volatility_clear": True,
        "currency_concentration_limit": 1.0,
    }


def intent(*, symbol="EURUSD", stop_loss=1.099, entry=1.1, action="BUY", request_id="test-1"):
    return SimpleNamespace(
        request_id=request_id,
        symbol=symbol,
        action=action,
        proposed_entry=entry,
        stop_loss=stop_loss,
    )


def test_live_authority_reads_validated_evidence_and_deny_all_unapproved_controls(tmp_path):
    authority, _read, _auth = make_authority(tmp_path)
    result = authority.evaluate_entry(intent=intent(), volume=0.01)
    assert not result.allowed
    assert "news_calendar_blocked_or_unavailable" in result.reasons
    snapshot = authority._last_snapshot
    assert snapshot and snapshot.valid
    assert snapshot.account_currency == "USD" and snapshot.equity == 10_000
    assert len(snapshot.pair_to_symbol) == 9
    assert authority.status["live_mutations_enabled"] is False


def test_test_fixture_full_pipeline_reserves_records_and_is_idempotent(tmp_path):
    authority, _read, _auth = make_authority(tmp_path, controls=controls_for_tests())
    decision = authority.evaluate_entry(intent=intent(), volume=0.01)
    assert decision.allowed
    assert authority.reserve_entry(intent=intent(), volume=0.01, request_id="test-1")
    assert authority.record_result(
        intent=intent(), volume=0.01, accepted=True, broker_ticket=4321, outcome_status="ACCEPTED"
    )
    assert not authority.ledger.unresolved(authority._last_snapshot.account_fingerprint)
    assert authority.ledger.counts(
        authority._last_snapshot.account_fingerprint, eat_day(NOW), "EURUSD"
    ) == (1, 1)
    assert authority.record_result(
        intent=intent(), volume=0.01, accepted=True, broker_ticket=4321, outcome_status="ACCEPTED"
    )
    assert authority.ledger.counts(
        authority._last_snapshot.account_fingerprint, eat_day(NOW), "EURUSD"
    ) == (1, 1)


def test_dispatch_runs_authority_before_instrumented_mutation(tmp_path):
    authority, _, _ = make_authority(tmp_path)
    calls = []
    adapter = SimpleNamespace(send_order=lambda order: calls.append(order) or True)
    om = SimpleNamespace(
        entry_risk_decider=authority.evaluate_entry,
        reserve_entry_risk=authority.reserve_entry,
        entry_risk_result=authority.record_result,
        release_entry_risk=authority.release_entry,
        adapter=adapter,
        risk_engine=None,
        global_state="ACTIVE",
        _processed_orders={},
        _consecutive_failures=0,
        _clamp_dispatch_volume=lambda volume, **_: volume,
        audit=SimpleNamespace(log_execution=lambda *_: None, log_order=lambda **_: None),
    )
    order = TradeOrder(
        order_id="blocked-by-market-controls",
        symbol="EURUSD",
        order_type=OrderType.BUY,
        volume=0.01,
        price=1.1,
        stop_loss=1.099,
        take_profit=1.102,
        magic_number=1,
    )
    assert DispatchEngine(om).execute_order(order) is False
    assert calls == []


def test_invalid_account_identity_denied_and_no_mutation(tmp_path):
    adapter = FakeReadAdapter()
    adapter.account.login = 0
    authority, _, _ = make_authority(tmp_path, adapter=adapter)
    assert not authority.evaluate_entry(intent(), 0.01).allowed
    assert "account_fingerprint_invalid" in authority._last_snapshot.validation_errors


def test_stale_tick_evidence_denied(tmp_path):
    adapter = FakeReadAdapter()
    adapter.tick_age = 60
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests(), adapter=adapter)
    result = authority.evaluate_entry(intent(), 0.01)
    assert not result.allowed and any(x.startswith("stale_tick:") for x in result.reasons)


def test_missing_equity_denied(tmp_path):
    adapter = FakeReadAdapter()
    adapter.account.equity = None
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests(), adapter=adapter)
    result = authority.evaluate_entry(intent(), 0.01)
    assert not result.allowed and "account_equity_missing_or_invalid" in result.reasons


def test_missing_conversion_rate_denied(tmp_path):
    adapter = FakeReadAdapter()
    adapter.account.currency = "XTS"
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests(), adapter=adapter)
    result = authority.evaluate_entry(intent(), 0.01)
    assert not result.allowed and "account_currency_conversion_unavailable" in result.reasons


def test_missing_protective_stop_denied(tmp_path):
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests())
    result = authority.evaluate_entry(intent(stop_loss=0), 0.01)
    assert not result.allowed and "proposed_entry_or_protective_stop_missing" in result.reasons


def test_individual_risk_cap_is_exactly_quarter_percent(tmp_path):
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests())
    result = authority.evaluate_entry(intent(stop_loss=1.07), 0.01)
    assert not result.allowed
    assert "individual_trade_risk_limit_exceeded" in result.reasons


def test_aggregate_open_risk_limit_denies(tmp_path):
    adapter = FakeReadAdapter()
    adapter.positions = [
        SimpleNamespace(
            available=True,
            ticket=1,
            symbol="EURUSD",
            type=0,
            volume=1.0,
            price_open=1.1,
            price_current=1.1,
            sl=1.09,
            tp=1.12,
        )
    ]
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests(), adapter=adapter)
    result = authority.evaluate_entry(intent(), 0.01)
    assert not result.allowed and "aggregate_open_risk_limit_exceeded" in result.reasons


def test_leverage_limit_denies(tmp_path):
    adapter = FakeReadAdapter()
    adapter.positions = [
        SimpleNamespace(
            available=True,
            ticket=1,
            symbol="EURUSD",
            type=0,
            volume=1.0,
            price_open=1.1,
            price_current=1.1,
            sl=1.099,
            tp=1.12,
        )
    ]
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests(), adapter=adapter)
    result = authority.evaluate_entry(intent(), 0.01)
    assert not result.allowed and "gross_effective_leverage_limit_exceeded" in result.reasons


def test_daily_accepted_entry_limit_is_six(tmp_path):
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests())
    fp = authority._last_snapshot.account_fingerprint if authority._last_snapshot else None
    if not fp:
        authority.read_snapshot()
        fp = authority._last_snapshot.account_fingerprint
    for index in range(DAILY_ENTRY_LIMIT):
        authority.ledger.record_accepted(fp, eat_day(NOW), "GBPUSD", f"prior-{index}", NOW)
    result = authority.evaluate_entry(intent(), 0.01)
    assert not result.allowed and "daily_accepted_entry_limit_reached" in result.reasons


def test_instrument_entry_limit_is_two(tmp_path):
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests())
    authority.read_snapshot()
    fp = authority._last_snapshot.account_fingerprint
    for index in range(INSTRUMENT_ENTRY_LIMIT):
        authority.ledger.record_accepted(fp, eat_day(NOW), "EURUSD", f"eur-{index}", NOW)
    result = authority.evaluate_entry(intent(), 0.01)
    assert not result.allowed and "symbol_daily_accepted_entry_limit_reached" in result.reasons


def test_three_position_limit_includes_manual_positions(tmp_path):
    adapter = FakeReadAdapter()
    adapter.positions = [
        SimpleNamespace(
            available=True,
            ticket=i,
            symbol="EURUSD",
            type=0,
            volume=0.01,
            price_open=1.1,
            price_current=1.1,
            sl=1.099,
            tp=1.12,
        )
        for i in range(3)
    ]
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests(), adapter=adapter)
    result = authority.evaluate_entry(intent(), 0.01)
    assert not result.allowed and "maximum_positions_reached" in result.reasons


def test_unknown_outcome_keeps_reservation_across_restart(tmp_path):
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests())
    assert authority.reserve_entry(intent(), 0.01, "unknown-1")
    assert authority.record_result(
        intent=intent(request_id="unknown-1"), volume=0.01, accepted=False, outcome_status="UNKNOWN"
    )
    fp = authority._last_snapshot.account_fingerprint
    restarted = DurableEntryCounter(tmp_path / "entries.sqlite3")
    assert restarted.unresolved(fp)[0]["state"] == "UNKNOWN"


def test_timeout_and_connection_loss_are_not_released(tmp_path):
    for request_id in ("timeout", "connection-loss"):
        authority, _, _ = make_authority(tmp_path / request_id, controls=controls_for_tests())
        assert authority.reserve_entry(intent(request_id=request_id), 0.01, request_id)
        authority.record_result(
            intent=intent(request_id=request_id),
            volume=0.01,
            accepted=False,
            outcome_status="UNKNOWN",
        )
        assert authority.ledger.unresolved(authority._last_snapshot.account_fingerprint)


def test_reconciliation_matches_accepted_order_and_deals_once(tmp_path):
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests())
    req = "history-linked"
    assert authority.reserve_entry(intent(request_id=req), 0.01, req)
    key = broker_correlation_key(req)
    snapshot = authority.read_snapshot()
    order = {
        "ticket": 100,
        "symbol": "EURUSD",
        "comment": key,
        "state": 3,
        "volume_initial": 0.02,
        "time_setup": int(NOW.timestamp()),
        "accepted_at": NOW,
    }
    deals = [
        {"ticket": 201, "order": 100, "symbol": "EURUSD", "volume": 0.01},
        {"ticket": 202, "order": 100, "symbol": "EURUSD", "volume": 0.01},
    ]
    result1 = authority.ledger.reconcile_broker_records(
        snapshot.account_fingerprint, [order], deals, NOW
    )
    result2 = authority.ledger.reconcile_broker_records(
        snapshot.account_fingerprint, [order], deals, NOW
    )
    assert result1["matched_orders"] == 1 and result2["matched_orders"] == 1
    assert authority.ledger.counts(snapshot.account_fingerprint, eat_day(NOW), "EURUSD") == (1, 1)
    assert (
        authority.ledger.result_state(snapshot.account_fingerprint, req)["status"] == "PARTIAL_FILL"
    )
    links = authority.ledger.broker_links(snapshot.account_fingerprint, req)
    assert {row["record_kind"] for row in links} == {"ORDER", "DEAL"}
    assert len([row for row in links if row["record_kind"] == "DEAL"]) == 2


def test_unmatched_broker_order_is_imported_and_reported(tmp_path):
    authority, _, _ = make_authority(tmp_path)
    authority.read_snapshot()
    fp = authority._last_snapshot.account_fingerprint
    row = {
        "ticket": 777,
        "symbol": "EURUSD",
        "comment": "manual",
        "state": 4,
        "volume_initial": 0.01,
        "accepted_at": NOW,
    }
    result = authority.ledger.reconcile_broker_records(fp, [row], [], NOW)
    assert result["status"] == "INCONSISTENCIES_FOUND"
    assert result["unmatched_broker_orders_imported"] == 1
    assert authority.ledger.counts(fp, eat_day(NOW), "EURUSD") == (1, 1)


def test_definitive_rejection_releases_only_after_history_proves_no_fill(tmp_path):
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests())
    req = "reject-me"
    assert authority.reserve_entry(intent(request_id=req), 0.01, req)
    snap = authority.read_snapshot()
    row = {
        "ticket": 881,
        "symbol": "EURUSD",
        "comment": broker_correlation_key(req),
        "state": 5,
        "volume_initial": 0.01,
        "accepted_at": NOW,
    }
    result = authority.ledger.reconcile_broker_records(snap.account_fingerprint, [row], [], NOW)
    assert not result["unresolved_reservations"]
    assert authority.ledger.counts(snap.account_fingerprint, eat_day(NOW), "EURUSD") == (0, 0)


def test_duplicate_history_reconciliation_is_idempotent(tmp_path):
    authority, _, _ = make_authority(tmp_path)
    authority.read_snapshot()
    fp = authority._last_snapshot.account_fingerprint
    order = {
        "ticket": 888,
        "symbol": "GBPUSD",
        "comment": "external",
        "state": 4,
        "volume_initial": 0.01,
        "accepted_at": NOW,
    }
    authority.ledger.reconcile_broker_records(fp, [order], [], NOW)
    authority.ledger.reconcile_broker_records(fp, [order], [], NOW)
    assert authority.ledger.counts(fp, eat_day(NOW), "GBPUSD") == (1, 1)


def test_broker_history_failure_denies_new_entry(tmp_path):
    adapter = FakeReadAdapter()
    adapter.fail_history = True
    authority, _, _ = make_authority(tmp_path, adapter=adapter)
    result = authority.evaluate_entry(intent(), 0.01)
    assert not result.allowed and "portfolio_evidence_or_evaluation_failed" in result.reasons


def test_account_change_clears_approval_and_blocks(tmp_path):
    authority, adapter, auth = make_authority(tmp_path, controls=controls_for_tests())
    adapter.account = SimpleNamespace(
        login=9999,
        server="Demo-Server",
        trade_mode=0,
        currency="USD",
        company="Example Broker",
        balance=10_000.0,
        equity=10_000.0,
        available=True,
    )
    result = authority.evaluate_entry(intent(), 0.01)
    assert (
        not result.allowed
        and "account_identity_not_locally_approved" in authority._last_snapshot.validation_errors
    )
    assert auth.approved is None


def test_native_read_provider_unavailable_denies(tmp_path):
    class Broken(FakeReadAdapter):
        def get_account_snapshot(self):
            raise RuntimeError("terminal unavailable")

    authority, _, _ = make_authority(tmp_path, adapter=Broken())
    assert not authority.evaluate_entry(intent(), 0.01).allowed


@pytest.mark.parametrize(
    "scenario",
    [
        "invalid_identity",
        "stale_tick",
        "missing_equity",
        "missing_conversion",
        "missing_stop",
        "aggregate_risk",
        "leverage",
        "daily_limit",
        "symbol_limit",
        "position_limit",
        "account_change",
        "history_unavailable",
        "unapproved_controls",
    ],
)
def test_each_denial_scenario_is_stopped_before_broker_mutation(tmp_path, scenario):
    read = FakeReadAdapter()
    controls = controls_for_tests()
    order_stop = 1.099
    if scenario == "invalid_identity":
        read.account.login = 0
    elif scenario == "stale_tick":
        read.tick_age = 60
    elif scenario == "missing_equity":
        read.account.equity = None
    elif scenario == "missing_conversion":
        read.account.currency = "XTS"
    elif scenario == "missing_stop":
        order_stop = 0.1
    elif scenario == "aggregate_risk":
        read.positions = [
            SimpleNamespace(
                available=True,
                ticket=4,
                symbol="EURUSD",
                type=0,
                volume=1.0,
                price_open=1.1,
                price_current=1.1,
                sl=1.09,
                tp=1.12,
            )
        ]
    elif scenario == "leverage":
        read.positions = [
            SimpleNamespace(
                available=True,
                ticket=5,
                symbol="EURUSD",
                type=0,
                volume=1.0,
                price_open=1.1,
                price_current=1.1,
                sl=1.099,
                tp=1.12,
            )
        ]
    elif scenario == "position_limit":
        read.positions = [
            SimpleNamespace(
                available=True,
                ticket=i,
                symbol="EURUSD",
                type=0,
                volume=0.01,
                price_open=1.1,
                price_current=1.1,
                sl=1.099,
                tp=1.12,
            )
            for i in range(3)
        ]
    elif scenario == "history_unavailable":
        read.fail_history = True
    elif scenario == "unapproved_controls":
        controls = None

    authority, read, _auth = make_authority(tmp_path / scenario, controls=controls, adapter=read)
    if scenario == "account_change":
        read.account = SimpleNamespace(
            login=9999,
            server="Demo-Server",
            trade_mode=0,
            currency="USD",
            company="Example Broker",
            balance=10_000.0,
            equity=10_000.0,
            available=True,
        )
    if scenario == "daily_limit":
        authority.read_snapshot()
        fp = authority._last_snapshot.account_fingerprint
        for index in range(DAILY_ENTRY_LIMIT):
            authority.ledger.record_accepted(fp, eat_day(NOW), "GBPUSD", f"daily-{index}", NOW)
    if scenario == "symbol_limit":
        authority.read_snapshot()
        fp = authority._last_snapshot.account_fingerprint
        for index in range(INSTRUMENT_ENTRY_LIMIT):
            authority.ledger.record_accepted(fp, eat_day(NOW), "EURUSD", f"symbol-{index}", NOW)

    submitted = []
    om = SimpleNamespace(
        entry_risk_decider=authority.evaluate_entry,
        reserve_entry_risk=authority.reserve_entry,
        entry_risk_result=authority.record_result,
        release_entry_risk=authority.release_entry,
        adapter=SimpleNamespace(send_order=submitted.append),
        risk_engine=None,
        global_state="ACTIVE",
        _processed_orders={},
        _consecutive_failures=0,
        _clamp_dispatch_volume=lambda volume, **_: volume,
        audit=SimpleNamespace(log_execution=lambda *_: None, log_order=lambda **_: None),
    )
    trade = TradeOrder(
        order_id=f"denied-{scenario}",
        symbol="EURUSD",
        order_type=OrderType.BUY,
        volume=0.01,
        price=1.1,
        stop_loss=order_stop,
        take_profit=1.102,
        magic_number=1,
    )
    assert not DispatchEngine(om).execute_order(trade)
    assert submitted == [], f"mutation path was called for denied scenario {scenario}"


def test_dispatch_checker_exception_never_calls_broker(tmp_path):
    sent = []
    om = SimpleNamespace(
        entry_risk_decider=lambda **_: (_ for _ in ()).throw(RuntimeError("evidence down")),
        entry_risk_result=lambda **_: True,
        reserve_entry_risk=lambda **_: True,
        release_entry_risk=lambda **_: True,
        adapter=SimpleNamespace(send_order=sent.append),
        risk_engine=None,
        global_state="ACTIVE",
        _processed_orders={},
        _consecutive_failures=0,
        _clamp_dispatch_volume=lambda v, **_: v,
        audit=SimpleNamespace(log_execution=lambda *_: None, log_order=lambda **_: None),
    )
    order = TradeOrder(
        order_id="checker-error",
        symbol="EURUSD",
        order_type=OrderType.BUY,
        volume=0.01,
        price=1.1,
        stop_loss=1.099,
        take_profit=1.102,
        magic_number=1,
    )
    assert not DispatchEngine(om).execute_order(order)
    assert sent == []


def test_unmatched_orphan_deal_is_reported(tmp_path):
    authority, _, _ = make_authority(tmp_path)
    authority.read_snapshot()
    fp = authority._last_snapshot.account_fingerprint
    deal = {"ticket": 901, "order": 404, "symbol": "EURUSD", "volume": 0.01}
    result = authority.ledger.reconcile_broker_records(fp, [], [deal], NOW)
    assert result["status"] == "INCONSISTENCIES_FOUND"
    assert result["unmatched"][0]["kind"] == "UNMATCHED_BROKER_DEAL"


def test_correlation_key_is_stable_and_within_mt5_comment_limit():
    key = broker_correlation_key("proposal-unique-123")
    assert key == broker_correlation_key("proposal-unique-123")
    assert key.startswith("NQ-") and len(key) <= 31


def test_dispatch_accepted_response_persists_ticket_and_correlation(tmp_path):
    authority, _read, _auth = make_authority(tmp_path, controls=controls_for_tests())
    received = []
    adapter = SimpleNamespace(send_order=lambda order: received.append(order) or True)
    om = SimpleNamespace(
        entry_risk_decider=authority.evaluate_entry,
        reserve_entry_risk=authority.reserve_entry,
        entry_risk_result=authority.record_result,
        release_entry_risk=authority.release_entry,
        adapter=adapter,
        risk_engine=None,
        global_state="ACTIVE",
        _processed_orders={},
        _consecutive_failures=0,
        _clamp_dispatch_volume=lambda volume, **_: volume,
        audit=SimpleNamespace(log_execution=lambda *_: None, log_order=lambda **_: None),
    )
    order = TradeOrder(
        order_id="dispatch-success",
        symbol="EURUSD",
        order_type=OrderType.BUY,
        volume=0.01,
        price=1.1,
        stop_loss=1.099,
        take_profit=1.102,
        magic_number=1,
    )
    assert DispatchEngine(om).execute_order(order)
    assert len(received) == 1 and received[0].comment.startswith("NQ-")
    fp = authority._last_snapshot.account_fingerprint
    assert authority.ledger.counts(fp, eat_day(NOW), "EURUSD") == (1, 1)


def test_dispatch_timeout_records_unknown_without_releasing(tmp_path):
    authority, _read, _auth = make_authority(tmp_path, controls=controls_for_tests())

    def timeout(_order):
        raise TimeoutError("response lost after submit")

    om = SimpleNamespace(
        entry_risk_decider=authority.evaluate_entry,
        reserve_entry_risk=authority.reserve_entry,
        entry_risk_result=authority.record_result,
        release_entry_risk=authority.release_entry,
        adapter=SimpleNamespace(send_order=timeout),
        risk_engine=None,
        global_state="ACTIVE",
        _processed_orders={},
        _consecutive_failures=0,
        _clamp_dispatch_volume=lambda volume, **_: volume,
        audit=SimpleNamespace(log_execution=lambda *_: None, log_order=lambda **_: None),
    )
    order = TradeOrder(
        order_id="dispatch-timeout",
        symbol="EURUSD",
        order_type=OrderType.BUY,
        volume=0.01,
        price=1.1,
        stop_loss=1.099,
        take_profit=1.102,
        magic_number=1,
    )
    assert not DispatchEngine(om).execute_order(order)
    assert om.global_state == "SAFE_MODE"
    assert (
        authority.ledger.unresolved(authority._last_snapshot.account_fingerprint)[0]["state"]
        == "UNKNOWN"
    )


def test_cancelled_no_fill_releases_unsubmitted_capacity(tmp_path):
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests())
    req = "cancel-no-fill"
    assert authority.reserve_entry(intent(request_id=req), 0.01, req)
    snapshot = authority.read_snapshot()
    row = {
        "ticket": 990,
        "symbol": "EURUSD",
        "comment": broker_correlation_key(req),
        "state": 2,
        "volume_initial": 0.01,
        "accepted_at": NOW,
    }
    result = authority.ledger.reconcile_broker_records(snapshot.account_fingerprint, [row], [], NOW)
    assert result["unresolved_reservations"] == []
    assert authority.ledger.counts(snapshot.account_fingerprint, eat_day(NOW), "EURUSD") == (0, 0)


def test_full_fill_and_multiple_deals_count_as_one_entry(tmp_path):
    authority, _, _ = make_authority(tmp_path, controls=controls_for_tests())
    req = "full-fill"
    assert authority.reserve_entry(intent(request_id=req), 0.02, req)
    snapshot = authority.read_snapshot()
    order = {
        "ticket": 991,
        "symbol": "EURUSD",
        "comment": broker_correlation_key(req),
        "state": 4,
        "volume_initial": 0.02,
        "accepted_at": NOW,
    }
    deals = [
        {"ticket": 301, "order": 991, "symbol": "EURUSD", "volume": 0.01},
        {"ticket": 302, "order": 991, "symbol": "EURUSD", "volume": 0.01},
    ]
    authority.ledger.reconcile_broker_records(snapshot.account_fingerprint, [order], deals, NOW)
    assert authority.ledger.counts(snapshot.account_fingerprint, eat_day(NOW), "EURUSD") == (1, 1)
    assert authority.ledger.result_state(snapshot.account_fingerprint, req)["status"] == "FILLED"


def test_unapproved_market_policy_cannot_be_overridden_by_database_config(tmp_path):
    authority, _, _ = make_authority(tmp_path)
    assert authority.market_controls is None
    assert not authority.evaluate_entry(intent(), 0.01).allowed
    assert set(authority._last_denial).intersection(
        {
            "news_calendar_blocked_or_unavailable",
            "volatility_limit_missing_or_exceeded",
            "currency_concentration_limit_unapproved",
        }
    )


def test_existing_entry_ledger_schema_migrates_idempotently(tmp_path):
    import sqlite3

    path = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE accepted_entries (account_id TEXT NOT NULL,eat_day TEXT NOT NULL,"
            "symbol TEXT NOT NULL,request_id TEXT NOT NULL,accepted_at TEXT NOT NULL,"
            "PRIMARY KEY(account_id,request_id))"
        )
        db.execute(
            "CREATE TABLE entry_reservations (account_id TEXT NOT NULL,eat_day TEXT NOT NULL,"
            "symbol TEXT NOT NULL,request_id TEXT NOT NULL,reserved_at TEXT NOT NULL,state TEXT NOT NULL,"
            "PRIMARY KEY(account_id,request_id))"
        )
    ledger = DurableEntryCounter(path)
    DurableEntryCounter(path)
    with sqlite3.connect(path) as db:
        accepted_columns = {row[1] for row in db.execute("PRAGMA table_info(accepted_entries)")}
        reservation_columns = {
            row[1] for row in db.execute("PRAGMA table_info(entry_reservations)")
        }
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"broker_order_id", "correlation_key"} <= accepted_columns
    assert "correlation_key" in reservation_columns
    assert {"entry_results", "entry_broker_links", "unmatched_broker_entries"} <= tables
    assert ledger.counts("missing", eat_day(NOW), "EURUSD") == (0, 0)


def test_evidence_and_result_paths_remain_read_only():
    # The authority exposes reads and local persistence only; mutation is not
    # implemented by this service. Real submit adapters are independently gated.
    forbidden = {"order_send", "modify_position", "close_position", "cancel_pending_order"}
    assert forbidden.isdisjoint(set(dir(LivePortfolioRiskAuthority)))
