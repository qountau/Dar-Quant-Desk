"""Deterministic technical-analysis math shared by scanner + analyst.

Pure Python over real bar dicts {"t,o,h,l,c,v"}. No external deps, no
fabrication: functions return None/[] when the series is too short.
"""
from __future__ import annotations

import math
from typing import Any

Bar = dict[str, Any]


def pip_size(symbol: str) -> float:
    s = symbol.upper()
    if "JPY" in s:
        return 0.001
    if "XAU" in s or "GOLD" in s:
        return 0.01
    return 0.00001


def display_pip(symbol: str) -> float:
    """Standard market pip for SPREAD display (FX 0.0001, JPY 0.01, XAU 0.01).
    Distinct from pip_size() which is the ENGINE sizing unit ($1/lot per unit)."""
    s = symbol.upper()
    if "JPY" in s:
        return 0.01
    if "XAU" in s or "GOLD" in s:
        return 0.01
    return 0.0001


def contract_size(symbol: str) -> float:
    s = symbol.upper()
    return 100.0 if ("XAU" in s or "GOLD" in s) else 100_000.0


def ema(values: list[float], period: int) -> list[float]:
    if len(values) < period:
        return []
    k = 2.0 / (period + 1.0)
    out = [sum(values[:period]) / period]
    for v in values[period:]:
        out.append(v * k + out[-1] * (1.0 - k))
    return out


def rsi(closes: list[float], period: int = 14) -> float | None:
    if len(closes) < period + 1:
        return None
    gains, losses = [], []
    for i in range(1, len(closes)):
        d = closes[i] - closes[i - 1]
        gains.append(max(0.0, d))
        losses.append(max(0.0, -d))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def macd(closes: list[float], fast: int = 12, slow: int = 26, signal: int = 9):
    """Returns (macd_line, signal_line, histogram) — last values, or (None,)*3."""
    ef, es = ema(closes, fast), ema(closes, slow)
    if not ef or not es or len(ef) < signal:
        return None, None, None
    # align tails
    n = min(len(ef), len(es))
    line = [ef[-n + i] - es[-n + i] for i in range(n)]
    sig = ema(line, signal)
    if not sig:
        return None, None, None
    return line[-1], sig[-1], line[-1] - sig[-1]


def atr(bars: list[Bar], period: int = 14) -> float | None:
    if len(bars) < period + 1:
        return None
    trs = []
    for i in range(1, len(bars)):
        h, l, pc = bars[i]["h"], bars[i]["l"], bars[i - 1]["c"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return sum(trs[-period:]) / period


def support_resistance(bars: list[Bar], lookback: int = 60, zone: int = 3):
    """Rolling pivot highs/lows -> (resistance, support) using real extremes."""
    if len(bars) < lookback:
        return None, None
    win = bars[-lookback:]
    res = max(b["h"] for b in win)
    sup = min(b["l"] for b in win)
    return res, sup


def regime(bars: list[Bar]) -> str:
    """EMA20/50 slope classification over real closes."""
    closes = [b["c"] for b in bars]
    e20, e50 = ema(closes, 20), ema(closes, 50)
    if not e20 or not e50:
        return "UNKNOWN"
    n = min(len(e20), len(e50))
    slope20 = e20[-1] - e20[-min(n, 10)]
    diff = e20[-1] - e50[-1]
    if diff > 0 and slope20 > 0:
        return "UPTREND"
    if diff < 0 and slope20 < 0:
        return "DOWNTREND"
    return "RANGE"


def momentum_score(bars: list[Bar]) -> float | None:
    """ROC(10) in pips-neutral % + EMA alignment, bounded [-1, 1]."""
    closes = [b["c"] for b in bars]
    if len(closes) < 30:
        return None
    roc = (closes[-1] - closes[-11]) / closes[-11] if closes[-11] else 0.0
    e20, e50 = ema(closes, 20), ema(closes, 50)
    if not e20 or not e50:
        return None
    align = 1.0 if e20[-1] > e50[-1] else -1.0
    score = math.tanh(roc * 500.0) * 0.7 + align * 0.3
    return max(-1.0, min(1.0, score))


def tick_activity(bars: list[Bar]) -> float | None:
    """Real tick-volume activity ratio (recent vs baseline). None when no volume."""
    vols = [b.get("v") or 0.0 for b in bars[-50:]]
    if len(vols) < 20 or sum(vols) == 0:
        return None
    base = sum(vols[:40]) / 40.0
    if base == 0:
        return None
    return round(sum(vols[-10:]) / 10.0 / base, 3)


SESSIONS_UTC = {  # (start_hour_utc, end_hour_utc) — end wraps midnight
    "SYDNEY": (21, 6),
    "TOKYO": (0, 9),
    "LONDON": (7, 16),
    "NEW_YORK": (12, 21),
}


def active_sessions(hour_utc: int) -> list[str]:
    out = []
    for name, (s, e) in SESSIONS_UTC.items():
        if s <= e:
            if s <= hour_utc < e:
                out.append(name)
        else:
            if hour_utc >= s or hour_utc < e:
                out.append(name)
    return out
