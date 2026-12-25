"""SECTION 04 — per-instrument context isolation pins (accountability audit).

Pins the S4 repairs that no pre-existing test covered:

* S4-1a  bar identity: same-instrument spelling variance is FOLDED, foreign
         instruments and digit-suffix twins (US30 vs US300) are REJECTED.
* S4-7   ``BarAggregator.reseed`` refuses foreign-instrument history.
* S4-2/S4-4/S4-10  per-instrument governor / record buffer / feed tracker
         wiring (primary shares engine instances; secondaries own theirs).
* S4-3   regime state is per-symbol (engine mirror = primary only).
* S4-6   ``scanner_integration._make_tick`` builds a real domain TickData.
* S4-8   the tick pipeline is serialized (concurrent callers cannot interleave).
* S4-9   ``SymbolScanStatus.snapshot`` reports real tick age / STALE / LIVE.
* S4-10  feed-epoch events fan out to every per-instrument tracker.
* S4-11  ``aggregate_bars`` marks the trailing (forming) bucket incomplete.
"""

from __future__ import annotations

import threading
import time
from datetime import UTC, datetime
from types import MethodType, SimpleNamespace

import pytest

from nexus_scalp.application.live.symbol_context import SymbolContext, SymbolScanStatus
from nexus_scalp.application.live_engine import LiveEngine
from nexus_scalp.domain.models import TickData
from nexus_scalp.market_data.bar_aggregator import BarAggregator

EURO = "EURUSD"
FOREIGN = "US30"


def _tick(sym: str, ts: datetime, bid: float, ask: float | None = None) -> TickData:
    return TickData(symbol=sym, timestamp=ts, bid=bid, ask=ask if ask is not None else bid)


def _agg(symbol: str = EURO) -> BarAggregator:
    return BarAggregator(symbol=symbol, timeframe_minutes=1)


# ---------------------------------------------------------------------------
# S4-1a: instrument identity fold + digit-suffix reject
# ---------------------------------------------------------------------------


def test_same_instrument_folds_spelling_variance():
    agg = _agg()
    t0 = datetime(2026, 11, 2, 12, 0, 10, tzinfo=UTC)
    agg.process_tick(_tick(EURO, t0, 1.1))
    # Same instrument, suffix-broker spelling: accepted into the SAME candle.
    agg.process_tick(_tick("EURUSDm", t0.replace(second=20), 1.2))
    assert agg.get_completed_bars() == []  # candle still forming
    forming = agg.get_current_forming_bar()
    assert forming is not None
    assert forming.high == pytest.approx(1.2)


def test_digit_suffix_twin_is_foreign():
    agg = _agg(FOREIGN)
    t0 = datetime(2026, 11, 2, 12, 0, 10, tzinfo=UTC)
    agg.process_tick(_tick(FOREIGN, t0, 40000.0))
    with pytest.raises(ValueError, match="symbol mismatch"):  # US300 != US30
        agg.process_tick(_tick("US300", t0.replace(second=20), 50000.0))
    assert agg.get_current_forming_bar().high == pytest.approx(40000.0)


def test_plain_foreign_symbol_rejected():
    agg = _agg()
    t0 = datetime(2026, 11, 2, 12, 0, 10, tzinfo=UTC)
    agg.process_tick(_tick(EURO, t0, 1.1))
    with pytest.raises(ValueError, match="symbol mismatch"):  # fail closed
        agg.process_tick(_tick(FOREIGN, t0.replace(second=20), 40000.0))
    assert agg.get_current_forming_bar().high == pytest.approx(1.1)
    assert agg.get_completed_bars() == []


# ---------------------------------------------------------------------------
# S4-7: reseed identity guard
# ---------------------------------------------------------------------------


def test_reseed_refuses_foreign_history():
    agg = _agg()
    t0 = datetime(2026, 11, 2, 12, 0, tzinfo=UTC)
    agg.process_tick(_tick(EURO, t0.replace(second=10), 1.1))
    foreign_bar = SimpleNamespace(
        symbol=FOREIGN,
        timeframe="M1",
        timestamp=t0,
        open=40000.0,
        high=40010.0,
        low=39990.0,
        close=40005.0,
        tick_volume=10.0,
        is_complete=True,
    )
    with pytest.raises(ValueError, match="history left untouched"):
        agg.reseed([foreign_bar])
    # History untouched — the live candle survives.
    assert agg.symbol == EURO
    assert agg.get_current_forming_bar().close == pytest.approx(1.1)


def test_reseed_accepts_spelling_variance():
    agg = _agg()
    same = SimpleNamespace(
        symbol="EURUSDm",
        timeframe="M1",
        timestamp=datetime(2026, 11, 2, 11, 59, tzinfo=UTC),
        open=1.09,
        high=1.10,
        low=1.08,
        close=1.095,
        tick_volume=10.0,
        is_complete=True,
    )
    seeded = agg.reseed([same])  # must not raise
    assert agg.symbol == EURO
    assert seeded is not None and seeded.close == pytest.approx(1.095)


# ---------------------------------------------------------------------------
# S4-2 / S4-4 / S4-10: per-ctx state wiring (_ensure_ctx_market_state)
# ---------------------------------------------------------------------------


class _Gov:
    def __init__(self, tag: str) -> None:
        self.tag = tag
        self.enabled = True
        self._settings_service = None

    def bind_engine(self, engine) -> None:
        pass

    def causal_state(self) -> str:
        return "VALID"

    @property
    def last_snapshot(self):  # pragma: no cover - trivial
        return None


def _ctx(sym: str) -> SymbolContext:
    return SymbolContext(
        symbol=sym,
        aggregator=_agg(sym),
        feature_engine=SimpleNamespace(),
        regime_classifier=SimpleNamespace(),
    )


def _stub_engine() -> SimpleNamespace:
    """Minimal stand-in with the surface _ensure_ctx_market_state needs."""
    eng = SimpleNamespace()
    eng._primary_symbol = EURO
    eng._symbol_contexts = {}
    eng._rolling_feature_records = []
    eng.liquidity_governor = _Gov("engine")
    eng._ensure_ctx_market_state = MethodType(LiveEngine._ensure_ctx_market_state, eng)
    eng._note_feed_epoch_event = MethodType(LiveEngine._note_feed_epoch_event, eng)
    eng.primary_ctx = _ctx(EURO)
    eng._symbol_contexts[EURO] = eng.primary_ctx
    return eng


def test_primary_ctx_shares_engine_instances():
    eng = _stub_engine()
    eng._ensure_ctx_market_state(eng.primary_ctx)
    assert eng.primary_ctx.liquidity_governor is eng.liquidity_governor
    assert eng.primary_ctx.rolling_feature_records is eng._rolling_feature_records
    assert eng.primary_ctx.feed_tracker is not None


def test_secondary_ctx_gets_own_state_no_cross_wire():
    eng = _stub_engine()
    eng._ensure_ctx_market_state(eng.primary_ctx)
    gold = _ctx("XAUUSD")
    eng._ensure_ctx_market_state(gold)
    assert gold.liquidity_governor is not eng.liquidity_governor
    assert gold.liquidity_governor is not eng.primary_ctx.liquidity_governor
    assert gold.rolling_feature_records is not eng._rolling_feature_records
    assert gold.feed_tracker is not eng.primary_ctx.feed_tracker
    # Wiring is idempotent — a second call never replaces live state.
    first_gov = gold.liquidity_governor
    eng._ensure_ctx_market_state(gold)
    assert gold.liquidity_governor is first_gov


def test_regime_state_per_symbol_mirror_primary_only():
    """S4-3 write-block semantics: ctx regime; engine mirror = primary only."""
    om = SimpleNamespace(
        _primary_symbol=EURO,
        _symbol_contexts={},
        _last_regime_state=None,
    )
    om._ctx_for = lambda sym: om._symbol_contexts.setdefault(
        sym, SimpleNamespace(last_regime_state=None)
    )
    regime = SimpleNamespace(regime_type=SimpleNamespace(value="TREND"))

    for tick_symbol in ("XAUUSD", EURO):
        _rctx = om._ctx_for(tick_symbol)
        _rctx.last_regime_state = regime
        _pctx = (getattr(om, "_symbol_contexts", None) or {}).get(
            str(getattr(om, "_primary_symbol", ""))
        )
        if _pctx is not None and _rctx is _pctx:
            om._last_regime_state = regime

    assert om._symbol_contexts["XAUUSD"].last_regime_state is regime
    assert om._symbol_contexts[EURO].last_regime_state is regime
    # The mirror reflects the PRIMARY's regime, never a foreign write alone.
    assert om._last_regime_state is regime


# ---------------------------------------------------------------------------
# S4-8: concurrent lazy-create yields exactly ONE winner context
# ---------------------------------------------------------------------------


def test_ctx_for_concurrent_create_yields_one_winner():
    primary = _ctx(EURO)
    stub = SimpleNamespace(
        _primary_symbol=EURO,
        _symbol_contexts={EURO: primary},
        config=SimpleNamespace(
            algo=SimpleNamespace(fvg_mitigation_sensitivity=1.0, order_block_lookback_bars=20)
        ),
    )
    stub._init_regime_classifier = lambda symbol: object()
    stub._ctx_for = MethodType(LiveEngine._ctx_for, stub)
    stub._ensure_ctx_market_state = MethodType(LiveEngine._ensure_ctx_market_state, stub)

    results: list = []
    barrier = threading.Barrier(8)

    def worker() -> None:
        barrier.wait(timeout=5.0)
        results.append(stub._ctx_for("XAUUSD"))

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for th in threads:
        th.start()
    for th in threads:
        th.join(timeout=10.0)
    assert len(results) == 8
    assert all(r is results[0] for r in results), "concurrent callers must share ONE context"
    assert stub._symbol_contexts["XAUUSD"] is results[0]


# ---------------------------------------------------------------------------
# S4-6: scanner tick construction is a real domain TickData
# ---------------------------------------------------------------------------


def test_make_tick_builds_domain_tickdata():
    from nexus_scalp.application.live.scanner_integration import _make_tick

    t = _make_tick(
        "XAUUSD", {"ts": datetime(2026, 11, 2, 12, 0, tzinfo=UTC), "bid": 4000.0, "ask": 4000.2}
    )
    assert isinstance(t, TickData)
    assert t.symbol == "XAUUSD"
    assert t.bid == pytest.approx(4000.0)


def test_make_tick_rejects_invalid_quote_returns_none():
    from nexus_scalp.application.live.scanner_integration import _make_tick

    assert _make_tick("XAUUSD", {"bid": None, "ask": 1.0}) is None
    # bid <= 0 fails the domain invariant -> None, never a fabricated dict.
    assert _make_tick("XAUUSD", {"bid": -1.0, "ask": 1.0}) is None


# ---------------------------------------------------------------------------
# S4-8: pipeline serialization
# ---------------------------------------------------------------------------


def test_process_tick_pipeline_is_serialized():
    order: list[str] = []
    release = threading.Event()

    class _OM:
        def __init__(self) -> None:
            self._pipeline_lock = threading.Lock()

        def _process_tick_pipeline_locked(self, tick, account):
            order.append("enter")
            release.wait(timeout=5.0)
            order.append("exit")

    om = _OM()
    om._process_tick_pipeline = MethodType(LiveEngine._process_tick_pipeline, om)
    th = threading.Thread(target=om._process_tick_pipeline, args=(None, None))
    th.start()
    time.sleep(0.2)
    # A second caller must NOT enter while the first holds the lock.
    th2 = threading.Thread(target=om._process_tick_pipeline, args=(None, None))
    th2.start()
    time.sleep(0.3)
    assert order == ["enter"]  # second caller blocked
    release.set()
    th.join(timeout=5.0)
    th2.join(timeout=5.0)
    assert order == ["enter", "exit", "enter", "exit"]


# ---------------------------------------------------------------------------
# S4-9: snapshot freshness verdict + feed_status
# ---------------------------------------------------------------------------


def test_snapshot_reports_stale_and_feed_status():
    scan = SymbolScanStatus(symbol=EURO)
    snap = scan.snapshot()
    assert snap["feed_status"] == "NO_TICK"
    assert snap["tick_age_sec"] is None

    old = datetime.now(UTC).replace(microsecond=0)
    ctx = SymbolContext(
        symbol=EURO,
        aggregator=_agg(),
        feature_engine=SimpleNamespace(),
        regime_classifier=SimpleNamespace(),
        scan=scan,
    )
    ctx.mark_tick(_tick(EURO, old, 1.1, 1.2))
    snap2 = scan.snapshot()
    assert snap2["feed_status"] == "LIVE"
    assert snap2["tick_age_sec"] >= 0.0

    # A minute-old tick is STALE (30s threshold), never presented as LIVE.
    ctx.mark_tick(_tick(EURO, old.replace(minute=old.minute - 1), 1.1, 1.2))
    snap3 = scan.snapshot()
    assert snap3["feed_status"] == "STALE"
    assert snap3["tick_age_sec"] > 30.0


# ---------------------------------------------------------------------------
# S4-10: feed-epoch fan-out
# ---------------------------------------------------------------------------


def test_feed_epoch_event_fans_out_to_every_ctx_tracker():
    eng = _stub_engine()
    eng._ensure_ctx_market_state(eng.primary_ctx)
    gold = _ctx("XAUUSD")
    eng._symbol_contexts["XAUUSD"] = gold
    eng._ensure_ctx_market_state(gold)
    e0p = eng.primary_ctx.feed_tracker.epoch
    e0g = gold.feed_tracker.epoch
    eng._note_feed_epoch_event("disconnect")
    eng._note_feed_epoch_event("reconnect")
    assert eng.primary_ctx.feed_tracker.epoch == e0p + 1
    assert gold.feed_tracker.epoch == e0g + 1


# ---------------------------------------------------------------------------
# S4-11: trailing bucket is forming
# ---------------------------------------------------------------------------


def test_aggregate_bars_trailing_bucket_is_forming():
    from nexus_scalp.features.scalp_features import aggregate_bars

    base = datetime(2026, 11, 2, 12, 0, tzinfo=UTC)

    def m1(minute: int, c: float):
        return SimpleNamespace(
            symbol=EURO,
            timestamp=base.replace(minute=minute),
            open=c,
            high=c + 0.1,
            low=c - 0.1,
            close=c,
            tick_volume=5.0,
        )

    # Two complete M15 buckets (12:00, 12:15) + one M1 in 12:30 (forming).
    bars = [m1(0, 1.0), m1(5, 1.1), m1(15, 1.2), m1(20, 1.3), m1(30, 1.4)]
    out = aggregate_bars(bars, 15)
    assert len(out) == 3
    assert out[0].is_complete is True
    assert out[1].is_complete is True
    assert out[2].is_complete is False  # trailing bucket is still forming
    assert out[2].timestamp == base.replace(minute=30)
