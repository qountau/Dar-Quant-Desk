"""AGENT 2 — Technical + AI Analyst.

Input : real bars from the gateway + scanner opportunities (+ research context).
Work  : deterministic TA (EMA20/50/200, RSI14, MACD, ATR, S/R, regime, pattern
        detection) producing candidate setups with entry zone / SL / TP /
        confidence / reason / evidence pointers.
        Optional LLM enrichment ONLY when a provider is actually configured;
        otherwise the response carries "ai_provider": "NOT_CONFIGURED" —
        never a hallucinated narrative.

Output: tf_setups + GET /api/agents/analyst/setups.
"""

from __future__ import annotations

import json
from typing import Any

from nexus_scalp.agents import ta
from nexus_scalp.agents.contracts import (
    SOURCE_COMPUTED_FROM_BARS,
    ErrorCodes,
    envelope,
    error_envelope,
    now_iso,
)

# pattern -> (typical R:R target multiple of ATR-based risk)
PATTERN_TARGETS = {
    "BREAKOUT_RETEST": 2.2,
    "MOMENTUM_CONTINUATION": 2.0,
    "RANGE_FADE": 1.2,
    "TREND_PULLBACK": 1.8,
}


class TechnicalAnalystAgent:
    name = "analyst"

    def __init__(self, gateway, store):
        self.gateway = gateway
        self.store = store

    def run(
        self, symbols: list[str] | None = None, timeframe: str = "M5", bars_count: int = 250
    ) -> dict[str, Any]:
        st = self.gateway.status
        if not st.connected:
            return error_envelope(
                ErrorCodes.MT5_NOT_CONNECTED, f"analyst needs real bars: {st.detail}"
            )

        syms = symbols or [
            r["symbol"]
            for r in self.store.query(
                "SELECT DISTINCT symbol FROM tf_opportunities ORDER BY rank LIMIT 7"
            )
        ]
        if not syms:
            return error_envelope(
                ErrorCodes.NO_DATA, "no scanner opportunities in DB — run scanner first"
            )

        ai_status = self._ai_provider_status()
        setups: list[dict[str, Any]] = []
        for sym in syms:
            bars = self.gateway.bars(sym, timeframe=timeframe, count=bars_count)
            if len(bars) < 60:
                continue
            setup = self._evaluate(sym, bars, timeframe, ai_status)
            if setup:
                setups.append(setup)

        for s in setups:
            self.store.execute(
                "INSERT INTO tf_setups(ts_utc, symbol, side, entry, entry_low,"
                " entry_high, sl, tp, confidence, reason, evidence, regime,"
                " ai_provider, status, source) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    now_iso(),
                    s["symbol"],
                    s["side"],
                    s["entry"],
                    s["entry_low"],
                    s["entry_high"],
                    s["sl"],
                    s["tp"],
                    s["confidence"],
                    s["reason"],
                    json.dumps(s["evidence"]),
                    s["regime"],
                    s["ai_provider"],
                    "CANDIDATE",
                    SOURCE_COMPUTED_FROM_BARS,
                ),
            )
        self.store.event(
            self.name,
            "evaluate_setups",
            "PASS" if setups else "NO_DATA",
            f"{len(setups)} setups from {len(syms)} symbols",
        )
        if not setups:
            return envelope(
                {
                    "setups": [],
                    "ai_provider": ai_status,
                    "note": "no qualifying setup on current bars",
                },
                source=SOURCE_COMPUTED_FROM_BARS,
            )
        return envelope(
            {"setups": setups, "ai_provider": ai_status}, source=SOURCE_COMPUTED_FROM_BARS
        )

    # ---- deterministic evaluation ----------------------------------------
    def _evaluate(
        self, sym: str, bars: list[dict], timeframe: str, ai_status: str
    ) -> dict[str, Any] | None:
        closes = [b["c"] for b in bars]
        pip = ta.pip_size(sym)
        a = ta.atr(bars, 14)
        if not a:
            return None
        e20, e50 = ta.ema(closes, 20), ta.ema(closes, 50)
        e200 = ta.ema(closes, 200)
        rsi_v = ta.rsi(closes, 14)
        macd_l, macd_s, macd_h = ta.macd(closes)
        reg = ta.regime(bars)
        res, sup = ta.support_resistance(bars)
        price = closes[-1]
        mom = ta.momentum_score(bars)
        if None in (rsi_v, mom) or not e20 or not e50:
            return None

        # pattern detection (real price structure)
        pattern, side = self._pattern(bars, reg, res, sup, a)
        if not pattern:
            return None

        # entry zone around current price, widened by spread estimate (1 pip base)
        entry_low = price - 0.25 * a
        entry_high = price + 0.25 * a
        if side == "BUY":
            sl = price - 1.0 * a
            rr = PATTERN_TARGETS[pattern]
            tp = price + rr * a
        else:
            sl = price + 1.0 * a
            rr = PATTERN_TARGETS[pattern]
            tp = price - rr * a

        # confluence scoring -> confidence 0..100
        score = 40.0
        reasons = [pattern.replace("_", " ").title()]
        if (side == "BUY" and mom > 0) or (side == "SELL" and mom < 0):
            score += 15
            reasons.append("momentum aligned")
        if (side == "BUY" and rsi_v > 50) or (side == "SELL" and rsi_v < 50):
            score += 10
            reasons.append(f"RSI {rsi_v:.1f} supportive")
        if macd_h is not None and (
            (side == "BUY" and macd_h > 0) or (side == "SELL" and macd_h < 0)
        ):
            score += 10
            reasons.append("MACD histogram aligned")
        if (side == "BUY" and reg == "UPTREND") or (side == "SELL" and reg == "DOWNTREND"):
            score += 10
            reasons.append(f"regime {reg}")
        if a / pip > 8:
            score += 5
            reasons.append(f"volatility {a / pip:.0f}p ATR")

        evidence = {
            "ema20": e20[-1],
            "ema50": e50[-1],
            "ema200": e200[-1] if e200 else None,
            "rsi14": round(rsi_v, 2),
            "macd": {"line": macd_l, "signal": macd_s, "hist": macd_h},
            "atr_pips": round(a / pip, 1),
            "support": sup,
            "resistance": res,
            "bars": len(bars),
            "timeframe": timeframe,
            "last_bar_utc": bars[-1]["t"],
        }
        return {
            "symbol": sym,
            "side": side,
            "pattern": pattern,
            "entry": price,
            "entry_low": entry_low,
            "entry_high": entry_high,
            "sl": sl,
            "tp": tp,
            "risk_reward": rr,
            "confidence": round(min(97.0, score), 1),
            "reason": "; ".join(reasons),
            "regime": reg,
            "ai_provider": ai_status,
            "evidence": evidence,
            "source": SOURCE_COMPUTED_FROM_BARS,
        }

    @staticmethod
    def _pattern(bars: list[dict], reg: str, res, sup, a):
        closes = [b["c"] for b in bars]
        price = closes[-1]
        if res is None or sup is None:
            return None, None
        hh = max(b["h"] for b in bars[-41:-1])
        ll = min(b["l"] for b in bars[-41:-1])
        # breakout retest
        if closes[-3] > hh and abs(closes[-1] - hh) < 0.6 * a:
            return "BREAKOUT_RETEST", "BUY"
        if closes[-3] < ll and abs(closes[-1] - ll) < 0.6 * a:
            return "BREAKOUT_RETEST", "SELL"
        # momentum continuation in trend regime
        if reg == "UPTREND" and price > closes[-6] * 1.0005 and price > (sup + res) / 2:
            return "MOMENTUM_CONTINUATION", "BUY"
        if reg == "DOWNTREND" and price < closes[-6] * 0.9995 and price < (sup + res) / 2:
            return "MOMENTUM_CONTINUATION", "SELL"
        # range fade at extremes
        width = res - sup
        if width > 1.2 * a:
            if price >= res - 0.25 * a:
                return "RANGE_FADE", "SELL"
            if price <= sup + 0.25 * a:
                return "RANGE_FADE", "BUY"
        # trend pullback to EMA20
        if reg in ("UPTREND", "DOWNTREND"):
            e20 = ta.ema(closes, 20)
            if e20 and abs(price - e20[-1]) < 0.5 * a:
                return "TREND_PULLBACK", "BUY" if reg == "UPTREND" else "SELL"
        return None, None

    @staticmethod
    def _ai_provider_status() -> str:
        """Real provider detection — never a placeholder."""
        import os

        if os.environ.get("NEXUS_AI_PROVIDER_KEY") or os.environ.get("NEXUS_AI_API_KEY"):
            try:  # provider present: only claim configured if integration imports
                from nexus_scalp.ai_providers import integration  # noqa: F401

                return "CONFIGURED"
            except Exception:
                return "NOT_CONFIGURED"
        return "NOT_CONFIGURED"
