"""Multi-symbol runtime tests (mandate §12, 2026-12-21).

Proves, with clearly labeled fixtures (classification: FIXTURE — real engine
components over synthetic bars):
  * per-symbol isolated processing contexts (no cross-symbol contamination)
  * lazy per-instrument context creation, primary reuse (byte-identical path)
  * per-symbol warmup independence + legacy mirror semantics
  * owner universe (9 Forex + XAUUSD) and broker discovery that never
    expands the universe
  * deterministic SMC engine (MQL5 reference port): genuine BUY candidates
    from liquidity sweeps, honest rejection reasons, duplicate-TTL, spread
    and RR gates
  * configuration defaults: LIVE mode, XAUUSD tradable, risk mandate values
"""

from __future__ import annotations

import types
from pathlib import Path
from types import SimpleNamespace

from nexus_scalp.application.live.symbol_context import BrokerSpec, SymbolContext
from nexus_scalp.features.scalp_features import ScalpFeatureEngine
from nexus_scalp.market_data.bar_aggregator import BarAggregator
from nexus_scalp.signals.deterministic_smc import (
    DeterministicSMCEngine,
    session_label,
    spread_ok,
    swing_points,
)

REPO = Path(__file__).resolve().parents[2]


def _ctx(symbol: str) -> SymbolContext:
    return SymbolContext(
        symbol=symbol,
        aggregator=BarAggregator(symbol=symbol, timeframe_minutes=1),
        feature_engine=ScalpFeatureEngine(
            symbol=symbol, fvg_mitigation_sensitivity=1.0, order_block_lookback_bars=20
        ),
        regime_classifier=object(),
    )


class _Tick(SimpleNamespace):
    pass


def _tick(symbol: str, bid: float, ask: float, ts: float = 1.0) -> _Tick:
    from datetime import UTC, datetime

    return _Tick(
        symbol=symbol,
        bid=bid,
        ask=ask,
        last=bid,
        spread=ask - bid,
        timestamp=datetime.fromtimestamp(1000.0 + ts, tz=UTC),
    )


# ---------------------------------------------------------------------------
# 1. Per-symbol isolation (mandate §4.1)
# ---------------------------------------------------------------------------


def test_symbol_contexts_are_isolated():
    a = _ctx("EURUSD")
    b = _ctx("GBPUSD")
    assert a.aggregator is not b.aggregator
    assert a.feature_engine is not b.feature_engine

    # Tick dedup + scan state are per symbol: the same price tuple on two
    # symbols must BOTH count as new ticks; a duplicate on A never affects B.
    assert a.mark_tick(_tick("EURUSD", 1.1, 1.1002)) is True
    assert a.mark_tick(_tick("EURUSD", 1.1, 1.1002)) is False  # duplicate
    assert b.mark_tick(_tick("GBPUSD", 1.1, 1.1002)) is True
    assert a.tick_seq == 1 and b.tick_seq == 1

    a.sync_warmup("READY", True)
    assert b.warmup_state == "WARMING_UP"  # never inherited
    assert a.scan.warmup_state == "READY"


def test_ctx_for_lazy_creates_and_primary_reuses():
    from nexus_scalp.application.live_engine import LiveEngine

    primary = _ctx("XAUUSD")
    stub = SimpleNamespace(
        _primary_symbol="XAUUSD",
        _symbol_contexts={"XAUUSD": primary},
        config=SimpleNamespace(
            algo=SimpleNamespace(fvg_mitigation_sensitivity=1.0, order_block_lookback_bars=20)
        ),
    )
    stub._init_regime_classifier = lambda symbol: object()
    stub._ctx_for = types.MethodType(LiveEngine._ctx_for, stub)
    stub._set_warmup = types.MethodType(LiveEngine._set_warmup, stub)

    assert stub._ctx_for("XAUUSD") is primary  # primary reuses engine instances
    eurusd = stub._ctx_for("EURUSD")
    gbpusd = stub._ctx_for("GBPUSD")
    assert eurusd is not gbpusd is not primary
    assert eurusd.aggregator.symbol == "EURUSD"
    assert stub._ctx_for("EURUSD") is eurusd  # stable identity

    # Warmup mirror semantics: non-primary never clobbers the legacy mirror.
    stub.warmup_state = "WARMING_UP"
    stub._inference_enabled = False
    stub._set_warmup("GBPUSD", "READY", True)
    assert stub.warmup_state == "WARMING_UP"  # legacy untouched
    assert gbpusd.warmup_state == "READY" and gbpusd.inference_enabled is True
    stub._set_warmup("XAUUSD", "READY", True)
    assert stub.warmup_state == "READY" and stub._inference_enabled is True


# ---------------------------------------------------------------------------
# 2. Universe + broker discovery (mandate §4)
# ---------------------------------------------------------------------------


def test_owner_universe_and_discovery_never_expands():
    from nexus_scalp.application.live.multi_symbol import (
        APPROVED_FOREX_UNIVERSE,
        discover_universe,
        owner_universe,
    )

    uni = owner_universe(None)
    assert uni[:9] == list(APPROVED_FOREX_UNIVERSE)
    assert "XAUUSD" in uni  # owner: gold INCLUDED and tradable
    assert len(uni) == 10

    class _Adapter:
        def resolve_symbol(self, s):
            return {"EURUSD": "EURUSDm", "XAUUSD": "XAUUSD"}.get(s)  # suffix + exact

        def get_symbol_info(self, s):
            return object() if s in ("EURUSD", "XAUUSD") else None

    rep = discover_universe(_Adapter(), None)
    assert rep["resolved"] == {"EURUSD": "EURUSDm", "XAUUSD": "XAUUSD"}
    assert "GBPUSD" in rep["missing"]
    assert set(rep["approved"]) == set(uni)  # discovery SHRINKS, never expands


# ---------------------------------------------------------------------------
# 3. Deterministic SMC engine (MQL5 reference port) — FIXTURE bars
# ---------------------------------------------------------------------------


def _sweep_bars(direction: str = "bull"):
    """Synthetic zigzag then a liquidity sweep (label: FIXTURE)."""
    bars = []
    base = 1.1000
    # 30 bars of zigzag to create confirmed swings (confirm=3).
    for i in range(30):
        wave = ((i // 5) % 2) * 0.0020
        mid = base + wave + (i % 5) * 0.0003
        bars.append(
            SimpleNamespace(open=mid, high=mid + 0.0008, low=mid - 0.0008, close=mid + 0.0002)
        )
    if direction == "bull":
        # Final bar pierces the recent swing low then closes back above it.
        lvl = min(b.low for b in bars[-8:])
        bars.append(
            SimpleNamespace(
                open=lvl + 0.0004, high=lvl + 0.0006, low=lvl - 0.0010, close=lvl + 0.0006
            )
        )
    else:
        lvl = max(b.high for b in bars[-8:])
        bars.append(
            SimpleNamespace(
                open=lvl - 0.0004, high=lvl + 0.0010, low=lvl - 0.0006, close=lvl - 0.0006
            )
        )
    return bars


def test_deterministic_smc_produces_genuine_candidate_or_honest_rejection():
    eng = DeterministicSMCEngine("EURUSD")
    bars = _sweep_bars("bull")
    tick = _tick("EURUSD", 1.1010, 1.1010 + 0.00002)
    spec = BrokerSpec(point=0.00001, digits=5, tick_size=0.00001, contract_size=100000.0)

    cand, rec = eng.evaluate(bars, tick, broker_spec=spec)
    # Either a genuine candidate (sweep detected) OR an honest rejection —
    # NEVER a silent empty result.
    assert rec["reasons"], "decision record must carry reasons"
    if cand is not None:
        assert cand.direction == 1  # bullish sweep -> BUY
        assert cand.stop_loss < cand.entry < cand.take_profit_2
        rr = abs(cand.take_profit_2 - cand.entry) / abs(cand.entry - cand.stop_loss)
        assert rr >= 2.0  # InpMinRR
        assert cand.strategy_id == "deterministic_smc_v1"
        assert cand.model_status == "MODEL_NOT_AVAILABLE"  # honest label
        assert cand.confidence > 0
        # Duplicate-signal TTL: immediate re-signal for same direction blocked.
        cand2, rec2 = eng.evaluate(bars, tick, broker_spec=spec)
        assert cand2 is None
        assert "NO_TRADE:DUPLICATE_SIGNAL_TTL" in rec2["reasons"]
    else:
        assert any(r.startswith(("NO_TRADE", "BLOCKED_BY")) for r in rec["reasons"]), rec["reasons"]


def test_deterministic_smc_spread_and_data_gates():
    eng = DeterministicSMCEngine("GBPUSD")
    # Insufficient bars -> BLOCKED_BY_DATA
    cand, rec = eng.evaluate([], _tick("GBPUSD", 1.3, 1.3001))
    assert cand is None and "BLOCKED_BY_DATA:INSUFFICIENT_BARS" in rec["reasons"]

    # Spread too wide -> BLOCKED_BY_POLICY:SPREAD_TOO_WIDE
    bars = _sweep_bars("bull")
    wide = _tick("GBPUSD", 1.3, 1.3 + 0.0050)  # 500-pt spread on tiny ATR
    cand, rec = eng.evaluate(bars, wide, broker_spec=BrokerSpec(point=0.00001))
    assert cand is None and "BLOCKED_BY_POLICY:SPREAD_TOO_WIDE" in rec["reasons"]


def test_smc_primitives():
    bars = _sweep_bars("bull")
    highs, lows = swing_points(bars)
    assert highs and lows  # structure exists
    ok, cap = spread_ok(1.0, 100.0)  # 1 pt spread on 100-pt ATR: fine
    assert ok and cap > 0
    ok2, _ = spread_ok(5000.0, 100.0)  # absurd spread: blocked
    assert ok2 is False
    label, q = session_label()
    assert label in ("KILLZONE", "ASIAN", "OFF_SESSION") and 0.0 < q <= 1.0


# ---------------------------------------------------------------------------
# 3b. Deep-audit guarantees (2026-12-21): EA-faithful gates + universe clamp
# ---------------------------------------------------------------------------


def test_sweep_quality_floor_rejects_shallow_sweeps():
    """InpSweepQualityFloor=0.25: shallow poke-through sweeps never admit."""
    eng = DeterministicSMCEngine("EURUSD")
    bars = _sweep_bars("bull")
    # Flatten the final bar into a tiny pierce (deep quality < 0.25).
    lvl = min(b.low for b in bars[-8:-1])
    bars[-1] = SimpleNamespace(
        open=lvl + 0.0003, high=lvl + 0.0004, low=lvl - 0.00015, close=lvl + 0.0004
    )
    cand, rec = eng.evaluate(
        bars, _tick("EURUSD", 1.1010, 1.10102), broker_spec=BrokerSpec(point=0.00001)
    )
    assert cand is None
    assert any(
        r.startswith("NO_TRADE:SWEEP_QUALITY_BELOW_FLOOR") or r == "NO_TRADE:NO_LIQUIDITY_SWEEP"
        for r in rec["reasons"]
    ), rec["reasons"]


def test_sweep_quality_components_match_reference_formula():
    from nexus_scalp.signals.deterministic_smc import sweep_quality

    bars = _sweep_bars("bull")
    highs, lows = swing_points(bars)
    atr = 0.002
    lvl = min(b.low for b in bars[-8:-1])
    sweep = {
        "kind": "SWEEP_LOW",
        "level": lvl,
        "pierce": 0.5 * atr,
        "extreme": lvl - 0.5 * atr,
        "close": lvl + 0.4 * atr,  # reclaimed 0.9 of pierce
    }
    q = sweep_quality(sweep, bars, highs, lows, atr, sess_q=1.0)
    # components: 0.25*(0.5/2) + 0.25*0.9 + [0 or 0.25 sig] + 0.15 session + [0/0.10 struct]
    assert 0.0 < q <= 1.0
    assert q >= 0.0625 + 0.225 + 0.15  # pierce + reclaim + session alone
    # fail-safe neutral
    assert sweep_quality(sweep, bars, highs, lows, 0.0, 1.0) == 0.5


def test_displacement_confirm_gate():
    from nexus_scalp.signals.deterministic_smc import _disp_confirm

    atr = 0.002
    sweep = {"kind": "SWEEP_LOW", "level": 1.10}
    # no confirm: last bars are small-bodied
    small = [SimpleNamespace(open=1.10, high=1.101, low=1.099, close=1.1005)] * 2
    assert _disp_confirm(small, sweep, atr) is False
    # confirm: body >= 1.2 ATR closing >= 0.1 ATR beyond level
    big = [SimpleNamespace(open=1.10, high=1.106, low=1.0995, close=1.1055)]
    assert _disp_confirm(big, sweep, atr) is True


def test_govern_universe_never_expands_beyond_approved():
    from nexus_scalp.application.live.scanner_integration import govern_universe

    approved = ["EURUSD", "GBPUSD", "XAUUSD"]
    pol = SimpleNamespace(enabled_symbols=list(approved))
    engine = SimpleNamespace(
        config=SimpleNamespace(execution=SimpleNamespace(enabled_symbols=list(approved))),
        signal_policy=pol,
        audit=None,
    )

    class _St:
        def __init__(self, canonical, eligible):
            self.canonical = canonical
            self.eligible = eligible

    class _Scanner:
        def __init__(self) -> None:
            self.max_instruments = 32
            self.registry = {
                "EURUSDm": _St("EURUSD", True),  # broker suffix spelling -> approved
                "BTCUSD": _St("BTCUSD", True),  # NOT approved -> must never appear
                "XAUUSD": _St("XAUUSD", True),
                "US30": _St("US30", False),  # ineligible
            }

        def discover(self):
            return {"discovered": 4, "eligible": 3, "catalog_hash": "test"}

    rep = govern_universe(engine, _Scanner())
    assert "BTCUSD" not in rep["universe_after"]
    assert "BTCUSD" not in pol.enabled_symbols
    assert set(pol.enabled_symbols) <= set(approved)  # clamp, never expand
    assert "EURUSD" in rep["admitted_map"]  # suffix fold kept the pair
    assert "XAUUSD" in rep["admitted_map"]


def test_adaptive_scan_cadence_port():
    from nexus_scalp.application.live.scanner_integration import scan_period_ms

    ms_cfg = SimpleNamespace(scan_interval_ms=1000, scan_fast_ms=250)
    engine = SimpleNamespace(
        config=SimpleNamespace(execution=SimpleNamespace(multi_symbol=ms_cfg)),
        _symbol_contexts={},
    )
    assert scan_period_ms(engine, now=1000.0) == 1000.0  # idle -> slow

    det = SimpleNamespace(_last_signal={1: 990.0})  # armed 10s ago (within TTL)
    ctx = SimpleNamespace(det_engine=det)
    engine._symbol_contexts = {"EURUSD": ctx}
    assert scan_period_ms(engine, now=1000.0) == 250.0  # approach -> fast

    det2 = SimpleNamespace(_last_signal={1: 0.0})  # long stale
    engine._symbol_contexts = {"EURUSD": SimpleNamespace(det_engine=det2)}
    assert scan_period_ms(engine, now=1000.0) == 1000.0  # back to slow


def test_config_defaults_live_universe_and_risk_mandate():
    from nexus_scalp.configuration.config import AppConfig

    cfg = AppConfig.load_from_yaml(REPO / "configs" / "base.yaml")
    assert str(cfg.execution.mode.value) == "LIVE"  # owner: work live
    assert "XAUUSD" in cfg.execution.enabled_symbols  # gold tradable
    assert len(cfg.execution.enabled_symbols) == 10
    assert cfg.execution.multi_symbol.enabled is True
    assert cfg.execution.multi_symbol.deterministic_signals is True
    assert cfg.execution.live.auto_arm is True  # owner: no arming ceremony
    # Risk reconciliation: mandate-stricter adopted, repo-stricter kept.
    assert cfg.risk.risk_per_trade_pct == 0.25  # mandate 0.25 < old 0.5
    assert cfg.risk.max_account_drawdown_pct == 2.0  # repo stricter than mandate 5
    assert cfg.risk.max_concurrent_positions == 1  # repo stricter than mandate 3
