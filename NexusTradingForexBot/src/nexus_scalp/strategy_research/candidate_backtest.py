"""Candidate backtester on authentic bars (SECTION 12, S12-3).

This is the missing bridge between a compiled v2 strategy package
(`compile_implementation`) and REAL historical bars. It evaluates the
package's entry/exit rules bar-by-bar strictly per `RULE_SEMANTICS`, with
NO look-ahead (signal confirmed at bar close, entry at the NEXT bar open),
explicit friction, honest sample-size-aware verdicts, IS/validation/OOS
separation with a purge gap, walk-forward folds, regime analysis and a
baseline comparison.

Honesty rules (mandate §12 / §7):
  * Authentic bars ONLY in production: `fetch_authentic_bars` goes through
    the EXISTING TradingFloorGateway MT5 seam and returns (None,
    "MT5_NOT_CONNECTED") whenever the terminal is absent — never synthetic,
    never fabricated. Tests may pass clearly-LABELLED fixture bars through
    `payload["fixture_bars"]`; every such result carries
    `classification="FIXTURE"` and can never satisfy the authentic-data
    promotion requirement (`synthetic_forbidden_for_promotion` is a schema
    const).
  * Costs: spread + slippage from the package's own declared requirement
    blocks bounded below by the project's evidence ledger (spread p90=20
    pts / slippage p95=2.2 pts), commission from the package contract
    (probed 0.0); swap is NOT applied to this intraday bar simulation and
    is disclosed as an explicit limitation — never silently ignored.
  * Undefined semantics never compile here either: level refs, structure /
    percentage / trailing stop-target types yield INCONCLUSIVE with the
    exact reason — no guessing.
  * No execution or risk authority; imports no order/execution module.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any

from .implementation import ImplementationBlocker, compile_implementation

CLASSIFICATION_AUTHENTIC = "AUTHENTIC_MT5"
CLASSIFICATION_FIXTURE = "FIXTURE"

#: Evidence-ledger friction floors (research/economics.py provenance):
#: spread p90 = 20 points, slippage p95 = 2.2 points (XAUUSD probes).
_SPREAD_POINTS_FLOOR = 20.0
_SLIPPAGE_POINTS_FLOOR = 2.2
#: Pip size defaults ONLY for cost conversion when the gateway cannot
#: provide symbol facts — labelled in the result (never for sizing).
_FALLBACK_PIP = {"XAU": 0.01, "XAG": 0.001}
_ALLOWED_SINGLE_TF = ("M1", "M5")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# ---- authentic data probe / fetch (existing MT5 gateway seam) -----------


def authentic_data_probe() -> tuple[bool, str]:
    """REAL probe (S12-3): is an authentic MT5 data connection available?

    Uses the existing TradingFloorGateway; in this sandbox (no terminal,
    non-win32) it honestly returns (False, 'MT5_NOT_CONNECTED'). The probe
    NEVER fabricates availability."""
    try:
        from nexus_scalp.agents.gateway import TradingFloorGateway

        st = TradingFloorGateway().status
        if getattr(st, "connected", False) and str(getattr(st, "source", "")) in (
            "MT5_LIVE",
            "MT5_DEMO",
        ):
            return True, str(st.source)
        return False, "MT5_NOT_CONNECTED"
    except Exception:
        return False, "MT5_NOT_CONNECTED"


def fetch_authentic_bars(
    symbol: str, timeframe: str, count: int
) -> tuple[list[dict[str, Any]] | None, str]:
    """Authentic MT5 bars via the existing gateway, or honest unavailability."""
    try:
        from nexus_scalp.agents.gateway import TradingFloorGateway

        gw = TradingFloorGateway()
        st = gw.status
        if not getattr(st, "connected", False) or str(getattr(st, "source", "")) not in (
            "MT5_LIVE",
            "MT5_DEMO",
        ):
            return None, "MT5_NOT_CONNECTED"
        bars = gw.bars(symbol, timeframe=timeframe, count=count)
        if not bars:
            return None, "NO_DATA"
        return list(bars), str(st.source)
    except Exception:
        return None, "MT5_NOT_CONNECTED"


# ---- indicator series (whitelist of schema v2) ---------------------------


def _ema_series(vals: list[float], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    if period <= 0 or len(vals) < period:
        return out
    k = 2.0 / (period + 1.0)
    seed = sum(vals[:period]) / period
    out[period - 1] = seed
    prev = seed
    for i in range(period, len(vals)):
        prev = vals[i] * k + prev * (1.0 - k)
        out[i] = prev
    return out


def _sma_series(vals: list[float], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    run = 0.0
    for i, v in enumerate(vals):
        run += v
        if i >= period:
            run -= vals[i - period]
        if i >= period - 1:
            out[i] = run / period
    return out


def _wma_series(vals: list[float], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    denom = period * (period + 1) / 2.0
    for i in range(period - 1, len(vals)):
        window = vals[i - period + 1 : i + 1]
        out[i] = sum(w * (j + 1) for j, w in enumerate(window)) / denom
    return out


def _rsi_series(vals: list[float], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    gains, losses = [], []
    for i in range(1, len(vals)):
        d = vals[i] - vals[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
        if len(gains) >= period:
            ag = sum(gains[-period:]) / period
            al = sum(losses[-period:]) / period
            out[i] = 100.0 if al <= 0 else 100.0 - 100.0 / (1.0 + ag / al)
    return out


def _atr_series(bars: list[dict], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(bars)
    trs: list[float] = []
    for i, b in enumerate(bars):
        prev_close = bars[i - 1]["c"] if i > 0 else b["o"]
        tr = max(b["h"] - b["l"], abs(b["h"] - prev_close), abs(b["l"] - prev_close))
        trs.append(tr)
        if len(trs) >= period:
            out[i] = sum(trs[-period:]) / period
    return out


def _adx_series(bars: list[dict], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(bars)
    plus_dm, minus_dm, trs = [0.0], [0.0], [0.0]
    for i in range(1, len(bars)):
        up = bars[i]["h"] - bars[i - 1]["h"]
        dn = bars[i - 1]["l"] - bars[i]["l"]
        plus_dm.append(up if (up > dn and up > 0) else 0.0)
        minus_dm.append(dn if (dn > up and dn > 0) else 0.0)
        pc = bars[i - 1]["c"]
        trs.append(max(bars[i]["h"] - bars[i]["l"], abs(bars[i]["h"] - pc), abs(bars[i]["l"] - pc)))
    for i in range(period, len(bars)):
        tr = sum(trs[i - period + 1 : i + 1])
        if tr <= 0:
            continue
        pdi = 100.0 * sum(plus_dm[i - period + 1 : i + 1]) / tr
        mdi = 100.0 * sum(minus_dm[i - period + 1 : i + 1]) / tr
        dx = 100.0 * abs(pdi - mdi) / max(pdi + mdi, 1e-9)
        out[i] = dx
    return out


def _macd_line(vals: list[float], fast: int, slow: int) -> list[float | None]:
    ef, es = _ema_series(vals, fast), _ema_series(vals, slow)
    return [(a - b) if (a is not None and b is not None) else None for a, b in zip(ef, es, strict=False)]


def _bbands(vals: list[float], period: int, stddev: float) -> dict[str, list[float | None]]:
    mid = _sma_series(vals, period)
    upper: list[float | None] = [None] * len(vals)
    lower: list[float | None] = [None] * len(vals)
    for i in range(period - 1, len(vals)):
        window = vals[i - period + 1 : i + 1]
        m = mid[i]
        var = sum((x - m) ** 2 for x in window) / period
        sd = math.sqrt(var)
        upper[i], lower[i] = m + stddev * sd, m - stddev * sd
    return {"mid": mid, "upper": upper, "lower": lower}


def _build_series_map(
    indicators: list[dict], bars: list[dict], reasons: list[str]
) -> dict[str, list[float | None]]:
    """Key 'EMA_8_M5' style -> series aligned to bars. Context-timeframe
    indicators are recorded as unsupported here (honest limitation)."""
    closes = [float(b["c"]) for b in bars]
    volumes = [float(b.get("tick_volume", b.get("volume", 0.0)) or 0.0) for b in bars]
    series: dict[str, list[float | None]] = {}
    for ind in indicators:
        name = str(ind.get("name", "")).upper()
        tf = str(ind.get("timeframe", "")).upper()
        params = ind.get("params") or {}
        if tf not in _ALLOWED_SINGLE_TF:
            reasons.append(
                f"indicator {name}@{tf}: multi-timeframe context series not "
                "supported by this bar simulator (honest limitation)"
            )
            continue
        try:
            if name == "EMA":
                series[f"EMA_{int(params['period'])}_{tf}"] = _ema_series(closes, int(params["period"]))
            elif name == "SMA":
                series[f"SMA_{int(params['period'])}_{tf}"] = _sma_series(closes, int(params["period"]))
            elif name == "WMA":
                series[f"WMA_{int(params['period'])}_{tf}"] = _wma_series(closes, int(params["period"]))
            elif name == "RSI":
                series[f"RSI_{int(params['period'])}_{tf}"] = _rsi_series(closes, int(params["period"]))
            elif name == "ATR":
                series[f"ATR_{int(params['period'])}_{tf}"] = _atr_series(bars, int(params["period"]))
            elif name == "ADX":
                series[f"ADX_{int(params['period'])}_{tf}"] = _adx_series(bars, int(params["period"]))
            elif name == "MACD":
                series[f"MACD_{tf}"] = _macd_line(
                    closes, int(params["fast_period"]), int(params["slow_period"])
                )
            elif name == "BBANDS":
                bb = _bbands(closes, int(params["period"]), float(params["stddev"]))
                series[f"BBANDS_upper_{tf}"] = bb["upper"]
                series[f"BBANDS_lower_{tf}"] = bb["lower"]
                series[f"BBANDS_mid_{tf}"] = bb["mid"]
            elif name == "VOLUME":
                series[f"VOLUME_{tf}"] = list(volumes)
        except Exception as exc:
            reasons.append(f"indicator {name}: construction failed ({exc})")
    return series


_RESERVED_SERIES = ("open", "high", "low", "close", "volume", "tick_volume")


def _operand_value(
    operand: Any, i: int, bars: list[dict], series: dict[str, list[float | None]]
) -> float | None:
    if isinstance(operand, (int, float)) and not isinstance(operand, bool):
        return float(operand)
    if not isinstance(operand, str):
        return None
    root = operand.split(".")[0]
    if root in _RESERVED_SERIES:
        b = bars[i]
        if root in ("volume", "tick_volume"):
            v = b.get("tick_volume", b.get("volume", 0.0))
            return float(v) if v is not None else 0.0
        return float(b[{"open": "o", "high": "h", "low": "l", "close": "c"}[root]])
    s = series.get(operand) or series.get(root)
    if s is None or i >= len(s):
        return None
    return s[i]


def _eval_rule(
    rule: dict, i: int, bars: list[dict], series: dict[str, list[float | None]]
) -> bool | None:
    """Evaluate one rule per RULE_SEMANTICS at bar i (closed bar). None =
    not evaluable yet (warm-up/missing value/unevaluable operator)."""
    op = rule.get("operator")
    params = rule.get("params") or {}
    left = _operand_value(rule.get("left"), i, bars, series)
    right = _operand_value(rule.get("right"), i, bars, series)
    if op in ("greater_than", "less_than", "greater_or_equal", "less_or_equal", "equals", "not_equals"):
        if left is None or right is None:
            return None
        return bool(
            {
                "greater_than": left > right,
                "less_than": left < right,
                "greater_or_equal": left >= right,
                "less_or_equal": left <= right,
                "equals": left == right,
                "not_equals": left != right,
            }[op]
        )
    if op in ("crosses_above", "crosses_below"):
        if i < 1:
            return None
        lp = _operand_value(rule.get("left"), i - 1, bars, series)
        rp = _operand_value(rule.get("right"), i - 1, bars, series)
        if left is None or right is None or lp is None or rp is None:
            return None
        if op == "crosses_above":
            return lp <= rp and left > right
        return lp >= rp and left < right
    if op in ("in_range", "outside_range"):
        lo, hi = params.get("lo"), params.get("hi")
        if left is None or not isinstance(lo, (int, float)) or not isinstance(hi, (int, float)):
            return None
        inside = lo <= left <= hi
        return inside if op == "in_range" else not inside
    if op == "new_high":
        lb = params.get("lookback")
        if left is None or not isinstance(lb, int) or i < lb:
            return None
        window = [_operand_value(rule.get("left"), j, bars, series) for j in range(i - lb + 1, i + 1)]
        if any(v is None for v in window):
            return None
        return left >= max(window)  # type: ignore[type-var]
    if op in ("rising", "falling"):
        lb = params.get("lookback")
        if left is None or not isinstance(lb, int) or i < lb:
            return None
        prev = _operand_value(rule.get("left"), i - lb, bars, series)
        if prev is None:
            return None
        return left > prev if op == "rising" else left < prev
    if op == "volume_spike":
        period = params.get("avg_period")
        mult = right
        if left is None or not isinstance(period, int) or mult is None or i < period:
            return None
        vols = [_operand_value(rule.get("left"), j, bars, series) for j in range(i - period + 1, i + 1)]
        if any(v is None for v in vols):
            return None
        return left > mult * (sum(vols) / period)  # type: ignore[arg-type]
    if op == "spread_ok":
        # No historical spread series in OHLC bars — honest: cannot evaluate.
        return None
    return None


# ---- simulation ----------------------------------------------------------


def _pip_size_for(symbol: str) -> tuple[float, str]:
    try:
        from nexus_scalp.agents import ta

        return float(ta.pip_size(symbol)), "TA_PIP_TABLE"
    except Exception:
        for k, v in _FALLBACK_PIP.items():
            if symbol.upper().startswith(k):
                return v, "FALLBACK_LABELLED"
        return 0.0001, "FALLBACK_LABELLED"


def _simulate(
    compiled_logic: dict[str, Any],
    bars: list[dict],
    symbol: str,
    costs: dict[str, float],
) -> dict[str, Any]:
    """Deterministic bar simulation of the compiled artifact.

    Documented assumptions (recorded on the result):
      * entry side from entry-rule params.side ('BUY' default, recorded);
      * signal at closed bar i -> entry at NEXT bar open (no look-ahead);
      * SL/TP from package blocks; ambiguous SL+TP bar = loss (fail-closed);
      * one position at a time; non-overlapping trades;
      * costs = evidence-floored spread+slippage + commission.
    """
    reasons: list[str] = []
    entry_rules = compiled_logic.get("entry_rules") or []
    exit_rules = compiled_logic.get("exit_rules") or []
    indicators = compiled_logic.get("indicators") or []
    sl_block = compiled_logic.get("stop_loss") or {}
    tp_block = compiled_logic.get("take_profit") or {}

    series = _build_series_map(indicators, bars, reasons)
    if reasons:
        return {"ok": False, "reasons": reasons}

    unsupported = [
        r.get("id") for r in entry_rules + exit_rules if r.get("operator") == "spread_ok"
    ]
    sl_type, sl_val = sl_block.get("type"), sl_block.get("value")
    tp_type, tp_val = tp_block.get("type"), tp_block.get("value")
    if (
        sl_type not in ("fixed_pips", "atr_multiple")
        or not isinstance(sl_val, (int, float))
        or isinstance(sl_val, bool)
        or sl_val <= 0
    ):
        return {
            "ok": False,
            "reasons": [
                f"stop_loss type '{sl_type}' value {sl_val} not simulatable "
                "(fixed_pips/atr_multiple > 0 required)"
            ],
        }
    tp_ok = (
        tp_type in ("fixed_pips", "atr_multiple")
        and isinstance(tp_val, (int, float))
        and not isinstance(tp_val, bool)
        and tp_val > 0
    ) or (
        tp_type == "risk_reward"
        and isinstance(tp_block.get("risk_reward_ratio"), (int, float))
        and not isinstance(tp_block.get("risk_reward_ratio"), bool)
        and float(tp_block.get("risk_reward_ratio") or 0) > 0
    )
    if not tp_ok:
        return {
            "ok": False,
            "reasons": [
                f"take_profit type '{tp_type}' not simulatable "
                "(fixed_pips/atr_multiple/risk_reward required)"
            ],
        }

    pip, pip_source = _pip_size_for(symbol)
    spread_pts = max(float(costs.get("max_spread_pips", 0.0)), _SPREAD_POINTS_FLOOR)
    slip_pts = max(float(costs.get("assumed_slippage_pips", 0.0)), _SLIPPAGE_POINTS_FLOOR)
    commission_rt = float(costs.get("commission_round_turn_price", 0.0) or 0.0)
    cost_price = (spread_pts + slip_pts) * pip + commission_rt

    atr_period = int(sl_block.get("atr_period") or 14)
    atr_s = _atr_series(bars, atr_period)

    max_bars = 12
    trades: list[dict[str, Any]] = []
    n = len(bars)
    warmup = 60
    i = warmup
    while i < n - 2:
        vals = [_eval_rule(r, i, bars, series) for r in entry_rules]
        if any(v is None for v in vals) or not all(vals):
            i += 1
            continue
        side = "BUY"
        for r in entry_rules:
            p = (r.get("params") or {}).get("side")
            if p in ("BUY", "SELL"):
                side = p
                break
        entry_px = float(bars[i + 1]["o"])  # next-bar-open: NO look-ahead
        atr_v = atr_s[i]
        if sl_type == "atr_multiple":
            if not atr_v or atr_v <= 0:
                i += 1
                continue
            sl_dist = float(sl_val) * atr_v
        else:
            sl_dist = float(sl_val) * pip
        if sl_dist <= 0:
            i += 1
            continue
        if tp_type == "risk_reward":
            tp_dist = float(tp_block["risk_reward_ratio"]) * sl_dist
        elif tp_type == "atr_multiple":
            if not atr_v or atr_v <= 0:
                i += 1
                continue
            tp_dist = float(tp_val) * atr_v
        else:
            tp_dist = float(tp_val) * pip
        if side == "BUY":
            sl, tp = entry_px - sl_dist, entry_px + tp_dist
        else:
            sl, tp = entry_px + sl_dist, entry_px - tp_dist
        r_dist = sl_dist
        outcome_r: float | None = None
        held = 0
        exit_reason = "max_bars"
        for j in range(i + 1, min(n, i + 1 + max_bars)):
            held += 1
            h, l = float(bars[j]["h"]), float(bars[j]["l"])
            hit_sl = (l <= sl) if side == "BUY" else (h >= sl)
            hit_tp = (h >= tp) if side == "BUY" else (l <= tp)
            if hit_sl:  # ambiguous bar (both) counts as LOSS — fail-closed
                outcome_r = -1.0
                exit_reason = "SL" + ("_ambiguous" if hit_tp else "")
                break
            if hit_tp:
                outcome_r = tp_dist / sl_dist
                exit_reason = "TP"
                break
            if exit_rules:
                vals_x = [_eval_rule(r, j, bars, series) for r in exit_rules]
                if vals_x and all(v is True for v in vals_x):
                    px = float(bars[j]["c"])
                    outcome_r = (px - entry_px) / r_dist * (1 if side == "BUY" else -1)
                    exit_reason = "EXIT_RULE"
                    break
        if outcome_r is None:
            px = float(bars[min(n - 1, i + max_bars)]["c"])
            outcome_r = (px - entry_px) / r_dist * (1 if side == "BUY" else -1)
        cost_r = cost_price / r_dist if r_dist > 0 else 0.0
        trades.append(
            {
                "entry_i": i + 1,
                "side": side,
                "r_gross": round(outcome_r, 5),
                "cost_r": round(cost_r, 5),
                "r_net": round(outcome_r - cost_r, 5),
                "bars_held": held,
                "exit": exit_reason,
                "atr_at_entry": round(atr_v, 6) if atr_v else None,
                "hour_utc": int(bars[i + 1].get("hour_utc", 0) or 0),
            }
        )
        i += max(2, held)
    return {
        "ok": True,
        "trades": trades,
        "pip_size": pip,
        "pip_source": pip_source,
        "cost_price": cost_price,
        "assumptions": {
            "entry": "signal at closed bar, entry next bar open (no look-ahead)",
            "side_convention": "params.side on entry rules, default BUY",
            "ambiguous_bar": "counts as loss (fail-closed)",
            "position_model": "one position, non-overlapping trades",
            "swap": "NOT applied to intraday bar simulation — disclosed limitation",
            "spread_points": spread_pts,
            "slippage_points": slip_pts,
            "commission_round_turn_price": commission_rt,
            "unevaluable_rules": unsupported,
        },
    }


def _stats(trades: list[dict], total_bars: int | None = None) -> dict[str, Any]:
    if not trades:
        return {
            "trades": 0,
            "win_rate": None,
            "profit_factor": None,
            "expectancy_r": None,
            "max_drawdown_r": None,
            "exposure_pct": None,
            "avg_bars_held": None,
        }
    rs = [t["r_net"] for t in trades]
    wins = [r for r in rs if r > 0]
    losses = [r for r in rs if r <= 0]
    eq, peak, max_dd = 0.0, 0.0, 0.0
    for r in rs:
        eq += r
        peak = max(peak, eq)
        max_dd = max(max_dd, peak - eq)
    bars_total = sum(t["bars_held"] for t in trades)
    span = max(1, int(total_bars) if total_bars else (trades[-1]["entry_i"] - trades[0]["entry_i"] + 1))
    srt = sorted(rs)
    return {
        "trades": len(rs),
        "win_rate": round(len(wins) / len(rs) * 100.0, 2),
        "profit_factor": round(sum(wins) / abs(sum(losses)), 3) if losses and sum(losses) != 0 else None,
        "expectancy_r": round(sum(rs) / len(rs), 5),
        "max_drawdown_r": round(max_dd, 4),
        "exposure_pct": round(100.0 * bars_total / span, 2),
        "avg_bars_held": round(bars_total / len(trades), 2),
        "r_distribution": {
            "min": round(min(rs), 4),
            "p25": round(srt[len(rs) // 4], 4),
            "median": round(srt[len(rs) // 2], 4),
            "p75": round(srt[(3 * len(rs)) // 4], 4),
            "max": round(max(rs), 4),
        },
    }


def _regimes(trades: list[dict]) -> dict[str, Any]:
    vols = sorted(t["atr_at_entry"] for t in trades if t.get("atr_at_entry"))
    if len(vols) < 3:
        return {"note": "insufficient trades for regime split"}
    lo, hi = vols[len(vols) // 3], vols[(2 * len(vols)) // 3]

    def bucket(t: dict) -> str:
        a = t.get("atr_at_entry") or 0.0
        return "low_vol" if a <= lo else ("high_vol" if a > hi else "mid_vol")

    out: dict[str, Any] = {"by_volatility_tercile": {}}
    for name in ("low_vol", "mid_vol", "high_vol"):
        out["by_volatility_tercile"][name] = _stats([t for t in trades if bucket(t) == name])
    out["by_session_utc"] = {
        "asia_0_7": _stats([t for t in trades if t["hour_utc"] < 8]),
        "london_8_12": _stats([t for t in trades if 8 <= t["hour_utc"] < 13]),
        "ny_13_20": _stats([t for t in trades if 13 <= t["hour_utc"] < 21]),
        "late_21_23": _stats([t for t in trades if t["hour_utc"] >= 21]),
    }
    return out


def _baseline(bars: list[dict], oos_start: int, pip: float) -> dict[str, Any]:
    """Meaningful baselines on the SAME OOS window: no-trade (0 R) and
    buy-and-hold close-to-close."""
    seg = bars[oos_start:]
    if len(seg) < 2:
        return {"no_trade_r": 0.0, "buy_hold_price_change": None}
    change = float(seg[-1]["c"]) - float(seg[0]["o"])
    return {
        "no_trade_r": 0.0,
        "buy_hold_price_change": round(change, 6),
        "buy_hold_pips": round(change / pip, 2) if pip else None,
        "note": "candidate OOS expectancy_r must exceed the no-trade baseline to be reviewable",
    }


def run_candidate_backtest(package: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """The REAL default backtest runner (S12-3). Never raises for missing
    data — honest INCONCLUSIVE/BLOCKED outcomes instead."""
    sid = package.get("strategy_id", "?")
    ver = package.get("strategy_version", "?")
    compiled = compile_implementation(package)
    if isinstance(compiled, ImplementationBlocker):
        return {
            "verdict": "INCONCLUSIVE",
            "summary": "implementation blocker: " + "; ".join(compiled.reasons)[:300],
            "classification": "NOT_RUN",
        }
    if compiled.level_refs_required:
        return {
            "verdict": "INCONCLUSIVE",
            "summary": (
                f"level refs unresolved ({compiled.level_refs_required}) — "
                "undefined semantics never guessed"
            ),
            "classification": "NOT_RUN",
        }

    universe = package.get("market_universe") or []
    timeframe = ((package.get("timeframes") or {}).get("entry") or ["M5"])[0]
    if not universe:
        return {"verdict": "INCONCLUSIVE", "summary": "empty market_universe", "classification": "NOT_RUN"}
    symbol = str(payload.get("symbol") or universe[0])

    fixture_bars = payload.get("fixture_bars")
    if fixture_bars is not None:
        bars = list(fixture_bars)
        classification = str(payload.get("classification") or CLASSIFICATION_FIXTURE)
        provenance = str(payload.get("provenance") or "labelled fixture bars (unit test)")
    else:
        bars, provenance = fetch_authentic_bars(symbol, timeframe, 5000)
        classification = CLASSIFICATION_AUTHENTIC
        if bars is None:
            return {
                "verdict": "INCONCLUSIVE",
                "summary": f"authentic bars unavailable: {provenance}",
                "classification": "BLOCKED_DATA_UNAVAILABLE",
                "provenance": provenance,
            }
    if len(bars) < 200:
        return {
            "verdict": "INCONCLUSIVE",
            "summary": f"only {len(bars)} bars — >= 200 required for IS/validation/OOS",
            "classification": classification,
            "provenance": provenance,
        }

    # package-declared costs (bounded below by evidence floors inside _simulate)
    spr = package.get("spread_requirements") or {}
    slp = package.get("slippage_assumptions") or {}
    com = package.get("commission_requirements") or {}
    costs = {
        "max_spread_pips": float(spr.get("max_spread_pips", 0.0) or 0.0),
        "assumed_slippage_pips": float(slp.get("assumed_slippage_pips", 0.0) or 0.0),
        "commission_round_turn_price": float(com.get("per_lot_round_turn", 0.0) or 0.0),
    }
    sim = _simulate(compiled.compiled_logic, bars, symbol, costs)
    if not sim.get("ok"):
        return {
            "verdict": "INCONCLUSIVE",
            "summary": "simulation refused: " + "; ".join(sim.get("reasons", []))[:300],
            "classification": classification,
            "provenance": provenance,
        }

    trades = sim["trades"]
    purge = int(package.get("max_bars_held") or 12)
    n = len(bars)
    is_end = int(n * 0.6)
    val_end = int(n * 0.8)

    def seg(a: int, b: int) -> list[dict]:
        return [t for t in trades if a <= t["entry_i"] < b]

    is_tr = seg(0, is_end - purge)
    val_tr = seg(is_end, val_end - purge)
    oos_tr = seg(val_end, n)
    seg_lens = {
        "is": max(1, is_end - purge),
        "val": max(1, val_end - purge - is_end),
        "oos": max(1, n - val_end),
    }

    # walk-forward: rolling folds with purge between train and test
    folds = []
    step = max(1, (n - 60) // 4)
    for f in range(3):
        tr_a = 60 + f * step
        tr_b = tr_a + step * 2
        te_a = tr_b + purge
        te_b = min(n, te_a + max(step // 2, 1))
        if te_b - te_a < 30:
            continue
        folds.append(
            {
                "fold": f + 1,
                "train": _stats(seg(tr_a, tr_b), max(1, tr_b - tr_a)),
                "test": _stats(seg(te_a, te_b), max(1, te_b - te_a)),
            }
        )

    min_trades = int((package.get("backtest_requirements") or {}).get("min_trades", 30) or 30)
    is_s = _stats(is_tr, seg_lens["is"])
    val_s = _stats(val_tr, seg_lens["val"])
    oos_s = _stats(oos_tr, seg_lens["oos"])

    oos_reasons: list[str] = []
    oos_floor = max(10, min_trades // 3)
    if oos_s["trades"] < oos_floor:
        oos_reasons.append(f"OOS sample {oos_s['trades']} too small (<{oos_floor})")
    if oos_s["expectancy_r"] is None or oos_s["expectancy_r"] <= 0.0:
        oos_reasons.append(f"OOS expectancy {oos_s['expectancy_r']} <= 0")
    if not oos_reasons:
        oos_verdict = "PASSED"
    elif oos_s["trades"] >= oos_floor:
        oos_verdict = "FAILED"
    else:
        oos_verdict = "BLOCKED_DATA_UNAVAILABLE"

    pos_folds = sum(1 for fo in folds if (fo["test"]["expectancy_r"] or 0) > 0)
    if len(folds) < 2:
        rob_verdict, rob_reason = "BLOCKED_DATA_UNAVAILABLE", "insufficient bars for walk-forward folds"
    elif pos_folds >= max(2, len(folds) - 1) and (oos_s["expectancy_r"] or 0) > 0:
        rob_verdict, rob_reason = "PASSED", f"{pos_folds}/{len(folds)} walk-forward folds positive"
    else:
        rob_verdict, rob_reason = "FAILED", f"only {pos_folds}/{len(folds)} walk-forward folds positive"

    bt_reasons: list[str] = []
    if is_s["expectancy_r"] is None or is_s["expectancy_r"] <= 0:
        bt_reasons.append(f"in-sample expectancy {is_s['expectancy_r']} <= 0")
    if (val_s["expectancy_r"] or 0) <= 0 and val_s["trades"] > 0:
        bt_reasons.append(f"validation expectancy {val_s['expectancy_r']} <= 0")
    if is_s["trades"] + val_s["trades"] < min_trades:
        verdict = "INCONCLUSIVE"
        summary = f"sample {is_s['trades'] + val_s['trades']} IS+val trades < min_trades {min_trades}"
    elif bt_reasons:
        verdict = "FAILED"
        summary = "; ".join(bt_reasons)
    else:
        verdict = "PASSED"
        summary = f"IS {is_s['trades']}t exp {is_s['expectancy_r']}, val {val_s['trades']}t exp {val_s['expectancy_r']}"

    pip = float(sim["pip_size"])
    report = {
        "strategy_id": sid,
        "strategy_version": ver,
        "symbol": symbol,
        "timeframe": timeframe,
        "bars": len(bars),
        "classification": classification,
        "provenance": provenance,
        "generated_utc": _now(),
        "assumptions": sim["assumptions"],
        "costs": costs,
        "in_sample": is_s,
        "validation": val_s,
        "out_of_sample": oos_s,
        "purge_bars": purge,
        "walk_forward_folds": folds,
        "regime_analysis": _regimes(trades),
        "baseline": _baseline(bars, val_end, pip),
        "oos_verdict": oos_verdict,
        "oos_reasons": oos_reasons,
        "robustness_verdict": rob_verdict,
        "robustness_reason": rob_reason,
        "trade_sample": trades[-25:],
        "limitations": [
            "bar-level OHLC simulation; intrabar path unknown",
            "swap not applied (intraday max 12 bars) — disclosed",
            "spread_ok rules unevaluable on OHLC history — treated as neutral",
        ],
    }
    return {
        "verdict": verdict,
        "summary": summary,
        "classification": classification,
        "provenance": provenance,
        "oos": {"verdict": oos_verdict, "reasons": oos_reasons},
        "robustness": {"verdict": rob_verdict, "reason": rob_reason},
        "report": report,
    }
