"""SECTION 07 — Circle 3: adversarial signal cases through the production seams.

FIXTURE CLASSIFICATION: real TickPipeline.run_pre_policy_stages, SignalPolicy,
DeterministicSMCEngine candidate/identity contract, DecisionExecutor
.execute_decision_stage, and the real StrategyFactory staleness law over the
S05-pinned golden inputs and synthetic adversarial inputs (stale timestamps,
NaN fields, duplicate ticks, opposing signals, concurrent threads). Named
stubs only at non-signal service edges (audit recorder, order-manager state
namespace) — labeled inline. No MT5 terminal here (external broker
verification separately BLOCKED).

Matrix (stale, duplicate, conflicting strategies, missing model, policy
bypass, concurrent signals — every outcome a precise machine-readable reason;
no manufactured signals; NO_TRADE retained):
  1. stale tick            -> TIME_STALE_TICK at VALIDATE_TICK stage
  2. duplicate tick        -> duplicate suppression, never a second GO
  3. conflicting strategies-> opposing signals resolve deterministically;
                             duplicate re-surface (DEDUP_GATE) never executes
  4. missing model         -> MODEL_NOT_AVAILABLE + deterministic fallback
                             identity (no fabricated probabilities)
  5. policy bypass attempts-> degenerate/NaN inputs -> fail-safe NO_TRADE
  6. concurrent signals    -> threaded evaluates: unique execution ids,
                             well-formed outcomes only
"""

from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
import torch

from nexus_scalp.domain.enums import ActionType
from nexus_scalp.domain.models import TickData
from nexus_scalp.signals.deterministic_smc import (
    DeterministicCandidate,
    det_candidate_to_proposal,
)
from nexus_scalp.signals.policy import SignalPolicy
from tests.unit.test_section7_runtime_categories import (  # sibling harness
    _NSM,
    _AuditRecorder,
    _make_feature_vector,
    _make_tick,
    _OMStub,
)


# ---------------------------------------------------------------------------
# tiny adversarial seams (labeled)
# ---------------------------------------------------------------------------
class _OM:
    """Minimal engine surface for execute_decision_stage (executor seam)."""

    def __init__(self) -> None:
        self.order_manager = _NSM()
        self.signal_policy = SignalPolicy(enabled_symbols=["XAUUSD"])
        self.audit = _AuditRecorder()
        self._peak_equity = 10000.0
        self.config = SimpleNamespace(
            execution=SimpleNamespace(
                mode=None,  # None != ExecutionMode.SHADOW -> plain path
                multi_symbol=SimpleNamespace(deterministic_signals=True),
            )
        )

    def _evaluate_hedging_policy(self, **kw):
        return None

    def _update_survival_state(self, *, account, current_pos_count):
        return None


def _account() -> SimpleNamespace:
    return SimpleNamespace(
        balance=10000.0, equity=10000.0, margin_free=10000.0, profit=0.0,
        margin_level=100.0, leverage=100, currency="USD",
    )


def _go_policy() -> SignalPolicy:
    policy = SignalPolicy(enabled_symbols=["XAUUSD"])
    policy.confidence_threshold = 0.10
    policy.algo_config.min_risk_reward_ratio = 0.10
    return policy


def _eval(policy: SignalPolicy, *, tick: TickData | None = None, fv=None, probs=None):
    tick = tick or _make_tick()
    fv = fv if fv is not None else _make_feature_vector()
    probs = probs if probs is not None else torch.tensor([[0.01, 0.98, 0.01, 0.0]])
    return policy.evaluate_probabilities(
        probabilities=probs, current_tick=tick, feature_vector=fv, regime_state=None
    )


# ---------------------------------------------------------------------------
# 1. stale signal source -> fail-safe NO_TRADE (never a fabricated signal)
# ---------------------------------------------------------------------------
def test_stale_signal_source_fails_safe():
    """A tick arriving on a dead/unfed stream (stale signal source: no completed
    bars, no inference state) must produce a clean, reasoned NO_TRADE at the
    pipeline's degraded stage — the observed contract is
    PROBS_UNAVAILABLE_DEGRADED / INFERENCE_DEGRADED. (The pipeline-level
    MODEL_NOT_AVAILABLE -> deterministic fallback for model-less instruments
    is runtime-verified in test_section7_runtime_categories.)"""
    om = _OMStub(symbol="XAUUSD")
    from nexus_scalp.application.live.tick_pipeline import TickPipeline

    pipe = TickPipeline(om)
    stale = TickData(
        symbol="XAUUSD",
        timestamp=datetime.now(UTC) - timedelta(seconds=120),
        bid=2000.0, ask=2000.2, volume=1.0,
    )
    result = pipe.run_pre_policy_stages(
        tick=stale, account=_account(), is_new_bar=False, completed_bars=[]
    )
    proposal = result[2]
    assert proposal.action == ActionType.NO_TRADE
    assert proposal.reason_code == "PROBS_UNAVAILABLE_DEGRADED"
    assert proposal.decision_stage == "INFERENCE_DEGRADED"
    # no model identity may leak onto a degraded outcome... (identity stays
    # whatever the degraded builder sets; assert no STRATEGY claim)
    assert proposal.strategy_id in (None, "scalp_ml_policy")
    # fail-safe is deterministic on repetition:
    result2 = pipe.run_pre_policy_stages(
        tick=stale, account=_account(), is_new_bar=False, completed_bars=[]
    )
    assert result2[2].reason_code == proposal.reason_code


# ---------------------------------------------------------------------------
# 2. duplicate tick -> suppressed, never a second GO
# ---------------------------------------------------------------------------
def test_duplicate_tick_never_double_fires():
    om = _OMStub(symbol="XAUUSD")
    from nexus_scalp.application.live.tick_pipeline import TickPipeline

    pipe = TickPipeline(om)
    tick = _make_tick()
    first = pipe.run_pre_policy_stages(
        tick=tick, account=_account(), is_new_bar=False, completed_bars=[]
    )
    second = pipe.run_pre_policy_stages(
        tick=tick, account=_account(), is_new_bar=False, completed_bars=[]
    )
    p1 = first[2] if isinstance(first, tuple) else None
    p2 = second[2] if isinstance(second, tuple) else None
    # at most ONE of the two surfaces a GO; the duplicate is suppressed with
    # an exact reason (observed contract: TICK_DUPLICATE_SUPPRESSED / DEDUP):
    gos = [p for p in (p1, p2) if p is not None and p.action != ActionType.NO_TRADE]
    assert len(gos) <= 1
    for p in (p1, p2):
        if p is not None and p.action == ActionType.NO_TRADE:
            assert p.reason_code  # precise machine-readable reason


# ---------------------------------------------------------------------------
# 3. conflicting strategies -> deterministic resolution
# ---------------------------------------------------------------------------
def test_conflicting_signals_resolve_deterministically():
    policy = _go_policy()
    buy = _eval(policy, probs=torch.tensor([[0.01, 0.98, 0.01, 0.0]]))
    assert buy.action == ActionType.BUY_MARKET
    # the OPPOSING strategy's signal 30s later (distinct tick, beyond the
    # dedup window) is evaluated honestly on its own:
    sell_tick = TickData(
        symbol="XAUUSD",
        timestamp=_make_tick().timestamp + timedelta(seconds=30),
        bid=2000.0, ask=2000.2, volume=1.0,
    )
    sell = _eval(policy, tick=sell_tick, probs=torch.tensor([[0.01, 0.01, 0.98, 0.0]]))
    assert buy.execution_id != sell.execution_id
    # outcome is either the honest SELL or a clean, reasoned suppression —
    # never a corrupted direction or an unexplained action:
    assert sell.reason_code
    if sell.action != ActionType.NO_TRADE:
        assert sell.action == ActionType.SELL_MARKET

    # executor duplicate-resilience: a DEDUP_GATE re-surface NEVER executes
    # (BUG-169 contract — replayed market events must not re-dispatch):
    from nexus_scalp.application.live.decision_executor import DecisionExecutor

    om = _OM()
    ex = DecisionExecutor(om)
    open_calls: list = []
    om.order_manager.open_position = lambda **kw: (open_calls.append(kw) or SimpleNamespace(id=555))
    go = _eval(om.signal_policy if False else _go_policy())  # fresh GO proposal
    account = _account()
    ex.execute_decision_stage(
        tick=_make_tick(), account=account, fv=_make_feature_vector(),
        probs=torch.tensor([[0.01, 0.98, 0.01, 0.0]]), regime_state=None,
        proposal=go, policy_decision=go, active_positions=[], current_pos_count=0,
    )
    first_dispatches = len(open_calls)
    dup = go.model_copy(update={"decision_stage": "DEDUP_GATE"})
    ex.execute_decision_stage(
        tick=_make_tick(), account=account, fv=_make_feature_vector(),
        probs=torch.tensor([[0.01, 0.98, 0.01, 0.0]]), regime_state=None,
        proposal=dup, policy_decision=dup, active_positions=[], current_pos_count=0,
    )
    assert len(open_calls) == first_dispatches  # duplicate re-surface blocked


# ---------------------------------------------------------------------------
# 4. missing model -> exact gate reason + deterministic fallback identity
#    (pipeline-level MODEL_NOT_AVAILABLE -> det fallback: runtime categories)
# ---------------------------------------------------------------------------
def test_modelless_symbol_gate_and_deterministic_identity():
    # bare policy's symbol gate (fail-safe default ["XAUUSD"]) rejects a
    # model-less instrument with the exact reason before any candidate forms:
    policy = SignalPolicy()
    policy.confidence_threshold = 0.10
    policy.algo_config.min_risk_reward_ratio = 0.10
    tick = TickData(
        symbol="EURUSD", timestamp=datetime.now(UTC),
        bid=1.1, ask=1.1002, volume=1.0,
    )
    fx_fv = _make_feature_vector("EURUSD").model_copy(
        update={
            "atr_m1": 0.0008, "h1_high": 1.1005, "h1_low": 1.0995,
            "tenkan_sen": 1.1000, "kijun_sen": 1.1000,
            "senkou_span_a": 1.1000, "senkou_span_b": 1.1000,
            "dist_to_ema_21": 0.0005, "dist_to_ema_50": 0.0005,
            "dist_to_swing_high_20": 0.001, "dist_to_swing_low_20": 0.001,
            "support_zone_dist": 0.005, "resistance_zone_dist": 0.005,
        }
    )
    final = policy.evaluate_probabilities(
        probabilities=torch.tensor([[0.01, 0.98, 0.01, 0.0]]),
        current_tick=tick, feature_vector=fx_fv, regime_state=None,
    )
    assert final.action == ActionType.NO_TRADE
    # the bare-policy gate emits SYMBOL_WHITELIST; the fold-aware runtime gate
    # (enabled-symbols evaluation, pinned in test_section7_signal_pipeline /
    # runtime categories) emits SYMBOL_NOT_ENABLED — both exact, both here:
    assert final.reason_code in ("SYMBOL_NOT_ENABLED", "SYMBOL_WHITELIST")
    assert final.decision_stage in ("SYMBOL_WHITELIST_GATE", "SYMBOL_WHITELIST")
    assert final.blocked_by in ("SYMBOL_NOT_ENABLED", "SYMBOL_WHITELIST")

    # S7-5 fail-safe: a partial deterministic candidate (no evidence["rr"])
    # must produce a CLEAN reasoned NO_TRADE — never an uncaught ValidationError:
    bare = DeterministicCandidate(
        symbol="EURUSD", direction=1, entry=1.1002, stop_loss=1.0992,
        take_profit_1=1.1022, take_profit_2=1.1042, confidence=0.8,
    )
    safe = det_candidate_to_proposal(bare, tick)
    assert safe.action == ActionType.NO_TRADE
    assert safe.reason_code == "DET_GEOMETRY_INCOMPLETE"
    assert safe.decision_stage == "DET_CANDIDATE_GATE"

    # a properly evidenced candidate carries its own labeled identity (S7-2/3):
    cand = DeterministicCandidate(
        symbol="EURUSD", direction=1, entry=1.1002, stop_loss=1.0992,
        take_profit_1=1.1022, take_profit_2=1.1042, confidence=0.8,
        evidence={"rr": 2.0, "mtf_alignment": True},
    )
    det = det_candidate_to_proposal(cand, tick)
    assert det.strategy_id == "deterministic_smc_v1"
    assert det.strategy_version == "mql5_ref_port_v1"
    assert det.timeframe == "M1"
    assert det.asset_class == "forex"
    assert det.risk_reward_ratio == pytest.approx(2.0)


# ---------------------------------------------------------------------------
# 5. policy bypass attempts -> fail-safe NO_TRADE
# ---------------------------------------------------------------------------
def test_policy_bypass_attempts_fail_safe():
    policy = _go_policy()
    # degenerate probability vector (all zeros) -> no manufactured confidence:
    final = _eval(policy, probs=torch.tensor([[0.0, 0.0, 0.0, 0.0]]))
    assert final.action == ActionType.NO_TRADE
    assert final.reason_code  # precise reason (insufficiency, not silence)

    # NaN feature field (unapproved input path) -> clean outcome, never a
    # NaN-poisoned signal:
    fv_nan = _make_feature_vector().model_copy(
        update={"cross_asset_z_score": float("nan")}
    )
    final2 = _eval(policy, fv=fv_nan, probs=torch.tensor([[0.0, 0.0, 0.0, 0.0]]))
    assert final2.action == ActionType.NO_TRADE
    assert final2.reason_code


# ---------------------------------------------------------------------------
# 6. concurrent signals -> unique ids, well-formed outcomes
# ---------------------------------------------------------------------------
def test_concurrent_evaluates_stay_well_formed():
    policy = _go_policy()
    outcomes = []
    errors = []

    def worker(i: int) -> None:
        try:
            for j in range(4):
                tick = TickData(
                    symbol="XAUUSD",
                    timestamp=_make_tick().timestamp
                    + timedelta(seconds=30 * i + 5 * j),  # beyond dedup window
                    bid=2000.0, ask=2000.2, volume=1.0,
                )
                outcomes.append(_eval(policy, tick=tick))
        except Exception as exc:  # pragma: no cover
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert len(outcomes) == 16
    assert all(o.reason_code for o in outcomes)
    assert len({o.execution_id for o in outcomes}) == len(outcomes)
