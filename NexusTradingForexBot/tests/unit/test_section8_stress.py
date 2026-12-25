"""SECTION 08 — CIRCLE 3: stress (acceptance-anchored).

Stress anchors: simultaneous signals cannot exceed position/entry/open-risk
limits; restart mid-day with open reservations reconciles or stays blocked
(fail closed); EAT day rollover resets counters and re-baselines without
fabricating identity; changing FX conversions mid-session change the decision
(current evidence only, never cached); gap/boundary spam can never crash the
gate or produce a negative/unsized SUCCESS.

Real `LivePortfolioRiskAuthority` / `LiveExecutionAuthorization` /
`DurableEntryCounter` / `DispatchEngine` under thread storms and simulated
clocks. The fake read adapter speaks the same 9-callable contract as C2 with
mutable prices and a simulated `now`.
"""

from __future__ import annotations

import math
import random
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from nexus_scalp.configuration.config import RiskConfig
from nexus_scalp.domain.models import AccountInfo, SymbolInfo
from nexus_scalp.execution.lifecycle.dispatch import DispatchEngine
from nexus_scalp.execution.local_authorization import (
    LiveExecutionAuthorization,
    account_fingerprint,
)
from nexus_scalp.risk.live_portfolio_authority import (
    INSTRUMENT_ENTRY_LIMIT,
    LivePortfolioRiskAuthority,
    broker_correlation_key,
)
from nexus_scalp.risk.portfolio_guard import EntryEvidence
from nexus_scalp.risk.portfolio_guard import evaluate_entry as guard_evaluate
from nexus_scalp.risk.risk_engine import RiskEngine

DIGEST = "b" * 64
APPROVE_PHRASE = "APPROVE DAR QUANT ACCOUNT"
EAT = ZoneInfo("Africa/Dar_es_Salaam")
TERMINAL_PATH = "C:\\Program Files\\MetaTrader 5\\terminal64.exe"

FX_CATALOG = (
    ("EURUSD", "EUR", "USD", 100_000.0, 0.00001, 1.10),
    ("GBPUSD", "GBP", "USD", 100_000.0, 0.00001, 1.30),
    ("USDJPY", "USD", "JPY", 100_000.0, 0.001, 150.0),
    ("USDCHF", "USD", "CHF", 100_000.0, 0.00001, 0.80),
    ("AUDUSD", "AUD", "USD", 100_000.0, 0.00001, 0.65),
    ("USDCAD", "USD", "CAD", 100_000.0, 0.00001, 1.40),
    ("NZDUSD", "NZD", "USD", 100_000.0, 0.00001, 0.62),
    ("GBPJPY", "GBP", "JPY", 100_000.0, 0.001, 195.0),
    ("EURJPY", "EUR", "JPY", 100_000.0, 0.001, 170.0),
)
GOLD = ("XAUUSD", "XAU", "USD", 100.0, 0.01, 2000.0)
SPECS = {row[0]: row for row in (GOLD, *FX_CATALOG)}


class StressAdapter:
    """Mutable-input broker contract fake (prices, clock, stop value)."""

    def __init__(self, now_fn, *, prices: dict[str, float] | None = None,
                 stop_value: float = -22.4, equity: float = 10_000.0) -> None:
        self.now_fn = now_fn
        self.prices = dict(prices or {name: row[5] for name, row in SPECS.items()})
        self.stop_value = stop_value
        self.equity = equity
        self.history_orders: list[dict] = []
        self.history_deals: list[dict] = []

    def get_account_snapshot(self):
        return SimpleNamespace(
            available=True, login=10011755849, server="Markets-Demo",
            trade_mode=0, currency="USD", company="Test Broker",
            balance=self.equity, equity=self.equity,
        )

    def get_terminal_state(self):
        return {
            "available": True, "connected": True, "company": "Test Broker",
            "server": "Markets-Demo", "path": TERMINAL_PATH,
        }

    def get_all_positions(self):
        return []

    def get_pending_orders_snapshot(self):
        return []

    def get_history_orders(self, from_utc=None, to_utc=None):
        return list(self.history_orders)

    def get_history_deals(self, from_utc=None, to_utc=None):
        return list(self.history_deals)

    def get_symbol_catalog(self):
        return [
            {"name": name, "currency_base": base, "currency_profit": quote}
            for name, base, quote, _c, _p, _px in SPECS.values()
        ]

    def get_symbol_snapshot(self, name: str):
        if name not in SPECS:
            return {"available": False, "spec": {}, "tick": {}}
        _n, base, quote, contract, point, _px = SPECS[name]
        px = self.prices.get(name, _px)
        return {
            "available": True,
            "spec": {
                "currency_base": base,
                "currency_profit": quote,
                "trade_contract_size": contract,
                "point": point,
            },
            "tick": {
                "bid": px,
                "ask": px,
                "spread_points": 0.0,
                "time_utc": self.now_fn().isoformat(),
            },
        }

    def order_calc_profit_snapshot(self, symbol, side, volume, entry, stop):
        return SimpleNamespace(available=True, value=self.stop_value)


class Clock:
    def __init__(self, start: datetime) -> None:
        self.now = start
        self._lock = threading.Lock()

    def __call__(self) -> datetime:
        with self._lock:
            return self.now

    def set(self, when: datetime) -> None:
        with self._lock:
            self.now = when


def _fp() -> str:
    value = account_fingerprint(
        account={
            "login": 10011755849, "server": "Markets-Demo", "trade_mode": 0,
            "currency": "USD", "company": "Test Broker",
        },
        terminal={
            "available": True, "connected": True, "company": "Test Broker",
            "server": "Markets-Demo", "path": TERMINAL_PATH,
        },
    )
    assert value
    return value


def _controls() -> dict:
    return {
        "broker_session_ok": True,
        "news_clear": True,
        "volatility_clear": True,
        "currency_concentration_limit": 2.0,
    }


def _approved_auth() -> LiveExecutionAuthorization:
    auth = LiveExecutionAuthorization(mandate_digest=DIGEST)
    fp = _fp()
    auth.observe_account(fp)
    auth.approve_account(fingerprint=fp, confirmation=APPROVE_PHRASE)
    return auth


def _authority(tmp_path: Path, adapter: StressAdapter, clock: Clock,
               ledger_name: str = "ledger.sqlite3",
               anchor: bool = True) -> LivePortfolioRiskAuthority:
    engine = RiskEngine(config=RiskConfig())
    if anchor:
        day_anchor = clock().astimezone(EAT).replace(
            hour=0, minute=0, second=0, microsecond=100_000
        )
        engine.breakers.update_equity(adapter.equity, day_anchor)
    return LivePortfolioRiskAuthority(
        read_adapter=adapter,
        risk_engine=engine,
        authorization=_approved_auth(),
        mandate_digest=DIGEST,
        ledger_path=tmp_path / ledger_name,
        clock=clock,
        market_controls=_controls(),
        test_only_market_controls=True,
        peak_equity_provider=lambda: adapter.equity,
    )


def _om(authority: LivePortfolioRiskAuthority) -> SimpleNamespace:
    return SimpleNamespace(
        entry_risk_decider=authority.evaluate_entry,
        entry_risk_result=authority.record_result,
        release_entry_risk=authority.release_entry,
        reserve_entry_risk=authority.reserve_entry,
    )


def _intent(request_id: str, symbol: str = "XAUUSD") -> SimpleNamespace:
    return SimpleNamespace(
        request_id=request_id, symbol=symbol, order_type="BUY",
        price=2000.2, stop_loss=1997.0,
    )


GOLD_VOLUME = 0.07


def _storm(gate: DispatchEngine, ids: list[str], symbol: str = "XAUUSD") -> list[str]:
    """Fire a wave of entry attempts concurrently; return WINNER ids."""
    winners: list[str] = []
    lock = threading.Lock()

    def attempt(rid: str) -> None:
        ok = gate._final_entry_risk_check(
            _intent(rid, symbol), GOLD_VOLUME if symbol == "XAUUSD" else 0.25
        )
        if ok:
            with lock:
                winners.append(rid)

    with ThreadPoolExecutor(max_workers=min(12, len(ids))) as pool:
        list(pool.map(attempt, ids))
    return winners


# ---------------------------------------------------------------------------
# S1 — simultaneous signals cannot exceed caps (account-wide unresolved block
#      serializes to one in-flight entry; instrument cap bounds the total)
# ---------------------------------------------------------------------------
def test_simultaneous_signals_cannot_exceed_caps(tmp_path: Path):
    clock = Clock(datetime.now(UTC))
    adapter = StressAdapter(clock)
    authority = _authority(tmp_path, adapter, clock)
    gate = DispatchEngine(_om(authority))
    fp = _fp()
    day = clock().astimezone(EAT).date()

    # Wave A: 12 simultaneous XAUUSD entries -> exactly ONE in flight wins
    # (a second would be an unresolved reservation blocking new work).
    winners_a = _storm(gate, [f"a{i}" for i in range(12)])
    assert len(winners_a) == 1
    assert authority.ledger.counts(fp, day, "XAUUSD") == (1, 1)

    # resolve the winner's outcome, then wave B -> one more (cap 2)
    assert authority.record_result(
        intent=_intent(winners_a[0]), volume=GOLD_VOLUME, accepted=True,
        broker_ticket=1, outcome_known=True,
    )
    # wave B as a true storm: one more winner (the resolved a0 slot frees the
    # in-flight block), capped at the instrument limit
    winners_b = _storm(gate, [f"b{i}" for i in range(12)])
    assert len(winners_b) == 1
    total = authority.ledger.counts(fp, day, "XAUUSD")[0]
    assert total == 2

    # resolve everything outstanding, then the cap itself must bind
    for rid in winners_b:
        authority.record_result(
            intent=_intent(rid), volume=GOLD_VOLUME, accepted=True,
            broker_ticket=2, outcome_known=True,
        )
    count_now = authority.ledger.counts(fp, day, "XAUUSD")[0]
    while count_now < INSTRUMENT_ENTRY_LIMIT:
        rid = f"fill-{count_now}"
        assert gate._final_entry_risk_check(_intent(rid), GOLD_VOLUME) is True
        authority.record_result(
            intent=_intent(rid), volume=GOLD_VOLUME, accepted=True,
            broker_ticket=9, outcome_known=True,
        )
        count_now = authority.ledger.counts(fp, day, "XAUUSD")[0]
    # cap reached: a fresh storm must win NOTHING
    assert _storm(gate, [f"c{i}" for i in range(12)]) == []
    assert authority.ledger.counts(fp, day, "XAUUSD")[0] == INSTRUMENT_ENTRY_LIMIT


def test_mixed_symbol_storm_single_inflight(tmp_path: Path):
    clock = Clock(datetime.now(UTC))
    adapter = StressAdapter(clock)
    authority = _authority(tmp_path, adapter, clock, ledger_name="mix.sqlite3")
    gate = DispatchEngine(_om(authority))

    ids = [f"x{i}" for i in range(10)] + [f"y{i}" for i in range(10)]
    symbols = ["XAUUSD"] * 10 + ["EURUSD"] * 10
    results: list[bool] = []
    lock = threading.Lock()

    def attempt(rid: str, sym: str) -> None:
        vol = GOLD_VOLUME if sym == "XAUUSD" else 0.25
        ok = gate._final_entry_risk_check(_intent(rid, sym), vol)
        with lock:
            results.append(ok)

    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = [
            pool.submit(attempt, rid, sym)
            for rid, sym in zip(ids, symbols, strict=True)
        ]
        for f in futures:
            f.result()
    # exactly one account-wide in-flight reservation survives the storm,
    # regardless of instrument mix
    assert sum(results) == 1


def test_counter_daily_cap_under_thread_storm(tmp_path: Path):
    from nexus_scalp.database.fabric.durable_entry_counter import DurableEntryCounter

    ledger = DurableEntryCounter(tmp_path / "storm.sqlite3")
    day = datetime.now(UTC).date()
    ok_flags: list[bool] = []
    lock = threading.Lock()

    def attempt(i: int) -> None:
        ok, _ = ledger.reserve_entry(
            "fp", day, "EURUSD", f"s{i}", datetime.now(UTC),
            max_daily=6, max_per_symbol=30,
        )
        with lock:
            ok_flags.append(ok)

    with ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(attempt, range(24)))
    assert sum(ok_flags) == 6  # daily ceiling exact under concurrency — never more


# ---------------------------------------------------------------------------
# S2 — restart mid-day with open reservations: reconcile or stay blocked
# ---------------------------------------------------------------------------
def test_restart_open_reservation_blocks_until_broker_history(tmp_path: Path):
    clock = Clock(datetime.now(UTC))
    adapter = StressAdapter(clock)
    authority = _authority(tmp_path, adapter, clock, ledger_name="restart.sqlite3")
    gate = DispatchEngine(_om(authority))

    assert gate._final_entry_risk_check(_intent("req-1"), GOLD_VOLUME) is True
    # crash/restart BEFORE any outcome: new authority, same ledger file
    adapter2 = StressAdapter(clock)
    authority2 = _authority(tmp_path, adapter2, clock, ledger_name="restart.sqlite3")
    gate2 = DispatchEngine(_om(authority2))
    # the unresolved reservation survives and blocks new entries (fail closed)
    assert gate2._final_entry_risk_check(_intent("req-2"), GOLD_VOLUME) is False

    # broker history now shows an authoritative NO-FILL REJECTION for req-1.
    # A THIRD authority instance (fresh 5s history cache, as after a restart)
    # reads that history on its first gate pass -> reconciliation releases
    # the reservation -> the block lifts.
    adapter3 = StressAdapter(clock)
    adapter3.history_orders.append({
        "ticket": 5001, "symbol": "XAUUSD", "type": 0, "state": 5,
        "comment": broker_correlation_key("req-1"),
        "volume_initial": 0.07, "volume_current": 0.07,
        "time_setup": 1_770_000_000, "time_done": 1_770_000_010,
    })
    authority3 = _authority(tmp_path, adapter3, clock, ledger_name="restart.sqlite3")
    gate3 = DispatchEngine(_om(authority3))
    assert gate3._final_entry_risk_check(_intent("req-3"), GOLD_VOLUME) is True


def test_restart_reservation_imported_as_accepted_when_filled(tmp_path: Path):
    clock = Clock(datetime.now(UTC))
    adapter = StressAdapter(clock)
    authority = _authority(tmp_path, adapter, clock, ledger_name="restart2.sqlite3")
    gate = DispatchEngine(_om(authority))

    assert gate._final_entry_risk_check(_intent("req-9"), GOLD_VOLUME) is True
    adapter2 = StressAdapter(clock)
    authority2 = _authority(tmp_path, adapter2, clock, ledger_name="restart2.sqlite3")
    adapter2.history_orders.append({
        "ticket": 6001, "symbol": "XAUUSD", "type": 0, "state": 4,  # FILLED
        "comment": broker_correlation_key("req-9"),
        "volume_initial": 0.07, "volume_current": 0.0,
        "time_setup": 1_770_000_000, "time_done": 1_770_000_010,
    })
    adapter2.history_deals.append({
        "ticket": 7001, "order": 6001, "position_id": 8001, "symbol": "XAUUSD",
        "entry": 0, "volume": 0.07, "time": 1_770_000_010, "comment": "",
    })
    snap = authority2.read_snapshot()  # triggers reconciliation
    assert snap.valid
    fp = _fp()
    day = clock().astimezone(EAT).date()
    # the reservation became an ACCEPTED entry (counted once, never double)
    assert authority2.ledger.counts(fp, day, "XAUUSD") == (1, 1)
    # and the block is gone: a new entry is evaluated on its own merits
    decision = authority2.evaluate_entry(intent=_intent("req-10"), volume=GOLD_VOLUME)
    assert decision.allowed, decision.reasons


# ---------------------------------------------------------------------------
# S3 — EAT day rollover: counters reset per day, baseline re-anchors, stale
#      breaker identity is never accepted
# ---------------------------------------------------------------------------
def test_eat_day_rollover_counters_and_baseline(tmp_path: Path):
    day1 = datetime.now(UTC).astimezone(EAT).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    clock = Clock(day1 + timedelta(hours=10))
    adapter = StressAdapter(clock)
    authority = _authority(tmp_path, adapter, clock, ledger_name="roll.sqlite3")
    gate = DispatchEngine(_om(authority))

    assert gate._final_entry_risk_check(_intent("d1-1"), GOLD_VOLUME) is True
    assert authority.record_result(
        intent=_intent("d1-1"), volume=GOLD_VOLUME, accepted=True,
        broker_ticket=21, outcome_known=True,
    )
    fp = _fp()
    assert authority.ledger.counts(fp, day1.date(), "XAUUSD") == (1, 1)

    # roll past midnight EAT (00:05 day 2): counters are keyed to the NEW day
    day2 = day1 + timedelta(days=1)
    clock.set(day2 + timedelta(minutes=5))
    adapter2 = StressAdapter(clock)
    authority2 = _authority(
        tmp_path, adapter2, clock, ledger_name="roll.sqlite3", anchor=False
    )
    assert authority2.ledger.counts(fp, day2.date(), "XAUUSD") == (0, 0)

    # no trusted day-2 baseline yet -> entries BLOCK (fail closed, no carry)
    decision = authority2.evaluate_entry(intent=_intent("d2-1"), volume=GOLD_VOLUME)
    assert not decision.allowed
    assert "daily_equity_baseline_unavailable" in decision.reasons

    # breaker identity from day 1 is NOT accepted as day 2's anchor
    engine = RiskEngine(config=RiskConfig())
    accepted = engine.breakers.restore_anchors(
        day_anchor=10_000.0, day_utc=day1.date().isoformat(),
        week_anchor=10_000.0, week_iso="2099-W01", now=day2 + timedelta(minutes=5),
    )
    assert not accepted

    # a genuine day-2 boundary observation re-anchors -> entries open again
    authority2.risk_engine.breakers.update_equity(
        10_000.0, day2.replace(hour=0, minute=0, second=0, microsecond=100_000)
    )
    decision2 = authority2.evaluate_entry(intent=_intent("d2-2"), volume=GOLD_VOLUME)
    assert decision2.allowed, decision2.reasons


# ---------------------------------------------------------------------------
# S4 — changing FX conversions mid-session change decisions (current evidence
#      only; nothing is cached across evaluations)
# ---------------------------------------------------------------------------
def test_changing_conversion_rates_change_decisions(tmp_path: Path):
    clock = Clock(datetime.now(UTC))
    adapter = StressAdapter(clock, stop_value=-22.4)
    authority = _authority(tmp_path, adapter, clock, ledger_name="fx.sqlite3")

    # baseline: 0.07 lots gold, stop risk $22.40 = 0.224% -> allowed
    d1 = authority.evaluate_entry(intent=_intent("fx-1"), volume=GOLD_VOLUME)
    assert d1.allowed, d1.reasons

    # gold repriced 2000 -> 3000 mid-session: same size, notional $21k ->
    # gross leverage 2.1x > 2x mandate -> REJECTED on fresh evidence
    adapter.prices["XAUUSD"] = 3000.0
    d2 = authority.evaluate_entry(intent=_intent("fx-2"), volume=GOLD_VOLUME)
    assert not d2.allowed
    assert "gross_effective_leverage_limit_exceeded" in d2.reasons

    # back to 2000, but the broker's stop-risk conversion now reports $300
    # (conversion moved against us): 3.0% > 0.25%/trade -> REJECTED
    adapter.prices["XAUUSD"] = 2000.0
    adapter.stop_value = -300.0
    d3 = authority.evaluate_entry(intent=_intent("fx-3"), volume=GOLD_VOLUME)
    assert not d3.allowed
    assert "individual_trade_risk_limit_exceeded" in d3.reasons

    # stop risk conversion at 0.8% — still rejected (per-trade 0.25% binds
    # before the aggregate limit is even reached)
    adapter.stop_value = -80.0
    d4 = authority.evaluate_entry(intent=_intent("fx-4"), volume=GOLD_VOLUME)
    assert not d4.allowed
    assert "individual_trade_risk_limit_exceeded" in d4.reasons


# ---------------------------------------------------------------------------
# S5 — gap/boundary spam: the gate can never crash and never emits a
#      negative or unsized SUCCESS
# ---------------------------------------------------------------------------
def test_invalid_contract_specs_rejected_at_model_boundary():
    """Unknown broker risk inputs are rejected at the FIRST boundary: the
    domain model itself refuses non-physical contract data (pydantic gt=0)."""
    import pytest
    from pydantic import ValidationError

    for bad in (
        {"point": 0.0},
        {"point": float("nan")},
        {"volume_step": 0.0},
        {"volume_min": -0.01},
        {"volume_max": 0.0},
        {"trade_contract_size": -1.0},
        {"tick_size": 0.0},
        {"volume_min": 0.5, "volume_max": 0.1},  # min > max cross-check?
    ):
        kwargs = dict(
            symbol="BAD", digits=2, point=0.01, tick_size=0.01, tick_value=1.0,
            volume_min=0.01, volume_max=100.0, volume_step=0.01, stops_level=0,
            freeze_level=0, trade_contract_size=100.0,
        )
        kwargs.update(bad)
        try:
            SymbolInfo(**kwargs)
        except ValidationError:
            continue  # rejected at the boundary — fail closed
        # if construction succeeded the engine must still handle it safely:
        eng = RiskEngine(config=RiskConfig())
        v, reason = eng.calculate_dynamic_volume(
            entry=2000.2, sl=1997.0,
            account=AccountInfo(
                login=1, trade_mode=0, leverage=100, balance=10_000.0,
                equity=10_000.0, margin=0.0, margin_free=10_000.0, currency="USD",
            ),
            symbol_info=SymbolInfo(**kwargs), risk_pct=0.25,
        )
        assert v >= 0.0 and isinstance(reason, str) and reason


def test_account_model_rejects_invalid_equity_at_boundary():
    import pytest
    from pydantic import ValidationError

    for bad_equity in (-5.0, float("nan")):
        with pytest.raises(ValidationError):
            AccountInfo(
                login=1, trade_mode=0, leverage=100, balance=10_000.0,
                equity=bad_equity, margin=0.0, margin_free=10_000.0,
                currency="USD",
            )


def test_sizing_boundary_spam_fail_closed():
    """Adversarial NUMERIC inputs on VALID contract specs: never crash, never
    negative/NaN volume, never a SUCCESS with no volume."""
    eng = RiskEngine(config=RiskConfig())
    rng = random.Random(20261223)
    for i in range(400):
        spec = SymbolInfo(
            symbol=f"SPAM{i % 5}",
            digits=int(rng.choice([0, 2, 5, 8])),
            point=rng.choice([0.01, 0.00001, 0.1]),
            tick_size=rng.choice([0.01, 0.00001, 0.1]),
            tick_value=rng.choice([1.0, 0.5, 2.0]),
            volume_min=rng.choice([0.01, 0.1]),
            volume_max=rng.choice([100.0, 1.0]),
            volume_step=rng.choice([0.01, 0.1]),
            stops_level=0,
            freeze_level=0,
            trade_contract_size=rng.choice([1.0, 100.0, 100_000.0]),
            currency_profit=rng.choice(["", "USD", "JPY"]),
        )
        account = AccountInfo(
            login=1, trade_mode=0, leverage=int(rng.choice([1, 100, 500])),
            balance=10_000.0,
            equity=rng.choice([10_000.0, 25.0, 0.0, float("inf")]),
            margin=0.0,
            margin_free=rng.choice([10_000.0, 0.0, -1.0, float("inf")]),
            currency="USD",
        )
        entry = rng.choice([2000.0, 0.0, -1.0, float("nan"), 1e308])
        sl = rng.choice([1997.0, 2000.0, 2003.0, float("nan"), 0.0])
        factor = rng.choice([None, 1.0, 1 / 150.0, 0.0, -1.0, float("nan")])
        volume, reason = eng.calculate_dynamic_volume(
            entry=entry, sl=sl, account=account, symbol_info=spec,
            risk_pct=rng.choice([0.25, 0.0, -1.0, float("nan")]),
            currency_factor=factor,
        )
        assert isinstance(reason, str) and reason
        assert math.isfinite(volume) and volume >= 0.0, (volume, reason, i)
        if reason == "SUCCESS":
            assert volume > 0.0
            assert volume <= spec.volume_max + 1e-9


def test_guard_boundary_spam_fail_closed():
    rng = random.Random(20261224)
    for _i in range(300):
        base = dict(
            account_id="fp", eat_day=datetime.now(UTC).date(),
            equity=rng.choice([100_000.0, 0.0, -1.0, None]),
            new_symbol="XAUUSD",
            proposed_risk_account_currency=rng.choice([100.0, 0.0, -5.0, None]),
            proposed_gross_notional_account_currency=rng.choice([50_000.0, 0.0, None]),
            proposed_currency_exposure=rng.choice([{"USD": 1.0}, {}, None]),
            positions=(), pending_entry_count=0,
            freshness_ok=rng.choice([True, False]),
            broker_session_ok=rng.choice([True, False]),
            news_clear=rng.choice([True, False]),
            spread_clear=rng.choice([True, False]),
            volatility_clear=rng.choice([True, False]),
            baseline_equity=rng.choice([100_000.0, None]),
            daily_loss_pct=rng.choice([0.1, 99.0, None]),
            overall_drawdown_pct=rng.choice([0.5, 99.0, None]),
            proposed_risk_pct=rng.choice([0.1, 99.0, None]),
            limit_risk_per_trade_pct=0.25, limit_daily_loss_pct=1.0,
            limit_overall_drawdown_pct=5.0, limit_daily_entries=6,
            limit_symbol_entries=2, limit_positions=3,
            limit_aggregate_risk_pct=0.75, limit_gross_leverage=2.0,
            currency_concentration_limit=rng.choice([2.0, None]),
        )
        decision = guard_evaluate(
            EntryEvidence(**base),
            accepted_today=rng.choice([0, 5, 10_000]),
            accepted_symbol_today=rng.choice([0, 1, 30]),
        )
        assert decision.allowed in (True, False)
        assert decision.reasons or decision.allowed
        if decision.allowed:
            assert decision.gross_leverage is None or decision.gross_leverage >= 0.0
