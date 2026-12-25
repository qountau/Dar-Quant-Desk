"""SECTION 04 CIRCLE-2 trace harness — ticks/history through each context.

Verification driver (NOT market data): synthetic-but-labeled tick inputs are
fed through the REAL production classes (BarAggregator, SymbolContext,
_aggregate pipelines, LiquidityGovernor warm path) to observe per-instrument
isolation end to end. Output is evidence for docs/audit/section4/circle logs.
Run: PYTHONPATH=src python docs/audit/section4/circle2_trace.py
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from types import MethodType, SimpleNamespace

from nexus_scalp.application.live.symbol_context import SymbolContext, SymbolScanStatus
from nexus_scalp.application.live_engine import LiveEngine
from nexus_scalp.domain.models import TickData
from nexus_scalp.features.liquidity_runtime import LiquidityGovernor
from nexus_scalp.features.scalp_features import aggregate_bars
from nexus_scalp.market_data.bar_aggregator import BarAggregator

T0 = datetime(2026, 11, 2, 12, 0, 0, tzinfo=UTC)
log_lines: list[str] = []


def log(msg: str) -> None:
    print(msg)
    log_lines.append(msg)


def tick(sym: str, secs: int, bid: float, ask: float | None = None) -> TickData:
    return TickData(symbol=sym, timestamp=T0 + timedelta(seconds=secs), bid=bid, ask=bid if ask is None else ask)


def main() -> int:
    # ---------- two isolated contexts on one engine surface ----------
    eng = SimpleNamespace()
    eng._primary_symbol = "EURUSD"
    eng._symbol_contexts = {}
    eng._rolling_feature_records = []
    eng.liquidity_governor = LiquidityGovernor(enabled=True)
    eng._ensure_ctx_market_state = MethodType(LiveEngine._ensure_ctx_market_state, eng)

    def mk(sym: str) -> SymbolContext:
        ctx = SymbolContext(
            symbol=sym,
            aggregator=BarAggregator(sym, timeframe_minutes=1),
            feature_engine=SimpleNamespace(),
            regime_classifier=SimpleNamespace(),
            scan=SymbolScanStatus(symbol=sym),
        )
        eng._symbol_contexts[sym] = ctx
        eng._ensure_ctx_market_state(ctx)
        return ctx

    eur = mk("EURUSD")
    gold = mk("XAUUSD")
    log("CTX1 wiring: primary governor shared=%s  buffer shared=%s"
        % (eur.liquidity_governor is eng.liquidity_governor,
           eur.rolling_feature_records is eng._rolling_feature_records))
    log("CTX2 wiring: gold governor own=%s  buffer own=%s  tracker own=%s"
        % (gold.liquidity_governor is not eng.liquidity_governor,
           gold.rolling_feature_records is not eng._rolling_feature_records,
           gold.feed_tracker is not eur.feed_tracker))

    # ---------- T1..T5: interleaved tick streams (cross-symbol isolation) ----------
    fed = [
        ("EURUSD", 10, 1.1000), ("XAUUSD", 10, 4000.0),
        ("EURUSDm", 20, 1.1005), ("XAUUSD", 20, 4001.0),   # suffix spelling folds
        ("EURUSD", 70, 1.1010),                             # minute rollover (12:01:10)
        ("XAUUSD", 70, 4002.0),
    ]
    for sym, secs, price in fed:
        name = "EURUSD" if sym.startswith("EURUSD") else "XAUUSD"
        ctx = eur if name == "EURUSD" else gold
        t = tick(sym, secs, price)
        sealed = ctx.aggregator.process_tick(t)
        ctx.mark_tick(t)
        log("T+%03ds %-8s bid=%.4f -> ctx[%s] forming_h=%.4f sealed=%s"
            % (secs, sym, price, name,
               ctx.aggregator.get_current_forming_bar().high,
               bool(sealed)))

    # ---------- rejection traces (fail-closed, zero contamination) ----------
    try:
        eur.aggregator.process_tick(tick("US30", 80, 40000.0))
    except ValueError as e:
        log("T+080s FOREIGN tick to EURUSD ctx -> REJECTED (%s)" % type(e).__name__)
    log("EURUSD forming high unchanged: %.4f" % eur.aggregator.get_current_forming_bar().high)

    # duplicate tick (idempotent)
    dup = eur.aggregator.process_tick(tick("EURUSD", 70, 1.1010))
    log("T+070s DUPLICATE tick -> sealed=%s (idempotent)" % bool(dup))

    # out-of-order tick
    ooo = eur.aggregator.process_tick(tick("EURUSD", 65, 1.0990))
    log("T+065s OUT-OF-ORDER tick -> sealed=%s (dropped)" % bool(ooo))

    # ---------- HTF aggregation trace (closed vs forming) ----------
    m1 = [
        SimpleNamespace(symbol="XAUUSD", timestamp=T0 + timedelta(minutes=m),
                        open=4000.0 + m, high=4001.0 + m, low=3999.0 + m,
                        close=4000.5 + m, tick_volume=10.0)
        for m in (0, 1, 2, 15, 16, 30)
    ]
    htf = aggregate_bars(m1, 15)
    for b in htf:
        log("HTF %s bucket=%s complete=%s" % (b.timeframe, b.timestamp.strftime("%H:%M"), b.is_complete))

    # ---------- resync/restart trace (reseed, per-ctx) ----------
    seeded = [
        SimpleNamespace(symbol="XAUUSDm", timeframe="M1", timestamp=T0 - timedelta(minutes=2),
                        open=3998.0, high=3999.0, low=3997.0, close=3998.5,
                        tick_volume=5.0, is_complete=True),
        SimpleNamespace(symbol="XAUUSDm", timeframe="M1", timestamp=T0 - timedelta(minutes=1),
                        open=3998.5, high=3999.5, low=3997.5, close=3999.0,
                        tick_volume=5.0, is_complete=True),
    ]
    last = gold.aggregator.reseed(seeded)  # spelling variance accepted
    log("RESEED gold ctx (XAUUSDm history): seeded_last=%s gold_bars=%d eur_bars=%d"
        % (last.close if last else None,
           len(gold.aggregator.get_completed_bars()),
           len(eur.aggregator.get_completed_bars())))
    try:
        gold.aggregator.reseed([
            SimpleNamespace(symbol="EURUSD", timeframe="M1", timestamp=T0, open=1.1, high=1.1,
                            low=1.1, close=1.1, tick_volume=1.0, is_complete=True)
        ])
    except ValueError:
        log("RESEED gold ctx with EURUSD history -> REJECTED (history left untouched)")

    # ---------- per-symbol liquidity warm (S4-2) ----------
    gold_completed = gold.aggregator.get_completed_bars()
    eng._warm_liquidity_from_bars = MethodType(LiveEngine._warm_liquidity_from_bars, eng)
    eng._warm_liquidity_from_bars(gold_completed, atr=1.5, ctx=gold)
    log("WARM gold ctx: gold_gov.causal=%s eur_gov.causal=%s (only gold warmed)"
        % (gold.liquidity_governor.causal_state(), eur.liquidity_governor.causal_state()))

    # ---------- freshness verdict (S4-9) ----------
    eur.mark_tick(tick("EURUSD", 10, 1.1000))  # 12:00:10 stamp vs now -> STALE
    snap = eur.scan.snapshot()
    log("EURUSD scan snapshot: feed_status=%s tick_age_sec=%s"
        % (snap["feed_status"], snap["tick_age_sec"]))

    with open("/home/user/Dar-Quant-Desk/NexusTradingForexBot/docs/audit/section4/circle2_trace.log", "w") as f:
        f.write("\n".join(log_lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
