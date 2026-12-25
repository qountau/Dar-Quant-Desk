"""SECTION 07 — signal generation / policy / decision pipeline pins.

One pin per S07 defect repair (docs/audit/section7/defects_and_repairs.md):

  S7-1  The policy symbol gate is fold-aware (case + broker suffix + alias),
        matching the model-symbol gate beside it — a broker spelling can no
        longer lose its compatible model signal to exact-string membership.
  S7-2  det-SMC proposals carry their evidence snapshot (the old post-hoc
        assignment on the frozen model always raised and was swallowed).
  S7-3  The signal schema carries the mandated identity/context fields
        (asset class, strategy/version, timeframe, expiry, supporting
        features), populated with real producer values only.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
import torch

from nexus_scalp.domain.enums import ActionType
from nexus_scalp.domain.models import TickData, TradeProposal
from nexus_scalp.features.scalp_features import FeatureVector
from nexus_scalp.signals.policy import POLICY_STRATEGY_VERSION, SignalPolicy


class _MockOrderManager:
    def __init__(self, live_tickets=None):
        self.live_tickets = live_tickets or []

    def get_active_live_tickets(self):
        return self.live_tickets


def _make_tick(symbol: str = "XAUUSD") -> TickData:
    return TickData(
        symbol=symbol, timestamp=datetime.now(UTC), bid=2000.0, ask=2000.2, volume=1.0
    )


def _make_feature_vector(symbol: str = "XAUUSD") -> FeatureVector:
    return FeatureVector(
        symbol=symbol,
        timestamp_utc=datetime.now(UTC).isoformat(),
        live_tick_displacement=0.5,
        log_return_m1=0.0,
        atr_m1=2.00,
        upper_wick_ratio=0.1,
        lower_wick_ratio=0.1,
        body_to_range_ratio=0.8,
        is_doji=False,
        is_hammer_pinbar=False,
        is_shooting_star=False,
        is_engulfing_bullish=False,
        is_engulfing_bearish=False,
        close_location_value=0.5,
        consecutive_momentum_count=1.0,
        dist_to_swing_high_20=2.0,
        dist_to_swing_low_20=2.0,
        price_compression_flag_ratio=1.0,
        is_at_extreme_high=False,
        is_at_extreme_low=False,
        stop_hunt_depth=0.0,
        session_tokyo=True,
        session_london=False,
        session_ny=False,
        session_overlap_london_ny=False,
        lag_1_log_return=0.0,
        lag_2_log_return=0.0,
        lag_3_log_return=0.0,
        lag_1_atr_ratio=1.0,
        lag_1_volume_z=0.0,
        lag_1_clv=0.0,
        fvg_bullish_active=False,
        fvg_bearish_active=False,
        order_block_type=0,
        liquidity_sweep_signal=0,
        choch_bullish=False,
        choch_bearish=False,
        broke_previous_high=False,
        broke_previous_low=False,
        rapid_reversal_spike=False,
        rapid_reversal_spike_val=0.0,
        tenkan_sen=2000.0,
        kijun_sen=2000.0,
        senkou_span_a=2000.0,
        senkou_span_b=2000.0,
        tk_cross_signal=0,
        is_above_kumo=True,
        is_below_kumo=False,
        rsi_14=50.0,
        dist_to_ema_21=1.0,
        dist_to_ema_50=1.0,
        cross_asset_z_score=0.0,
        htf_h4_trend=1.0,
        htf_h1_momentum=1.0,
        htf_m30_structure=1.0,
        htf_m15_confirmation=1.0,
        support_zone_dist=5.0,
        resistance_zone_dist=5.0,
        trend_strength=1.0,
        consolidation_ratio=1.0,
        htf_h1_atr_ratio=1.0,
        htf_h4_atr_ratio=1.0,
    )


# --------------------------------------------------------------------------
# S7-1: fold-aware symbol gate
# --------------------------------------------------------------------------
def test_symbol_gate_folds_broker_suffix_and_case():
    """An admitted instrument's broker spelling must reach the candidate path
    exactly like its canonical name (the model-symbol gate folds too — the
    old exact membership silently lost compatible model signals)."""
    policy = SignalPolicy(enabled_symbols=["XAUUSD"])
    for spelling in ("XAUUSD", "XAUUSDm", "xauusd"):
        tick = _make_tick(symbol=spelling)
        proposal = policy.evaluate_probabilities(
            probabilities=torch.tensor([[0.01, 0.98, 0.01, 0.0]]),
            current_tick=tick,
            feature_vector=_make_feature_vector(symbol=spelling),
            order_manager=_MockOrderManager(),
        )
        assert proposal.reason_code != "SYMBOL_NOT_ENABLED", spelling
        assert proposal.decision_stage != "SYMBOL_WHITELIST_GATE", spelling


def test_symbol_gate_still_rejects_foreign_instrument():
    """Fail-safe semantics preserved: a genuinely foreign instrument is
    SYMBOL_NOT_ENABLED with the exact pinned vocabulary."""
    policy = SignalPolicy(enabled_symbols=["XAUUSD"])
    tick = _make_tick(symbol="EURUSD")
    proposal = policy.evaluate_probabilities(
        probabilities=torch.tensor([[0.34, 0.33, 0.33, 0.0]]),
        current_tick=tick,
        feature_vector=_make_feature_vector(symbol="EURUSD"),
        order_manager=_MockOrderManager(),
    )
    assert proposal.action == ActionType.NO_TRADE
    assert proposal.reason_code == "SYMBOL_NOT_ENABLED"
    assert proposal.decision_stage == "SYMBOL_WHITELIST_GATE"
    assert proposal.blocked_by == "SYMBOL_WHITELIST"
    assert proposal.risk_checks["enabled_symbols"] == ["XAUUSD"]


def test_default_unresolved_policy_fail_safe_unchanged():
    policy = SignalPolicy()
    assert policy.enabled_symbols == ["XAUUSD"]


# --------------------------------------------------------------------------
# S7-2 / S7-3: det-SMC proposal identity + evidence (single construction site)
# --------------------------------------------------------------------------
def test_det_proposal_carries_identity_and_evidence():
    from nexus_scalp.signals.deterministic_smc import (
        ENGINE_VERSION,
        DeterministicCandidate,
        det_candidate_to_proposal,
    )

    cand = DeterministicCandidate(
        symbol="EURUSD",
        direction=1,
        entry=1.10,
        stop_loss=1.098,
        take_profit_1=1.103,
        take_profit_2=1.105,
        confidence=0.7,
        reasons=["SWEEP_LOW", "FVG_BULLISH"],
        evidence={"rr": 2.5, "sweep": "SWEEP_LOW"},
        session="LONDON",
        spread_pts=0.8,
        regime="TRENDING",
        expires_at=4102444800.0,  # 2100-01-01, far future
    )
    tick = _make_tick(symbol="EURUSD")
    proposal = det_candidate_to_proposal(cand, tick)

    assert proposal.action == ActionType.BUY
    assert proposal.reason_code == "DET_SMC_BUY"
    assert proposal.proposed_entry == 1.10
    assert proposal.stop_loss == 1.098
    assert proposal.take_profit == 1.105
    assert proposal.risk_reward_ratio == 2.5
    # S7-2: the evidence lands on the proposal (was a dead assignment).
    assert proposal.det_evidence == cand.snapshot()
    assert proposal.det_evidence["reasons"] == ["SWEEP_LOW", "FVG_BULLISH"]
    # S7-3: identity fields carry REAL producer values.
    assert proposal.strategy_id == "deterministic_smc_v1"
    assert proposal.strategy_version == ENGINE_VERSION
    assert proposal.timeframe == "M1"
    assert proposal.asset_class == "forex"
    assert proposal.expires_at == datetime(2100, 1, 1, tzinfo=UTC)
    assert proposal.supporting_features["session"] == "LONDON"
    assert proposal.supporting_features["regime"] == "TRENDING"

    sell = det_candidate_to_proposal(
        DeterministicCandidate(
            symbol="XAUUSDm",
            direction=-1,
            entry=2000.2,
            stop_loss=2003.0,
            take_profit_1=1995.0,
            take_profit_2=1990.0,
            confidence=0.6,
            evidence={"rr": 1.8},
        ),
        tick,
    )
    assert sell.action == ActionType.SELL
    assert sell.reason_code == "DET_SMC_SELL"
    assert sell.asset_class == "gold", "taxonomy folds broker spelling"
    assert sell.expires_at is None, "no TTL -> None, never a fake expiry"


# --------------------------------------------------------------------------
# S7-3: ML-path GO proposal identity + gate inputs
# --------------------------------------------------------------------------
def test_ml_go_proposal_carries_identity_and_gate_inputs():
    policy = SignalPolicy()
    policy.confidence_threshold = 0.10
    policy.algo_config.min_risk_reward_ratio = 0.10
    proposal = policy.evaluate_probabilities(
        probabilities=torch.tensor([[0.01, 0.98, 0.01, 0.0]]),
        current_tick=_make_tick(),
        feature_vector=_make_feature_vector(),
        order_manager=_MockOrderManager(),
    )
    assert proposal.action == ActionType.BUY_MARKET
    assert proposal.strategy_id == "scalp_ml_policy"
    assert proposal.strategy_version == POLICY_STRATEGY_VERSION
    assert proposal.timeframe == "M1"
    assert proposal.asset_class == "gold"
    sf = proposal.supporting_features
    assert sf is not None
    assert sf["atr"] == pytest.approx(2.0)  # the ATR the gates consumed
    assert sf["spread_usd"] == pytest.approx(0.2)  # ask-bid of the tick
    assert sf["tp_distance_usd"] is not None and sf["tp_distance_usd"] > 0.0
    assert sf["regime"] in ("TRENDING", "RANGING", "UNKNOWN")


# --------------------------------------------------------------------------
# S7-3: schema contract (additive, validated, honest defaults)
# --------------------------------------------------------------------------
def test_identity_fields_default_to_none_and_invariants_hold():
    # Defaults are None (= UNKNOWN), never a fabricated class/version.
    bare = TradeProposal(
        request_id="r1",
        symbol="XYZQ12",
        generated_at=datetime.now(UTC),
        action=ActionType.NO_TRADE,
        confidence=0.0,
        proposed_entry=1.0,
        stop_loss=0.99,
        take_profit=1.01,
        risk_reward_ratio=1.0,
    )
    assert bare.asset_class is None
    assert bare.strategy_id is None
    assert bare.strategy_version is None
    assert bare.timeframe is None
    assert bare.expires_at is None
    assert bare.supporting_features is None
    assert bare.det_evidence is None

    # The frozen contract and price invariants still enforce (S05 law).
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        bare.asset_class = "forex"  # frozen instance
    with pytest.raises(ValueError):
        TradeProposal(
            request_id="r2",
            symbol="XAUUSD",
            generated_at=datetime.now(UTC),
            action=ActionType.BUY,
            confidence=0.5,
            proposed_entry=2000.0,
            stop_loss=2001.0,  # invalid: buy stop above entry
            take_profit=2005.0,
            risk_reward_ratio=2.0,
        )


# --------------------------------------------------------------------------
# S7-3: taxonomy is a declared convention, not a guess
# --------------------------------------------------------------------------
def test_taxonomy_classifies_declared_vocabulary():
    from nexus_scalp.domain.instrument_taxonomy import ASSET_CLASSES, classify_asset_class

    cases = {
        "XAUUSD": "gold",
        "XAUUSDm": "gold",
        "GOLD": "gold",
        "XAGUSD": "silver",
        "XPTUSD": "metals",
        "EURUSD": "forex",
        "EURUSDm": "forex",
        "EURUSDm2": "forex",
        "GBPJPY": "forex",
        "US30": "indices",
        "US500": "indices",
        "JP225": "indices",
        "BTCUSD": "crypto",
        "ETHUSDm": "crypto",
        "WTIUSD": "energy",
        "BRENT": "energy",
        "AAPL": "equities",
        "CORN": "commodities",
    }
    for symbol, expected in cases.items():
        assert classify_asset_class(symbol) == expected, symbol
        assert expected in ASSET_CLASSES
    # Unrecognized names are UNKNOWN (None) — never a guessed class.
    for unknown in ("XYZQ12", "", None, "QQQZZ"):
        assert classify_asset_class(unknown) is None
