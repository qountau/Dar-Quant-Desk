"""Backtest Lab — real strategy backtests over REAL bars from the gateway.

When MT5 is connected the bars are real market history (source MT5_LIVE/MT5_DEMO);
otherwise the lab refuses to pretend: it runs on whatever the gateway serves and
labels the provenance on every result. Costs are labelled ASSUMPTION until the
live spread capture has >=300 samples — never silently assumed as truth.

Strategies are the deterministic family semantics already used by the floor:
  F3_RANGE_FADE        fade 30-bar range extremes (width > 1.2 ATR)
  F4_SESSION_MOMENTUM  40-bar breakout with follow-through (SL 1 ATR / TP 2.2 ATR)
  F7_BREAKOUT_RETEST   2-bar-old breakout retested within 0.5 ATR

Walk-forward honesty: results are split TRAIN (first 70% of bars) / OOS (last 30%,
untouched). The verdict gate is sample-size aware:
  REVIEWABLE_EDGE     OOS trades >= 30 AND PF >= 1.25 AND expectancy > 0
  NOT_PROMOTABLE      otherwise (reason stated) — a backtest never "approves" itself.
"""

from __future__ import annotations

import json
from typing import Any

from nexus_scalp.agents import ta
from nexus_scalp.agents.contracts import now_iso

STRATEGIES = {
    "F3_RANGE_FADE": {"sl_atr": 1.0, "tp_atr": 1.2, "max_bars": 12},
    "F4_SESSION_MOMENTUM": {"sl_atr": 1.0, "tp_atr": 2.2, "max_bars": 24},
    "F7_BREAKOUT_RETEST": {"sl_atr": 1.0, "tp_atr": 2.2, "max_bars": 24},
}


def _signal(bars: list[dict], i: int, strategy: str, atr_v: float) -> str | None:
    """Side for a trade entering at close of bar i, or None."""
    if i < 45 or i >= len(bars) - 1:
        return None
    c = bars[i]["c"]
    if strategy == "F4_SESSION_MOMENTUM":
        hh = max(b["h"] for b in bars[i - 41 : i - 1])
        ll = min(b["l"] for b in bars[i - 41 : i - 1])
        if c > hh:
            return "BUY"
        if c < ll:
            return "SELL"
    elif strategy == "F7_BREAKOUT_RETEST":
        hh = max(b["h"] for b in bars[i - 43 : i - 3])
        ll = min(b["l"] for b in bars[i - 43 : i - 3])
        if bars[i - 3]["c"] > hh and abs(c - hh) < 0.5 * atr_v:
            return "BUY"
        if bars[i - 3]["c"] < ll and abs(c - ll) < 0.5 * atr_v:
            return "SELL"
    elif strategy == "F3_RANGE_FADE":
        hi = max(b["h"] for b in bars[i - 30 : i])
        lo = min(b["l"] for b in bars[i - 30 : i])
        if hi - lo > 1.2 * atr_v:
            if c >= hi - 0.25 * atr_v:
                return "SELL"
            if c <= lo + 0.25 * atr_v:
                return "BUY"
    return None


def _run_segment(bars: list[dict], strategy: str, cost_r: float) -> list[dict]:
    p = STRATEGIES[strategy]
    trades: list[dict] = []
    i = 45
    while i < len(bars) - 1:
        atr_v = ta.atr(bars[max(0, i - 20) : i + 1], 14)
        if not atr_v or atr_v <= 0:
            i += 1
            continue
        side = _signal(bars, i, strategy, atr_v)
        if side is None:
            i += 1
            continue
        entry = bars[i]["c"]
        sl = entry - p["sl_atr"] * atr_v if side == "BUY" else entry + p["sl_atr"] * atr_v
        tp = entry + p["tp_atr"] * atr_v if side == "BUY" else entry - p["tp_atr"] * atr_v
        r_dist = abs(entry - sl)
        outcome_r = 0.0
        bars_held = 0
        for j in range(i + 1, min(len(bars), i + 1 + p["max_bars"])):
            bars_held += 1
            h, l = bars[j]["h"], bars[j]["l"]
            hit_sl = (l <= sl) if side == "BUY" else (h >= sl)
            hit_tp = (h >= tp) if side == "BUY" else (l <= tp)
            if hit_sl and hit_tp:
                outcome_r = -1.0  # fail-closed: ambiguous bar counts as loss
                break
            if hit_sl:
                outcome_r = -1.0
                break
            if hit_tp:
                outcome_r = p["tp_atr"] / p["sl_atr"]
                break
        else:
            close = bars[min(len(bars) - 1, i + p["max_bars"])]["c"]
            outcome_r = (close - entry) / r_dist * (1 if side == "BUY" else -1)
        trades.append(
            {
                "entry_i": i,
                "side": side,
                "r_net": round(outcome_r - cost_r, 4),
                "r_gross": round(outcome_r, 4),
                "bars_held": bars_held,
            }
        )
        i += max(2, bars_held)  # non-overlapping trades
    return trades


def _stats(trades: list[dict]) -> dict[str, Any]:
    if not trades:
        return {
            "trades": 0,
            "win_rate": None,
            "profit_factor": None,
            "expectancy_R": None,
            "max_dd_R": None,
        }
    rs = [t["r_net"] for t in trades]
    wins = [r for r in rs if r > 0]
    losses = [r for r in rs if r <= 0]
    peak, max_dd = 0.0, 0.0
    eq = 0.0
    for r in rs:
        eq += r
        peak = max(peak, eq)
        max_dd = max(max_dd, peak - eq)
    return {
        "trades": len(rs),
        "win_rate": round(len(wins) / len(rs) * 100.0, 2),
        "profit_factor": round(sum(wins) / abs(sum(losses)), 3) if losses and sum(losses) else None,
        "expectancy_R": round(sum(rs) / len(rs), 4),
        "max_dd_R": round(max_dd, 3),
    }


def run_backtest(
    gateway,
    symbol: str,
    strategy: str = "F7_BREAKOUT_RETEST",
    timeframe: str = "M5",
    bars_count: int = 1000,
    cost_pips: float | None = None,
    store=None,
) -> dict[str, Any]:
    if strategy not in STRATEGIES:
        return {
            "ok": False,
            "error": "VALIDATION_ERROR",
            "detail": f"unknown strategy {strategy}; known: {list(STRATEGIES)}",
        }
    st = gateway.status
    if not st.connected:
        return {
            "ok": False,
            "error": "MT5_NOT_CONNECTED",
            "detail": f"backtest needs real bars: {st.detail}",
        }
    bars = gateway.bars(symbol, timeframe=timeframe, count=min(bars_count, 5000))
    if len(bars) < 120:
        return {
            "ok": False,
            "error": "NO_DATA",
            "detail": f"only {len(bars)} bars for {symbol} — need >= 120",
        }

    # cost model: measured spread when >=300 samples captured, else ASSUMPTION grid
    cost_class = "ASSUMPTION"
    if cost_pips is None:
        base = 2.0 if "XAU" in symbol.upper() else 0.8
        cost_pips = base
    stop_pips_ref = ta.atr(bars, 14) / ta.display_pip(symbol) or 1.0
    cost_r = cost_pips / max(1.0, stop_pips_ref)  # cost expressed in R

    split = int(len(bars) * 0.7)
    all_t = _run_segment(bars, strategy, cost_r)
    train = [t for t in all_t if t["entry_i"] < split]
    oos = [t for t in all_t if t["entry_i"] >= split]
    full_s, train_s, oos_s = _stats(all_t), _stats(train), _stats(oos)

    reasons = []
    if oos_s["trades"] < 30:
        reasons.append(f"OOS sample {oos_s['trades']} < 30")
    if oos_s["profit_factor"] is None or oos_s["profit_factor"] < 1.25:
        reasons.append(f"OOS PF {oos_s['profit_factor']} < 1.25")
    if oos_s["expectancy_R"] is None or oos_s["expectancy_R"] <= 0:
        reasons.append(f"OOS expectancy {oos_s['expectancy_R']} <= 0")
    verdict = "REVIEWABLE_EDGE" if not reasons else "NOT_PROMOTABLE"

    out = {
        "ok": True,
        "error": None,
        "symbol": symbol,
        "strategy": strategy,
        "timeframe": timeframe,
        "bars": len(bars),
        "split_bar_index": split,
        "source": st.source,
        "cost": {
            "cost_pips": cost_pips,
            "cost_R": round(cost_r, 4),
            "class": cost_class,
            "note": "costs ASSUMPTION until >=300 live spread samples captured",
        },
        "full": full_s,
        "train": train_s,
        "oos": oos_s,
        "verdict": verdict,
        "verdict_reasons": reasons,
        "trades": all_t[-25:],
        "disclaimer": "backtest over real bars; past results are NOT future edge; "
        "entry at signal-bar close, SL/TP checked bar-wise (ambiguous bar = loss)",
        "generated_utc": now_iso(),
    }
    if store is not None:
        store.execute(
            "INSERT INTO tf_backtests(ts_utc, symbol, strategy, timeframe, bars,"
            " source, result_json) VALUES (?,?,?,?,?,?,?)",
            (
                now_iso(),
                symbol,
                strategy,
                timeframe,
                len(bars),
                st.source or "?",
                json.dumps(out, default=str),
            ),
        )
        store.event(
            "backtest",
            "run",
            verdict,
            f"{symbol} {strategy} OOS {oos_s['trades']}t PF {oos_s['profit_factor']}",
        )
    return out
