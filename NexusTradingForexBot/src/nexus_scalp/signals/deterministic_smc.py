"""Deterministic SMC scalping signal engine — MQL5 reference port v1.

Source: EliteLiquidityScalper_Pro_v3_MultiSymbol_v501.mq5 (SHA-256
140009d3c40820b3f0d061939b0797100ce9cd6559b74c9e5acbbd361e02b3f7), the
owner's reference robot. Ported intent (NOT a copy of the EA, no second
robot): the SMC Doctrine v3.15/3.16 entry logic translated to deterministic
Python so every approved instrument produces GENUINE BUY/SELL/NO_TRADE
decisions even where no ML model exists (mandate §5-6: report
MODEL_NOT_AVAILABLE, keep deterministic analysis running, never invent
model probabilities).

Ported modules (feature matrix in the handover report):
  * Liquidity sweeps of swing/pool levels with pierce-depth ceiling
    (SMC15_CheckPoolSweeps, InpSweepMaxDepthATR=2.0, InpSweepQualityFloor).
  * Fair Value Gaps with quality floor (SMC15_UpdateFVGs,
    InpFVGQualityFloor=0.25).
  * Order-block zones from displacement (SMC15 OB tiers T1/T2/T3,
    InpOBQualityFloor=0.25).
  * Premium/Discount equilibrium gate (SMC15_PDOf, InpSMC15_UsePD).
  * Session quality — London KZ 07-10 UTC, NY KZ 12-15 UTC, Asian range
    00-06 server (SMC15_KZWindow / InpSMC15_UseSessions; QUALITY mode grades,
    never hard-blocks — the reference's SESS_QUALITY behavior).
  * Spread engine in points (InpMaxSpreadAbsPts=0 -> auto/ATR-scaled).
  * SL = sweep extreme ± SLFloorATRMult(1.2) x ATR + spread multiple floor
    (InpSLFloorSpreadXV79=2.5); TP1 = 1R partial, TP2 = liquidity target /
    MinRR(2.0).
  * Duplicate-signal prevention (per symbol+direction TTL).
  * Doctrine score → confidence (soft gates; the reference's doctrine
    vetoes are score penalties, InpMaxScoreAdj=15).

REJECTED from the reference (risk mandate): martingale, unbounded grids,
recovery-by-size, basket pyramid adds (InpBasketEnableV70 class), unbounded
entries. Portfolio caps stay with the central RiskEngine.

NEVER touches orders: it only produces a proposed decision; the existing
SignalPolicy whitelist + RiskEngine + OrderManager remain authoritative.
"""

from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

logger = logging.getLogger(__name__)

# --- reference defaults (input lines cited per constant) -------------------
SWING_CONFIRM_BARS = 3  # InpSMC15_SwingBars
SWEEP_MAX_DEPTH_ATR = 2.0  # InpSweepMaxDepthATR
SWEEP_MIN_DEPTH_ATR = 0.02  # a "sweep" must pierce at all (noise floor)
SWEEP_CONFIRM_BARS = 2  # InpSweepConfirmBars: displacement confirm window
DISP_BODY_ATR = 1.20  # InpDispBodyATR: confirm bar body >= x ATR
SWEEP_QUALITY_FLOOR = 0.25  # InpSweepQualityFloor: below -> no-track fail-safe
SWEEP_QUALITY_BOOST = 15.0  # InpSweepQualityBoost: score pts at max quality
FVG_QUALITY_FLOOR = 0.25  # InpFVGQualityFloor
OB_QUALITY_FLOOR = 0.25  # InpOBQualityFloor
SL_FLOOR_ATR_MULT = 1.2  # InpSLFloorATRMult
SL_FLOOR_SPREAD_X = 2.5  # InpSLFloorSpreadXV79
MIN_RR = 2.0  # InpMinRR (to TP2)
MAX_SPREAD_ATR_FRAC = 0.10  # auto spread cap: 10% of ATR
SESSION_LONDON_KZ = (7, 10)  # InpSMC15_LondonKZStart/End (UTC hours)
SESSION_NY_KZ = (12, 15)  # InpSMC15_NYKZStart/End (UTC hours)
ASIA_RANGE = (0, 6)  # InpSMC15_AsiaStartH/EndH (server hours)
DUP_TTL_SEC = 300.0  # duplicate-signal prevention window per sym+dir
#: SECTION 07 (S7-3): declared engine version (MQL5 reference port v1 — the
#: module contract), carried on every proposal this engine produces.
ENGINE_VERSION = "mql5_ref_port_v1"
MIN_ATR_PTS = 1e-9


@dataclass
class DeterministicCandidate:
    symbol: str
    direction: int  # +1 buy / -1 sell
    entry: float
    stop_loss: float
    take_profit_1: float
    take_profit_2: float
    confidence: float  # doctrine score / 100, capped [0.05, 0.95]
    strategy_id: str = "deterministic_smc_v1"
    timeframe: str = "M1"
    reasons: list[str] = field(default_factory=list)
    evidence: dict[str, Any] = field(default_factory=dict)
    session: str = ""
    spread_pts: float = 0.0
    regime: str = ""
    created_at: float = field(default_factory=time.time)
    expires_at: float = 0.0
    model_status: str = "MODEL_NOT_AVAILABLE"

    def snapshot(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "direction": self.direction,
            "entry": self.entry,
            "stop_loss": self.stop_loss,
            "take_profit_1": self.take_profit_1,
            "take_profit_2": self.take_profit_2,
            "confidence": round(self.confidence, 4),
            "strategy_id": self.strategy_id,
            "timeframe": self.timeframe,
            "reasons": list(self.reasons),
            "evidence": dict(self.evidence),
            "session": self.session,
            "spread_pts": round(self.spread_pts, 2),
            "regime": self.regime,
            "expires_at": self.expires_at,
            "model_status": self.model_status,
        }


def det_candidate_to_proposal(
    cand: DeterministicCandidate,
    tick: Any,
    *,
    request_id: str | None = None,
) -> Any:
    """Build the executable TradeProposal for a deterministic candidate.

    SECTION 07 (S7-2/S7-3): ONE construction site for det-SMC proposals so
    the signal-identity contract is testable and the evidence snapshot
    (`det_evidence`) actually lands on the proposal (the previous inline
    assignment on the frozen model always raised and was swallowed). Every
    field carries REAL producer values — candidate geometry, strategy id,
    declared engine version, M1 timeframe, the candidate's own TTL, the
    declared asset taxonomy, and the candidate's evidence.
    """
    from nexus_scalp.domain.instrument_taxonomy import classify_asset_class
    from nexus_scalp.domain.models import ActionType, TradeProposal

    expires_at = None
    try:
        if float(getattr(cand, "expires_at", 0.0) or 0.0) > 0:
            expires_at = datetime.fromtimestamp(float(cand.expires_at), tz=UTC)
    except (OverflowError, OSError, ValueError):
        expires_at = None
    direction = int(getattr(cand, "direction", 0) or 0)
    snapshot: dict[str, Any]
    try:
        snapshot = dict(cand.snapshot())
    except Exception:
        snapshot = {"strategy_id": str(getattr(cand, "strategy_id", ""))}
    # SECTION 07 (S7-5): a partial/malformed deterministic candidate (missing
    # evidence["rr"], non-positive geometry, inconsistent ladder) must produce
    # a CLEAN, reasoned NO_TRADE — never an uncaught TradeProposal ValidationError
    # that would kill the live tick loop. Identity stays None (NO_TRADE
    # convention); the reason is machine-readable and precise.
    rr = float(cand.evidence.get("rr", 0.0) or 0.0) if isinstance(cand.evidence, dict) else 0.0
    geometry_ok = (
        direction != 0
        and rr > 0.0
        and math.isfinite(float(cand.entry))
        and math.isfinite(float(cand.stop_loss))
        and math.isfinite(float(cand.take_profit_2))
        and float(cand.entry) > 0
        and float(cand.stop_loss) > 0
        and float(cand.take_profit_2) > 0
    )
    if not geometry_ok:
        return TradeProposal(
            request_id=request_id or f"det_{int(time.time() * 1000)}_{cand.symbol}",
            symbol=cand.symbol,
            generated_at=datetime.now(UTC),
            action=ActionType.NO_TRADE,
            confidence=0.0,
            proposed_entry=float(cand.entry) if isinstance(cand.entry, (int, float)) and float(cand.entry) > 0 else 1.0,
            stop_loss=1.0,
            take_profit=1.0,
            risk_reward_ratio=1.0,
            reason_code="DET_GEOMETRY_INCOMPLETE",
            decision_stage="DET_CANDIDATE_GATE",
            blocked_by="DET_GEOMETRY_INCOMPLETE",
            regime=None,
            market_condition=None,
        )
    return TradeProposal(
        request_id=request_id or f"det_{int(time.time() * 1000)}_{cand.symbol}",
        symbol=cand.symbol,
        generated_at=datetime.now(UTC),
        action=ActionType.BUY if direction > 0 else ActionType.SELL,
        confidence=cand.confidence,
        proposed_entry=cand.entry,
        stop_loss=cand.stop_loss,
        take_profit=cand.take_profit_2,
        risk_reward_ratio=float(cand.evidence.get("rr", 0.0) or 0.0),
        reason_code=f"DET_SMC_{'BUY' if direction > 0 else 'SELL'}",
        asset_class=classify_asset_class(cand.symbol),
        strategy_id=str(getattr(cand, "strategy_id", "") or "deterministic_smc_v1"),
        strategy_version=ENGINE_VERSION,
        timeframe=str(getattr(cand, "timeframe", "") or "M1"),
        expires_at=expires_at,
        supporting_features={
            "session": getattr(cand, "session", ""),
            "spread_pts": getattr(cand, "spread_pts", 0.0),
            "regime": getattr(cand, "regime", ""),
            "model_status": getattr(cand, "model_status", ""),
        },
        det_evidence=snapshot,
    )


def _atr(bars: list[Any], period: int = 14) -> float:
    if len(bars) < 2:
        return 0.0
    trs: list[float] = []
    for i in range(1, len(bars)):
        hi = float(getattr(bars[i], "high", 0.0) or 0.0)
        lo = float(getattr(bars[i], "low", 0.0) or 0.0)
        pc = float(getattr(bars[i - 1], "close", 0.0) or 0.0)
        if hi <= 0 or lo <= 0:
            continue
        trs.append(max(hi - lo, abs(hi - pc), abs(lo - pc)))
    if not trs:
        return 0.0
    window = trs[-period:]
    return sum(window) / len(window)


def swing_points(bars: list[Any], confirm: int = SWING_CONFIRM_BARS) -> tuple[list, list]:
    """Confirmed swing highs/lows (SMC15_UpdateSwingsTF: N bars each side)."""
    highs: list[tuple[int, float]] = []
    lows: list[tuple[int, float]] = []
    n = len(bars)
    for i in range(confirm, n - confirm):
        hi = float(getattr(bars[i], "high", 0.0) or 0.0)
        lo = float(getattr(bars[i], "low", 0.0) or 0.0)
        if hi <= 0 or lo <= 0:
            continue
        is_high = all(
            hi >= float(getattr(bars[j], "high", 0.0) or 0.0)
            for j in range(i - confirm, i + confirm + 1)
        )
        is_low = all(
            lo <= float(getattr(bars[j], "low", 0.0) or 0.0)
            for j in range(i - confirm, i + confirm + 1)
        )
        if is_high:
            highs.append((i, hi))
        if is_low:
            lows.append((i, lo))
    return highs, lows


def session_label(now: datetime | None = None) -> tuple[str, float]:
    """(label, quality 0..1) — SESS_QUALITY semantics: grade, never hard-block."""
    now = now or datetime.now(UTC)
    h = now.hour
    london = SESSION_LONDON_KZ[0] <= h < SESSION_LONDON_KZ[1]
    ny = SESSION_NY_KZ[0] <= h < SESSION_NY_KZ[1]
    asia = ASIA_RANGE[0] <= h < ASIA_RANGE[1]
    if london or ny:
        return ("KILLZONE", 1.0)
    if asia:
        return ("ASIAN", 0.6)
    return ("OFF_SESSION", 0.4)


def spread_ok(spread_pts: float, atr_pts: float, max_abs_pts: float = 0.0) -> tuple[bool, float]:
    """Spread engine (all in points): absolute cap or auto = 10% of ATR."""
    cap = (
        max_abs_pts if max_abs_pts and max_abs_pts > 0 else max(MAX_SPREAD_ATR_FRAC * atr_pts, 1.0)
    )
    return (spread_pts <= cap, cap)


def detect_fvg(bars: list[Any]) -> dict[str, Any] | None:
    """3-candle imbalance (SMC15_UpdateFVGs): gap with quality = size/ATR."""
    if len(bars) < 3:
        return None
    atr = _atr(bars)
    if atr <= MIN_ATR_PTS:
        return None
    b0, _b1, b2 = bars[-3], bars[-2], bars[-1]
    h0 = float(getattr(b0, "high", 0.0) or 0.0)
    l0 = float(getattr(b0, "low", 0.0) or 0.0)
    h2 = float(getattr(b2, "high", 0.0) or 0.0)
    l2 = float(getattr(b2, "low", 0.0) or 0.0)
    if h2 < l0:  # bullish FVG: gap between b0 high and b2 low
        size = l0 - h2
        q = min(1.0, size / (0.5 * atr))
        if q >= FVG_QUALITY_FLOOR:
            return {"kind": "BULL", "size": size, "quality": q, "top": l0, "bottom": h2}
    if l2 > h0:  # bearish FVG
        size = l2 - h0
        q = min(1.0, size / (0.5 * atr))
        if q >= FVG_QUALITY_FLOOR:
            return {"kind": "BEAR", "size": size, "quality": q, "top": l2, "bottom": h0}
    return None


def sweep_quality(
    sweep: dict[str, Any],
    bars: list[Any],
    highs: list,
    lows: list,
    atr: float,
    sess_q: float,
) -> float:
    """SweepQualityScore port (reference :20332): 5 weighted components,
    clamp [0,1] — 0.25 pierce magnitude (saturates 2 ATR) + 0.25 close-back
    reclaim + 0.25 significance (equal highs/lows within tolerance) + 0.15/0.07
    session timing + 0.10 structure reclaim (swept beyond last swing)."""
    if atr <= MIN_ATR_PTS:
        return 0.5  # fail-safe neutral (reference)
    q = 0.0
    pierce = float(sweep.get("pierce", 0.0))
    # 1) pierce magnitude, saturating at 2 ATR
    q += 0.25 * max(0.0, min(1.0, (pierce / atr) / SWEEP_MAX_DEPTH_ATR))
    # 2) close-back: fraction of the pierce the close reclaimed
    extreme = float(sweep.get("extreme", 0.0))
    cl = float(sweep.get("close", 0.0))
    if pierce > 0 and cl > 0:
        if sweep["kind"] == "SWEEP_LOW":
            reclaim = (cl - extreme) / pierce
        else:
            reclaim = (extreme - cl) / pierce
        q += 0.25 * max(0.0, min(1.0, reclaim))
    # 3) significance: another confirmed swing within 0.25 ATR of the level
    lvl = float(sweep.get("level", 0.0))
    pool = lows if sweep["kind"] == "SWEEP_LOW" else highs
    if any(abs(float(other) - lvl) <= 0.25 * atr for _i, other in pool if float(other) != lvl):
        q += 0.25
    # 4) session timing
    if sess_q >= 1.0:
        q += 0.15  # killzone core
    elif sess_q >= 0.6:
        q += 0.07  # extended
    # 5) structure reclaim: swept level beyond the previous confirmed swing
    if sweep["kind"] == "SWEEP_LOW" and len(lows) >= 2 and lvl < float(lows[-2][1]):
        q += 0.10
    if sweep["kind"] == "SWEEP_HIGH" and len(highs) >= 2 and lvl > float(highs[-2][1]):
        q += 0.10
    return max(0.0, min(1.0, q))


def _disp_confirm(bars: list[Any], sweep: dict[str, Any], atr: float) -> bool:
    """SweepDisplacementConfirmed port (reference :20369, v3.18 [B3]): within
    InpSweepConfirmBars after the sweep, a body >= InpDispBodyATR*ATR candle in
    the trade direction closes beyond the swept level by >= 0.10 ATR. Kills
    poke-through-and-drift-back."""
    if atr <= MIN_ATR_PTS or not bars:
        return False
    lvl = float(sweep.get("level", 0.0))
    direction = -1 if sweep["kind"] == "SWEEP_HIGH" else 1
    window = bars[-SWEEP_CONFIRM_BARS:]
    for b in window:
        bo = float(getattr(b, "open", 0.0) or 0.0)
        bc = float(getattr(b, "close", 0.0) or 0.0)
        if bo <= 0 or bc <= 0:
            continue
        dir_ok = (bc > bo) if direction > 0 else (bc < bo)
        if not dir_ok:
            continue
        body = abs(bc - bo)
        if body < DISP_BODY_ATR * atr:
            continue
        if direction > 0 and bc > lvl + 0.10 * atr:
            return True
        if direction < 0 and bc < lvl - 0.10 * atr:
            return True
    return False


def detect_sweep(bars: list[Any], highs: list, lows: list, atr: float) -> dict[str, Any] | None:
    """Liquidity sweep: a bar pierces a confirmed swing level and closes back
    inside (SMC15_CheckPoolSweeps + InpSweepMaxDepthATR ceiling). Two admissible
    windows (reference candidate lifecycle): the latest closed bar, or the
    prior bar when a displacement confirm bar follows (SweepDisplacementConfirmed)."""
    if not bars or atr <= MIN_ATR_PTS:
        return None
    for i in (-1, -2):
        if len(bars) < abs(i):
            continue
        b = bars[i]
        hi = float(getattr(b, "high", 0.0) or 0.0)
        lo = float(getattr(b, "low", 0.0) or 0.0)
        cl = float(getattr(b, "close", 0.0) or 0.0)
        if hi <= 0 or lo <= 0 or cl <= 0:
            continue
        # Bearish sweep: pierces a swing high, closes back below it.
        for _idx, lvl in highs[-3:]:
            pierce = hi - lvl
            if SWEEP_MIN_DEPTH_ATR * atr < pierce <= SWEEP_MAX_DEPTH_ATR * atr and cl < lvl:
                sw = {
                    "kind": "SWEEP_HIGH",
                    "level": lvl,
                    "pierce": pierce,
                    "extreme": hi,
                    "close": cl,
                    "bar_index": i,
                }
                if i == -1 or _disp_confirm(bars, sw, atr):
                    return sw
        # Bullish sweep: pierces a swing low, closes back above it.
        for _idx, lvl in lows[-3:]:
            pierce = lvl - lo
            if SWEEP_MIN_DEPTH_ATR * atr < pierce <= SWEEP_MAX_DEPTH_ATR * atr and cl > lvl:
                sw = {
                    "kind": "SWEEP_LOW",
                    "level": lvl,
                    "pierce": pierce,
                    "extreme": lo,
                    "close": cl,
                    "bar_index": i,
                }
                if i == -1 or _disp_confirm(bars, sw, atr):
                    return sw
    return None


def premium_discount(entry: float, swing_high: float, swing_low: float) -> str:
    """SMC15_PDOf: equilibrium between the recent swing range."""
    if swing_high <= swing_low:
        return "UNKNOWN"
    mid = 0.5 * (swing_high + swing_low)
    return "PREMIUM" if entry > mid else "DISCOUNT"


class DeterministicSMCEngine:
    """Per-symbol deterministic strategy intelligence (stateful: dup TTL).

    One engine instance PER SYMBOL context (never shares state across
    instruments). Produces a Candidate or an explicit rejection record.
    """

    def __init__(self, symbol: str) -> None:
        self.symbol = symbol
        self._last_signal: dict[int, float] = {}

    def evaluate(
        self,
        bars: list[Any],
        tick: Any,
        broker_spec: Any | None = None,
        regime_state: Any | None = None,
    ) -> tuple[DeterministicCandidate | None, dict[str, Any]]:
        """Returns (candidate|None, decision_record). Always records a reason."""
        rec: dict[str, Any] = {
            "symbol": self.symbol,
            "strategy_id": "deterministic_smc_v1",
            "checked_at": time.time(),
            "reasons": [],
        }
        if len(bars) < 30:
            rec["reasons"].append("BLOCKED_BY_DATA:INSUFFICIENT_BARS")
            return None, rec

        point = float(getattr(broker_spec, "point", 0.0) or 0.0) or 0.00001
        bid = float(getattr(tick, "bid", 0.0) or 0.0)
        ask = float(getattr(tick, "ask", 0.0) or 0.0)
        if bid <= 0 or ask <= 0:
            rec["reasons"].append("BLOCKED_BY_DATA:NO_TICK_PRICE")
            return None, rec

        atr = _atr(bars)
        atr_pts = atr / point
        spread_pts = (ask - bid) / point
        sess_label, sess_q = session_label()
        rec["session"] = sess_label

        ok_spread, spread_cap = spread_ok(spread_pts, atr_pts)
        rec["spread_pts"] = round(spread_pts, 2)
        rec["spread_cap_pts"] = round(spread_cap, 2)
        if not ok_spread:
            rec["reasons"].append("BLOCKED_BY_POLICY:SPREAD_TOO_WIDE")
            return None, rec

        highs, lows = swing_points(bars)
        if not highs or not lows:
            rec["reasons"].append("BLOCKED_BY_DATA:NO_STRUCTURE")
            return None, rec

        sweep = detect_sweep(bars, highs, lows, atr)
        if sweep is None:
            rec["reasons"].append("NO_TRADE:NO_LIQUIDITY_SWEEP")
            return None, rec
        sweep["quality"] = sweep_quality(sweep, bars, highs, lows, atr, sess_q)
        if float(sweep.get("quality", 0.0)) < SWEEP_QUALITY_FLOOR:
            # reference: SweepQualityScore below InpSweepQualityFloor ->
            # no-track fail-safe (candidate is never admitted)
            rec["reasons"].append(
                f"NO_TRADE:SWEEP_QUALITY_BELOW_FLOOR:{sweep['quality']:.2f}<{SWEEP_QUALITY_FLOOR}"
            )
            return None, rec

        fvg = detect_fvg(bars)
        swing_high = highs[-1][1]
        swing_low = lows[-1][1]

        direction = -1 if sweep["kind"] == "SWEEP_HIGH" else 1
        entry = bid if direction > 0 else ask

        # Doctrine score (soft gates -> penalties, InpMaxScoreAdj=15 style).
        # Sweep term mirrors InpSweepQualityBoost*(2q-1) (15 pts at q=1).
        score = 40.0 + SWEEP_QUALITY_BOOST * (2.0 * float(sweep.get("quality", 0.0)) - 1.0)
        reasons = [f"SWEEP:{sweep['kind']}@{sweep['level']:.5f}"]
        if fvg is not None and (
            (direction > 0 and fvg["kind"] == "BULL") or (direction < 0 and fvg["kind"] == "BEAR")
        ):
            score += 15.0 * fvg["quality"]
            reasons.append(f"FVG:{fvg['kind']}:{fvg['quality']:.2f}")
        else:
            score -= 5.0  # strict-imbalance soft penalty (InpSMC15_StrictImbalance off)
        pd = premium_discount(entry, swing_high, swing_low)
        if (direction > 0 and pd == "DISCOUNT") or (direction < 0 and pd == "PREMIUM"):
            score += 10.0  # value side (InpSMC15_UsePD)
            reasons.append(f"PD_OK:{pd}")
        else:
            score -= 8.0
            reasons.append(f"PD_AGAINST:{pd}")
        score += 10.0 * sess_q
        reasons.append(f"SESSION:{sess_label}:{sess_q:.1f}")
        if regime_state is not None:
            rec["regime"] = str(getattr(getattr(regime_state, "regime_type", None), "value", ""))

        # Stops: beyond the sweep level + ATR floor + spread floor
        # (InpSLFloorATRMult / InpSLFloorSpreadXV79).
        if direction > 0:
            raw_sl = sweep["level"] - 0.1 * atr
        else:
            raw_sl = sweep["level"] + 0.1 * atr
        sl_dist = abs(entry - raw_sl)
        sl_dist = max(sl_dist, SL_FLOOR_ATR_MULT * atr, SL_FLOOR_SPREAD_X * (ask - bid))
        stop = entry - sl_dist if direction > 0 else entry + sl_dist

        # TP2 = liquidity target: the opposing swing (SMC15_NearestOpposingPool).
        target = swing_high if direction > 0 else swing_low
        reward = abs(target - entry)
        rr = reward / sl_dist if sl_dist > 0 else 0.0
        if rr < MIN_RR:
            rec["reasons"].append(f"BLOCKED_BY_POLICY:RR_BELOW_MIN:{rr:.2f}<{MIN_RR}")
            return None, rec
        tp1 = entry + direction * sl_dist  # 1R partial (InpUsePartialTP)
        tp2 = entry + direction * max(reward, MIN_RR * sl_dist)

        # Duplicate-signal prevention (per symbol+direction TTL).
        now = time.time()
        last = self._last_signal.get(direction, 0.0)
        if now - last < DUP_TTL_SEC:
            rec["reasons"].append("NO_TRADE:DUPLICATE_SIGNAL_TTL")
            return None, rec

        confidence = max(0.05, min(0.95, score / 100.0))
        self._last_signal[direction] = now
        rec["reasons"].extend(reasons)
        rec["rr"] = round(rr, 3)
        rec["score"] = round(score, 2)
        cand = DeterministicCandidate(
            symbol=self.symbol,
            direction=direction,
            entry=entry,
            stop_loss=stop,
            take_profit_1=tp1,
            take_profit_2=tp2,
            confidence=confidence,
            reasons=list(reasons),
            evidence={
                "sweep": sweep,
                "fvg": fvg,
                "premium_discount": pd,
                "atr": atr,
                "rr": round(rr, 3),
                "score": round(score, 2),
            },
            session=sess_label,
            spread_pts=spread_pts,
            regime=str(getattr(getattr(regime_state, "regime_type", None), "value", "")),
            expires_at=now + DUP_TTL_SEC,
        )
        return cand, rec


def math_check() -> bool:
    return math.isfinite(MIN_RR)
