"""SECTION 05 — Circle 2: multi-asset feature-to-decision trace.

Runs the SAME deterministic synthetic market shape through three contract
specifications (gold XAUUSD 2-digit, FX EURUSD 5-digit, crypto BTCUSD
2-digit) and prints the feature-to-decision chain: computed features -> policy
gates -> quantized SL/TP -> decision reason. Cross-symbol isolation and the
wide-spread FX gate are asserted inline.

Evidence scope (mandate honesty): the market series here are DETERMINISTIC
SYNTHETIC fixtures generated from fixed formulas — they verify formulas,
units, quantization and gate wiring across contract specs. They are NOT real
broker ticks and prove nothing about external connectivity or performance.
Train/serve parity on real corpora is pinned separately by
tests/unit/test_70d_parity_task3 (dataset == live == replay, schema hash).

Usage:  PYTHONPATH=src python docs/audit/section5/circle2_trace.py
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
import torch

from nexus_scalp.application.live.symbol_context import BrokerSpec
from nexus_scalp.domain.models import TickData
from nexus_scalp.features.scalp_features import ScalpFeatureEngine
from nexus_scalp.market_data.bar_aggregator import BarData
from nexus_scalp.signals.policy import SignalPolicy

SYNTHETIC = "SYNTHETIC-FIXTURE"


def make_series(base: float, scale: float, n: int = 60) -> list[float]:
    """Deterministic fixture series — no RNG, no external data."""
    return [base + scale * (np.sin(i * 0.37) + 0.02 * i) for i in range(n)]


def make_bars(symbol: str, closes: list[float], t0: datetime) -> list[BarData]:
    return [
        BarData(
            symbol=symbol,
            timeframe="M1",
            timestamp=t0 + timedelta(minutes=i),
            open=closes[i],
            high=closes[i] + abs(closes[i]) * 2e-4,
            low=closes[i] - abs(closes[i]) * 2e-4,
            close=closes[i],
            tick_volume=100 + (i % 7),
            is_complete=True,
        )
        for i in range(len(closes))
    ]


def compute_features(symbol: str, spec: BrokerSpec | None, base: float, scale: float,
                     spread: float):
    t0 = datetime(2026, 1, 5, 10, 0, tzinfo=UTC)
    closes = make_series(base, scale)
    bars = make_bars(symbol, closes, t0)
    mid = closes[-1] + scale * 0.05
    tick = TickData(
        symbol=symbol,
        timestamp=t0 + timedelta(minutes=len(closes)),
        bid=mid - spread / 2.0,
        ask=mid + spread / 2.0,
        volume=1.0,
    )
    eng = ScalpFeatureEngine(symbol=symbol)
    if spec is not None:
        eng.set_price_point(spec.point)  # mirrors live_engine._ctx_for (S5-2)
    fv = eng.compute_from_bars(bars, tick)
    return eng, fv, tick


def decide(fv, tick, spec: BrokerSpec | None, atr_hint: float):
    # Operator universe for the fixture (live boot uses govern_universe to
    # inject the broker-resolved catalogue — this trace pins three symbols).
    policy = SignalPolicy(enabled_symbols=["XAUUSD", "EURUSD", "BTCUSD"])
    policy.min_allowed_rr = 2.0
    fv2 = fv.model_copy(update={
        "atr_m1": atr_hint,
        "dist_to_swing_low_20": 3.0,
        "dist_to_swing_high_20": 3.0,
    })
    probs = torch.tensor([[0.05, 0.95, 0.00, 0.0]])
    return policy.evaluate_probabilities(
        probabilities=probs, current_tick=tick, feature_vector=fv2,
        broker_spec=spec,  # mirrors tick_pipeline (S5-1)
    )


def trace_asset(name: str, symbol: str, spec: BrokerSpec, base: float, scale: float,
                spread: float, atr_hint: float) -> dict:
    eng, fv, tick = compute_features(symbol, spec, base, scale, spread)
    p = decide(fv, tick, spec, atr_hint)
    t = fv.to_tensor_input()
    print(f"\n=== {name} ({symbol}) [{SYNTHETIC}] point={spec.point} digits={spec.digits} ===")
    print(f"  features: atr_m1={fv.atr_m1:.6g} feat_8={float(t[8]):.4f} "
          f"feat_38={float(t[38]):+.6f} feat_39={float(t[39]):+.6f} "
          f"z37={float(t[37]):+.4f} ob_bos46={float(t[46])}")
    print(f"  floors  : min_atr={eng._min_atr_floor:.6g} min_range={eng._min_range_floor:.6g} "
          f"atr_fb={eng._atr_fallback:.6g}")
    print(f"  spread  : raw={tick.ask - tick.bid:.6g} record={p.risk_checks.get('spread_usd')}")
    print(f"  decision: action={p.action.value} entry={p.proposed_entry} "
          f"sl={p.stop_loss} tp={p.take_profit} rr={p.risk_reward_ratio}")
    print(f"  reason  : {p.reason_code[:110]}")

    # Invariants (fail loud — this is a verification artifact, not a demo)
    assert float(t[39]) == -float(t[38]), "S5-5 negation broken"
    sl, tp = p.stop_loss, p.take_profit
    assert sl == round(sl, spec.digits), f"SL not {spec.digits}-dp quantized: {sl}"
    assert tp == round(tp, spec.digits), f"TP not {spec.digits}-dp quantized: {tp}"
    assert fv.price_point == spec.point, "price_point not carried onto the vector"
    return {"fv": fv, "tensor": t, "proposal": p, "tick": tick, "eng": eng}


def main() -> int:
    print("SECTION 05 — Circle 2 trace (deterministic synthetic fixtures).")
    print("NOT real market data — formula/units/gate wiring verification only.")

    # 1) GOLD: spec path. Repair contract: gold semantics unchanged.
    gold = trace_asset(
        "GOLD", "XAUUSD", BrokerSpec(point=0.01, digits=2, source="BROKER"),
        base=2000.0, scale=1.2, spread=0.20, atr_hint=2.0,
    )

    # 2) GOLD LEGACY TWIN: no spec -> legacy constants -> must agree exactly.
    eng_l, fv_l, tick_l = compute_features("XAUUSD", None, 2000.0, 1.2, 0.20)
    p_l = decide(fv_l, tick_l, None, 2.0)
    assert eng_l._min_atr_floor == 0.20 and eng_l._min_range_floor == 0.01
    assert p_l.stop_loss == gold["proposal"].stop_loss, "legacy twin diverged (SL)"
    assert p_l.take_profit == gold["proposal"].take_profit, "legacy twin diverged (TP)"
    assert float(fv_l.to_tensor_input()[8]) == float(gold["tensor"][8]), "feat_8 diverged"
    print("\n=== GOLD LEGACY TWIN (no spec): byte-identical to spec path — OK")

    # 3) FX 5-DIGIT: point-scaled floors + 5-dp quantization + gate wiring.
    fx = trace_asset(
        "FX", "EURUSD", BrokerSpec(point=0.00001, digits=5, source="BROKER"),
        base=1.10, scale=0.0012, spread=0.00005, atr_hint=0.0012,
    )

    # 4) CRYPTO: BTCUSD contract (2-digit, point 0.01).
    btc = trace_asset(
        "CRYPTO", "BTCUSD", BrokerSpec(point=0.01, digits=2, source="BROKER"),
        base=42000.0, scale=25.0, spread=6.0, atr_hint=30.0,
    )

    # 5) CROSS-SYMBOL ISOLATION: gold and FX engines share no state.
    t_gold, t_fx = gold["tensor"], fx["tensor"]
    assert gold["fv"].symbol == "XAUUSD" and fx["fv"].symbol == "EURUSD"
    assert not np.allclose(np.asarray(t_gold, dtype=float), np.asarray(t_fx, dtype=float)), (
        "vectors suspiciously equal"
    )
    print("\n=== CROSS-SYMBOL: gold/FX feature vectors independent — OK")

    # 6) FX WIDE SPREAD: the spread/ATR gate must BLOCK (non-vacuous on FX).
    eng_w, fv_w, tick_w = compute_features(
        "EURUSD", BrokerSpec(point=0.00001, digits=5, source="BROKER"),
        1.10, 0.0012, 0.004,  # 40-pip spread vs ~12-pip ATR
    )
    # HTF factors up so the gate ladder reaches the SPREAD gate (the same
    # fixture shape the unit pin test_section5_feature_formulas uses).
    fv_w2 = fv_w.model_copy(update={
        "htf_h4_trend": 1.0, "htf_h1_momentum": 1.0,
        "htf_m30_structure": 1.0, "htf_m15_confirmation": 1.0,
        "trend_strength": 1.0,
    })
    p_w = decide(fv_w2, tick_w, BrokerSpec(point=0.00001, digits=5, source="BROKER"), 0.0012)
    assert "SPREAD_" in p_w.reason_code, (
        f"spread gates vacuous on FX: {p_w.reason_code}"
    )
    print(f"=== FX WIDE SPREAD: blocked by {p_w.reason_code[:60]} — OK")

    # 7) UNIT-FLOOR DEMONSTRATION (S5-2): identical tiny-ATR input under the
    # FX point vs the legacy gold constant.
    _, fv_s, tick_s = compute_features(
        "EURUSD", BrokerSpec(point=0.00001, digits=5, source="BROKER"), 1.10, 0.0012, 0.00005
    )
    fv_scaled = fv_s.model_copy(update={"atr_m1": 1e-6, "price_point": 0.00001,
                                        "live_tick_displacement": 0.0004})
    fv_legacy = fv_s.model_copy(update={"atr_m1": 1e-6, "price_point": 0.0,
                                        "live_tick_displacement": 0.0004})
    v_s = float(fv_scaled.to_tensor_input()[8])
    v_l = float(fv_legacy.to_tensor_input()[8])
    print(f"=== S5-2 FLOOR TRACE: feat_8 scaled={v_s:.4f} (20pt floor) vs "
          f"legacy={v_l:.6f} (0.20 constant) — declared divergence on FX")
    assert abs(v_s - v_l) > 0.1, "floor scaling had no effect"

    print("\nALL CIRCLE-2 INVARIANTS HELD")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
