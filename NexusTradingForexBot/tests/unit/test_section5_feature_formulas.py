"""SECTION 05 — feature/indicator formula and contract pins.

One pin per formula contract that the S05 audit registered
(docs/audit/section5/defects_and_repairs.md):

  S5-1  SL/TP quantize to the CONTRACT digits; gold semantics byte-identical
        with and without a BrokerSpec; FX spread flows at full precision and
        the spread gates are non-vacuous on FX.
  S5-2  Feature-engine unit floors scale with the instrument point (gold
        keeps 0.20/0.01/1.50 exactly); the policy ATR floor is point-scaled.
  S5-3  EntryDecision.risk_fraction is mandate-strict 0.25%.
  S5-4  Hunter stop distances are PRICE distances (ratio * ATR), never the
        raw stop-hunt ratio.
  S5-5  feat_39 == -feat_38 exactly (declared redundancy).
  S5-6  cross_asset_z_score is the univariate self z-score its formula
        computes (19 closes + live mid).
  S5-7  feat_ob_valid_bos is trinary (0 / 0.5 / 1) and documents so.
  S5-9  Every registry entry satisfies tp_mult/stop_mult >= rr_floor.
  S5-12 Sweep detector tie-breaks are deterministic (mixed-sign -> BUY).

The pins intentionally freeze CURRENT behavior: the S05 repairs deliberately
kept gold/legacy semantics byte-identical, so these assertions hold both for
the legacy constants and for the instrument-aware path.
"""

from __future__ import annotations

import math
import sys
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
import torch

sys.path.insert(0, "tests/unit")

from test_policy import _make_feature_vector, _make_tick


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def _fx_spec():
    from nexus_scalp.application.live.symbol_context import BrokerSpec

    return BrokerSpec(point=0.00001, digits=5, source="BROKER")


def _gold_spec():
    from nexus_scalp.application.live.symbol_context import BrokerSpec

    return BrokerSpec(point=0.01, digits=2, source="BROKER")


def _run_policy(spec, *, bid, ask, atr_m1, dist=2.0, min_rr=2.0):
    from nexus_scalp.signals.policy import SignalPolicy

    policy = SignalPolicy()
    policy.min_allowed_rr = min_rr
    fv = _make_feature_vector().model_copy(
        update={
            "atr_m1": atr_m1,
            "dist_to_swing_low_20": dist,
            "dist_to_swing_high_20": dist,
        }
    )
    tick = _make_tick().model_copy(update={"bid": bid, "ask": ask})
    probs = torch.tensor([[0.05, 0.95, 0.00, 0.0]])
    return policy.evaluate_probabilities(
        probabilities=probs,
        current_tick=tick,
        feature_vector=fv,
        broker_spec=spec,
    )


# --------------------------------------------------------------------------
# S5-1: price law follows the contract
# --------------------------------------------------------------------------
def test_sl_tp_quantized_to_contract_digits():
    """SL/TP quantize to spec digits; 5-digit quotes survive (not 2-dp)."""
    # FX contract: structural levels in the fixture shape (kijun/span_b at
    # 2000 exceed the 1.10 entry and fall out of the candidate lists, the
    # swing reconstruction becomes the structural level).
    p = _run_policy(
        _fx_spec(),
        bid=1.10000,
        ask=1.10005,
        atr_m1=0.0012,
        dist=3.0,
    )
    assert p.stop_loss == round(p.stop_loss, 5), "SL must quantize to 5dp"
    assert p.stop_loss != round(p.stop_loss, 2), "SL must not collapse to 2dp"
    assert p.take_profit == round(p.take_profit, 5), "TP must quantize to 5dp"

    # Gold contract: 2-dp quantization.
    g = _run_policy(_gold_spec(), bid=2000.0, ask=2000.2, atr_m1=2.0)
    assert g.stop_loss == round(g.stop_loss, 2)
    assert g.take_profit == round(g.take_profit, 2)


def test_gold_legacy_path_byte_identical():
    """No-spec (legacy) and gold-spec paths agree exactly on the price law."""
    legacy = _run_policy(None, bid=2000.0, ask=2000.2, atr_m1=2.0)
    gold = _run_policy(_gold_spec(), bid=2000.0, ask=2000.2, atr_m1=2.0)
    assert legacy.stop_loss == gold.stop_loss
    assert legacy.take_profit == gold.take_profit
    assert legacy.proposed_entry == gold.proposed_entry
    assert legacy.risk_reward_ratio == gold.risk_reward_ratio


def test_fx_spread_gate_nonvacuous():
    """Full-precision spread reaches the gates: a wide FX spread BLOCKS.

    Pre-S5-1 the spread was recorded round(ask-bid, 2) == 0.00 on FX and the
    spread_atr gate could never fire. The block below is the non-vacuity pin.
    """
    p = _run_policy(
        _fx_spec(),
        bid=1.10000,
        ask=1.10400,  # 40 pips spread vs 12 pips ATR
        atr_m1=0.0007,
        dist=3.0,
    )
    assert p.action.value == "NO_TRADE"
    assert "SPREAD_ATR_RATIO" in p.reason_code
    # The risk_checks record keeps micro-precision (FX spread survives).
    assert float(p.risk_checks["spread_usd"]) == pytest.approx(0.004, abs=1e-9)


def test_policy_atr_floor_point_scaled():
    """Policy `max(atr, floor)` uses 50*point under a BrokerSpec (S5-2).

    With a 5-digit FX spec and a 1e-6 ATR the effective ATR must be the
    50-point floor (0.0005), visible through the swing-reconstructed stop.
    """
    p = _run_policy(
        _fx_spec(),
        bid=1.10000,
        ask=1.10005,
        atr_m1=1e-6,  # far below 50*point = 0.0005
        dist=20.0,  # swing reconstruction dominates the structural level
    )
    # kijun/span_b default to 2000 in the fixture and are filtered out
    # (> entry), so SL = entry - dist*atr_eff - 1.5*atr_eff with the floored
    # atr_eff = 0.0005: 1.10005 - 20*0.0005 - 1.5*0.0005 = 1.08930.
    assert p.stop_loss == pytest.approx(1.08930, abs=5e-6)


# --------------------------------------------------------------------------
# S5-2: feature-engine unit floors scale with the point
# --------------------------------------------------------------------------
def test_feature_engine_floors_point_scaled():
    from nexus_scalp.features.scalp_features import ScalpFeatureEngine

    eng = ScalpFeatureEngine(symbol="EURUSD")
    # Legacy constants when unset (gold byte-identical).
    assert eng._min_atr_floor == 0.20
    assert eng._min_range_floor == 0.01
    assert eng._atr_fallback == 1.50

    eng.set_price_point(0.00001)
    assert eng._min_atr_floor == pytest.approx(0.0002)  # 20 * point
    assert eng._min_range_floor == pytest.approx(0.00001)  # 1 * point
    assert eng._atr_fallback == pytest.approx(0.0015)  # 150 * point

    eng.set_price_point(None)  # clears back to legacy constants
    assert eng._min_atr_floor == 0.20


def test_tensor_normalization_uses_price_point():
    """to_tensor_input normalizes feat_8 with the point-scaled ATR floor."""
    fv = _make_feature_vector().model_copy(
        update={
            "atr_m1": 1e-9,
            "live_tick_displacement": 0.0004,
            "price_point": 0.00001,
        }
    )
    t = fv.to_tensor_input()
    # floor = 20*point = 0.0002 -> feat_8 = 0.0004/0.0002 = 2.0 (unclamped)
    assert float(t[8]) == pytest.approx(2.0)

    fv_legacy = _make_feature_vector().model_copy(
        update={"atr_m1": 1e-9, "live_tick_displacement": 0.0004}
    )
    t2 = fv_legacy.to_tensor_input()
    # legacy floor 0.20 -> feat_8 = 0.0004/0.20 = 0.002
    assert float(t2[8]) == pytest.approx(0.002)


# --------------------------------------------------------------------------
# S5-3 / S5-4: sample-side constants and stop-distance units
# --------------------------------------------------------------------------
def test_entrydecision_risk_fraction_is_mandate_strict():
    from nexus_scalp.model_generation.setup_detector import SetupDetection
    from nexus_scalp.model_generation.strategy_factory import EntryDecision

    setup = SetupDetection(
        setup_id="t",
        setup_type="LIQUIDITY_SWEEP",
        quality=1.0,
        factors={"direction": 1.0},
        filters={},
        compatible_strategies=["hunter_sweep_v1"],
    )
    dec = EntryDecision(strategy_id="hunter_sweep_v1", setup=setup, decision="NO_GO")
    assert dec.risk_fraction == 0.0025  # mandate: 0.25% per trade (S5-3)


def test_hunter_stop_distance_is_price_units():
    """stop_hunt_depth_atr is a RATIO: stop_dist must be ratio * ATR (S5-4)."""
    from nexus_scalp.model_generation.setup_detector import SetupDetection
    from nexus_scalp.model_generation.strategy_factory import StrategyFactory

    setup = SetupDetection(
        setup_id="t1",
        setup_type="LIQUIDITY_SWEEP",
        quality=1.0,
        factors={"direction": 1.0, "stop_hunt_depth_atr": 1.5},
        filters={},
        compatible_strategies=["hunter_sweep_v1"],
    )
    dec = StrategyFactory().evaluate(
        setup, {"atr_m1": 2.0, "regime": "TRENDING"}, strategy_id="hunter_sweep_v1"
    )
    assert dec.decision == "GO", dec.reasons
    assert dec.stop_distance == pytest.approx(1.5 * 2.0)  # 3.0, NOT 1.5
    assert dec.tp_distance == pytest.approx(3.0 * (2.0 / 0.9), abs=1e-3)


# --------------------------------------------------------------------------
# S5-5 / S5-6 / S5-7: feature contracts
# --------------------------------------------------------------------------
def test_feature_names_contract_frozen():
    from nexus_scalp.features.scalp_features import (
        FEATURE_NAMES,
        NUM_FEATURES,
    )
    from nexus_scalp.features.schema import active_dimension

    assert NUM_FEATURES == 50
    assert NUM_FEATURES == active_dimension()
    assert FEATURE_NAMES[38] == "norm_dist_to_tenkan"
    assert FEATURE_NAMES[39] == "norm_dist_to_kijun"


def test_feat38_feat39_exact_negation():
    """S5-5: declared redundancy — feat_39 == -feat_38 exactly."""
    fv = _make_feature_vector().model_copy(
        update={"tenkan_sen": 2001.5, "kijun_sen": 1999.0, "atr_m1": 2.0}
    )
    t = fv.to_tensor_input()
    assert float(t[39]) == -float(t[38])
    assert float(t[38]) != 0.0  # non-trivial value for this fixture


def test_cross_asset_z_score_is_univariate_self_zscore():
    """S5-6: formula pin — (mid - mean(closes[-19:]+mid)) / (std + 1e-8)."""
    from nexus_scalp.features.scalp_features import ScalpFeatureEngine
    from nexus_scalp.market_data.bar_aggregator import BarData

    t0 = datetime(2026, 1, 5, 10, 0, tzinfo=UTC)
    closes = [2000.0 + 0.37 * np.sin(i * 0.7) + 0.01 * i for i in range(60)]
    bars = [
        BarData(
            symbol="XAUUSD",
            timeframe="M1",
            timestamp=t0 + timedelta(minutes=i),
            open=closes[i],
            high=closes[i] + 0.1,
            low=closes[i] - 0.1,
            close=closes[i],
            tick_volume=120,
            is_complete=True,
        )
        for i in range(60)
    ]
    mid = closes[-1] + 0.05
    from nexus_scalp.domain.models import TickData

    tick = TickData(
        symbol="XAUUSD",
        timestamp=t0 + timedelta(minutes=60),
        bid=mid - 0.05,
        ask=mid + 0.05,
        volume=1.0,
    )
    eng = ScalpFeatureEngine(symbol="XAUUSD")
    fv = eng.compute_from_bars(bars, tick)

    window = np.append(np.asarray(closes[-19:], dtype=float), mid)
    expected = float((mid - np.mean(window)) / (np.std(window) + 1e-8))
    assert fv.cross_asset_z_score == pytest.approx(expected, rel=1e-9)


def test_feat_ob_valid_bos_trinary_contract():
    """S5-7: the field documents its trinary domain and the tensor stays in it."""
    from nexus_scalp.features.scalp_features import FeatureVector

    desc = FeatureVector.model_fields["feat_ob_valid_bos"].description or ""
    assert "TRINARY" in desc and "0.5" in desc

    # Domain pin over the computed path (fixture smoke: values must land in
    # {0.0, 0.5, 1.0} whatever the market shape).
    fv = _make_feature_vector()
    t = fv.to_tensor_input()
    assert float(t[46]) in (0.0, 0.5, 1.0)


# --------------------------------------------------------------------------
# S5-9: registry static RR contract
# --------------------------------------------------------------------------
def test_registry_rr_floor_holds_statically():
    """tp_mult/stop_mult >= rr_floor for EVERY hunter entry (S5-9)."""
    from nexus_scalp.model_generation.strategy_factory import HUNTER_STRATEGIES

    assert HUNTER_STRATEGIES, "registry must not be empty"
    for sid, st in HUNTER_STRATEGIES.items():
        implied_rr = st.atr_tp_mult / st.atr_stop_mult
        assert implied_rr >= st.rr_floor, (
            f"{sid}: tp/stop={implied_rr:.3f} < rr_floor={st.rr_floor}"
        )
        assert st.rr_floor >= 1.0, f"{sid}: rr_floor below 1.0"
        assert st.atr_tp_mult > 0 and st.atr_stop_mult > 0


# --------------------------------------------------------------------------
# C3 edges: missing features / non-finite inputs / cold start
# --------------------------------------------------------------------------
def test_validate_and_fallback_missing_atr_point_scaled():
    """NaN ATR recovers with the point-scaled fallback (S5-2), legacy 1.50."""
    import math

    from nexus_scalp.features.scalp_features import ScalpFeatureEngine

    eng = ScalpFeatureEngine(symbol="XAUUSD")
    fv = _make_feature_vector().model_copy(update={"atr_m1": math.nan})
    out = eng.validate_and_fallback(fv, [], _make_tick())
    assert out.atr_m1 == 1.50  # legacy constant when no point is set

    eng.set_price_point(0.00001)
    out2 = eng.validate_and_fallback(fv, [], _make_tick())
    assert out2.atr_m1 == pytest.approx(0.0015)  # 150 * point


def test_to_tensor_input_sanitizes_nonfinite_to_zero():
    fv = _make_feature_vector().model_copy(update={"norm_rsi": float("nan")})
    t = fv.to_tensor_input()
    assert math.isfinite(float(t[34]))
    assert float(t[34]) == 0.0  # sanitize->0 contract


def test_cold_start_deterministic_under_55_bars():
    """<55 bars -> cold-start vector: zeros + the point-scaled ATR fallback."""
    from nexus_scalp.features.scalp_features import ScalpFeatureEngine
    from nexus_scalp.market_data.bar_aggregator import BarData

    t0 = datetime(2026, 1, 5, 10, 0, tzinfo=UTC)
    bars = [
        BarData(symbol="XAUUSD", timeframe="M1", timestamp=t0 + timedelta(minutes=i),
                open=2000.0, high=2001.0, low=1999.0, close=2000.0,
                tick_volume=10, is_complete=True)
        for i in range(10)
    ]
    tick = _make_tick()
    eng = ScalpFeatureEngine(symbol="XAUUSD")
    fv1 = eng.compute_from_bars(bars, tick)
    fv2 = eng.compute_from_bars(bars, tick)
    assert fv1.atr_m1 == 1.50  # legacy fallback
    assert fv1.to_tensor_input() == fv2.to_tensor_input(), "cold start not deterministic"

    eng.set_price_point(0.00001)
    fv3 = eng.compute_from_bars(bars, tick)
    assert fv3.atr_m1 == pytest.approx(0.0015)  # 150 * point


# --------------------------------------------------------------------------
# S5-12: sweep detector tie-breaks are deterministic and declared
# --------------------------------------------------------------------------
def test_sweep_detector_mixed_sign_tiebreaks_to_buy():
    from nexus_scalp.model_generation.setup_detector import SetupDetector

    det = SetupDetector(min_quality=0.55)
    ts = datetime(2026, 1, 5, 14, 30, tzinfo=UTC)
    mixed = {
        "feat_ob_liquidity_swept": 1.0,
        "liquidity_sweep_signal": -1.0,
        "stop_hunt_depth": 2.0,
        "atr_m1": 1.0,
    }
    s = det._detect_liquidity_sweep(mixed, ts)
    assert s is not None
    assert s.factors["direction"] == 1.0, "mixed-sign must resolve to BUY (declared)"

    bearish = dict(mixed, feat_ob_liquidity_swept=-1.0, liquidity_sweep_signal=-1.0)
    s2 = det._detect_liquidity_sweep(bearish, ts)
    assert s2 is not None
    assert s2.factors["direction"] == -1.0, "strictly bearish resolves to SELL"

    ny_mixed = dict(mixed, session_ny=1.0)
    s3 = det._detect_ny_open_sweep(ny_mixed, ts)
    assert s3 is not None
    assert s3.factors["direction"] == 1.0, "NY-open zero/positive flag -> BUY"
