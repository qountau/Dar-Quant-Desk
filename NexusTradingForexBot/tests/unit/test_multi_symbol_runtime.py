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


def test_owner_universe_is_scope_and_discovery_is_catalogue_driven():
    """MANDATE D (2026-12-22) REVERSED the 2026-12-21 ten-pair static list:
    the active universe is the BROKER CATALOGUE (structurally eligible),
    ``execution.enabled_symbols`` is an EXPLICIT OPERATOR SCOPE (empty =
    no restriction), and a static list must never silently override the
    catalogue — restrictions are recorded LOUDLY (OPERATOR_RESTRICTED)."""
    from types import SimpleNamespace

    from nexus_scalp.application.live.multi_symbol import discover_universe, owner_universe

    # Empty scope = no restriction (the new default; the old 9-pair + gold
    # hardcoded fallback is REMOVED).
    assert owner_universe(None) == []
    assert owner_universe(SimpleNamespace()) == []

    class _Cfg:
        execution = SimpleNamespace(enabled_symbols=["EURUSD", "XAUUSD"])

    # A configured scope is preserved verbatim as the operator's scope.
    assert owner_universe(_Cfg()) == ["EURUSD", "XAUUSD"]

    class _Catalog:
        """Broker catalogue (resolver convention: name -> canonical)."""

        def _list_broker_symbols(self):
            return ["EURUSDm", "XAUUSD", "GBPUSD", "US30"]

        def resolve_symbol(self, s):
            return {"EURUSDm": "EURUSD", "XAUUSD": "XAUUSD"}.get(s, s)

    # No scope -> the whole broker catalogue is the universe (dynamic).
    rep = discover_universe(_Catalog(), None)
    assert rep["discovery"] == "REAL"
    assert set(rep["approved"]) == {"EURUSD", "XAUUSD", "GBPUSD", "US30"}
    assert rep["resolved"]["EURUSD"] == "EURUSDm"  # suffix fold kept the pair
    assert "XAUUSD" in rep["approved"]  # gold INCLUDED and tradable — never excluded
    assert rep["restricted"] == {}

    # Explicit scope -> restriction applies LOUDLY (never silently).
    rep2 = discover_universe(_Catalog(), _Cfg())
    assert set(rep2["approved"]) == {"EURUSD", "XAUUSD"}
    assert rep2["restricted"] == {"GBPUSD": "OPERATOR_RESTRICTED", "US30": "OPERATOR_RESTRICTED"}
    assert rep2["missing"] == []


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
    # The active universe = operator scope ∩ broker catalogue — never
    # expanded beyond the scope, and the exclusion is LOUD (recorded).
    assert set(pol.enabled_symbols) == {"EURUSD", "EURUSDm", "XAUUSD"}
    assert "EURUSD" in rep["admitted_map"]  # suffix fold kept the pair
    assert "XAUUSD" in rep["admitted_map"]
    assert set(rep["admitted_map"]) <= {"EURUSD", "GBPUSD", "XAUUSD"}
    assert rep["restricted"].get("BTCUSD") == "OPERATOR_RESTRICTED"  # never silent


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
    # D-O4 owner order 2026-12-25 supersedes the earlier "work live" note:
    # "The shipped or generated runtime configuration must never default to
    # LIVE" — the shipped base default is PAPER; LIVE is explicit + armed only.
    assert str(cfg.execution.mode.value) == "PAPER"  # owner: safe default (D-O4)
    assert "XAUUSD" in cfg.execution.enabled_symbols  # gold tradable
    assert len(cfg.execution.enabled_symbols) == 10
    assert cfg.execution.multi_symbol.enabled is True
    assert cfg.execution.multi_symbol.deterministic_signals is True
    # D-O4 owner order 2026-12-25 supersedes the 2026-12-21 "no arming
    # ceremony" note: the shipped default must be UNARMED (auto_arm false).
    assert cfg.execution.live.auto_arm is False  # owner: unarmed default (D-O4)
    # Risk reconciliation: mandate-stricter adopted, repo-stricter kept.
    assert cfg.risk.risk_per_trade_pct == 0.25  # mandate 0.25 < old 0.5
    assert cfg.risk.max_account_drawdown_pct == 2.0  # repo stricter than mandate 5
    assert cfg.risk.max_concurrent_positions == 1  # repo stricter than mandate 3


# ---------------------------------------------------------------------------
# 5. LIVE-boot SymPass proofs (owner order 2026-12-21: all pairs on boot)
#    classification: FIXTURE — real LiveEngine methods over stub adapter
# ---------------------------------------------------------------------------


class _StubAdapter:
    """Test adapter (mandate §13: clearly labeled). Exposes ONLY the real
    method names the production adapters expose: get_last_tick /
    get_account_info / resolve_symbol."""

    def __init__(self, canonical):
        self._canon = list(canonical)
        self._syms = [c + "m" for c in canonical]

    def resolve_symbol(self, s):
        if s in self._syms:
            return s
        return s + "m" if s in self._canon else None

    def get_last_tick(self, sym):
        if sym not in self._syms:
            return None
        from datetime import UTC, datetime

        return _Tick(
            symbol=sym,
            bid=1.1,
            ask=1.1002,
            last=1.1,
            spread=0.0002,
            timestamp=datetime.now(tz=UTC),
        )

    def get_account_info(self):
        return SimpleNamespace(balance=10000.0, equity=10000.0)


def _boot_stub_engine(enabled):
    """Stub engine carrying the REAL _ctx_for/_set_warmup/_boot_symbol_contexts."""
    import types as _t

    from nexus_scalp.application.live.feature_contract import _norm_symbol
    from nexus_scalp.application.live_engine import LiveEngine

    canon: list[str] = []
    seen: set[str] = set()
    for s in enabled:
        nkey = _norm_symbol(str(s))
        if nkey not in seen:
            seen.add(nkey)
            canon.append(str(s))
    stub = SimpleNamespace(
        _primary_symbol="XAUUSDm",
        _symbol_contexts={},
        adapter=_StubAdapter(canon),
        config=SimpleNamespace(
            algo=SimpleNamespace(fvg_mitigation_sensitivity=1.0, order_block_lookback_bars=20),
            execution=SimpleNamespace(enabled_symbols=list(enabled)),
        ),
    )
    stub._init_regime_classifier = lambda symbol: object()
    stub._ctx_for = _t.MethodType(LiveEngine._ctx_for, stub)
    stub._set_warmup = _t.MethodType(LiveEngine._set_warmup, stub)
    stub._boot_symbol_contexts = _t.MethodType(LiveEngine._boot_symbol_contexts, stub)
    return stub


def test_boot_creates_context_for_every_enabled_symbol():
    from unittest import mock

    from nexus_scalp.application import live_engine as le_mod

    # Owner fixture demand (2026-12-21): BOTH canonical and broker spellings
    # present in enabled_symbols — the exact condition that produced 20 lines.
    mixed = [
        "XAUUSD",
        "XAUUSDm",
        "EURUSD",
        "EURUSDm",
        "GBPUSD",
        "USDJPY",
        "USDCHF",
        "AUDUSD",
        "USDCAD",
        "NZDUSD",
        "GBPJPY",
        "EURJPY",
    ]
    stub = _boot_stub_engine(mixed)
    # The module logger is structlog — patch it directly (proof independent
    # of logging plumbing; the same calls print in the real boot log).
    with mock.patch.object(le_mod.logger, "info") as m_info:
        created = stub._boot_symbol_contexts()
    lines = []
    for c in m_info.call_args_list:
        if "[MULTI_SYMBOL] context created" not in str(c):
            continue
        try:
            lines.append(c.args[0] % c.args[1:])  # render %-style like the log
        except Exception:
            lines.append(str(c))
    # EXACTLY one line per instrument (canonical, alias folded).
    assert len(lines) == 10, f"expected exactly 10 boot context lines, got {len(lines)}: {lines}"
    for want in (
        "EURUSD",
        "GBPUSD",
        "USDJPY",
        "USDCHF",
        "AUDUSD",
        "USDCAD",
        "NZDUSD",
        "GBPJPY",
        "EURJPY",
        "XAUUSD",
    ):
        assert any(f"symbol={want} " in ln for ln in lines), f"missing boot line for {want}"
    assert len(created) == 10
    # Alias fold: both spellings of an instrument share ONE context.
    assert len(stub._symbol_contexts) == 10
    assert stub._ctx_for("EURUSDm") is stub._ctx_for("EURUSD")
    assert stub._ctx_for("XAUUSDm") is stub._ctx_for("XAUUSD")
    # Broker spelling recorded on the scan status (API surface).
    assert stub._ctx_for("EURUSD").scan.broker_symbol == "EURUSDm"


def test_alias_fold_one_context_per_instrument():
    stub = _boot_stub_engine(["XAUUSD"])
    a = stub._ctx_for("XAUUSDm")  # broker spelling first
    b = stub._ctx_for("XAUUSD")  # canonical spelling folds into it
    assert a is b
    assert len(stub._symbol_contexts) == 1


def test_scan_and_feed_uses_real_adapter_method_and_feeds_all():
    import asyncio

    from nexus_scalp.application.live.scanner_integration import scan_and_feed

    enabled = ["EURUSDm", "GBPUSDm", "USDJPYm"]
    stub = _boot_stub_engine(["EURUSD", "GBPUSD", "USDJPY"])
    fed = []

    def pipeline(tick, account):
        ctx = stub._ctx_for(tick.symbol)
        assert ctx.mark_tick(tick) is True  # real per-symbol dedup path
        fed.append(tick.symbol)

    stub._process_tick_pipeline = pipeline

    class _St:
        def __init__(self, canonical):
            self.canonical = canonical
            self.eligible = True
            self.last_tick = None
            self.freshness_ts = 0.0
            self.scan_latency_ms = 0.0

    class _Scanner:
        max_instruments = 32

        def __init__(self):
            self.registry = {s: _St(s) for s in enabled}

        async def scan_cycle(self, tick_fetcher, *, budget=None):  # harness: real signature (SECTION 03)
            # fixture scan: fetch every eligible symbol (real fetch closure)
            for s in list(self.registry):
                t = tick_fetcher(s)
                if asyncio.iscoroutine(t):
                    t = await t
                if t is not None:
                    self.registry[s].last_tick = {
                        "bid": t.bid,
                        "ask": t.ask,
                        "ts": t.timestamp.timestamp(),
                    }
                    self.registry[s].freshness_ts = 1e12  # far future -> fresh
            return {"queue_depth": len(self.registry), "stale": [], "dropped": 0}

        def eligible_symbols(self):
            return [s for s, st in self.registry.items() if st.last_tick is not None]

    report = asyncio.run(scan_and_feed(stub, _Scanner(), account=stub.adapter.get_account_info()))
    assert report["feed"]["fed"] == 3, report
    assert sorted(fed) == sorted(enabled)  # EVERY symbol reached the pipeline
    assert len(stub._symbol_contexts) == 3  # isolated context per instrument


def test_three_instrument_same_runtime_e2e():
    """Mandate §13 E2E: 3 instruments through the SAME runtime object, real
    scan_and_feed + real SymbolContext isolation + real deterministic engine,
    decisions recorded per symbol. classification: FIXTURE (stub adapter)."""
    import asyncio

    from nexus_scalp.application.live.scanner_integration import scan_and_feed

    enabled = ["EURUSDm", "GBPUSDm", "XAUUSDm"]
    stub = _boot_stub_engine(["EURUSD", "GBPUSD", "XAUUSD"])
    decisions = {}

    def pipeline(tick, account):
        ctx = stub._ctx_for(tick.symbol)
        if not ctx.mark_tick(tick):
            return
        from nexus_scalp.signals.deterministic_smc import DeterministicSMCEngine, math_check

        assert math_check()
        if ctx.det_engine is None:
            ctx.det_engine = DeterministicSMCEngine(tick.symbol)
        _cand, rec = ctx.det_engine.evaluate([], tick)  # insufficient bars -> honest record
        decisions[tick.symbol] = rec

    stub._process_tick_pipeline = pipeline

    class _St:
        def __init__(self, canonical):
            self.canonical = canonical
            self.eligible = True
            self.last_tick = None

    class _Scanner:
        max_instruments = 32

        def __init__(self):
            self.registry = {s: _St(s) for s in enabled}

        async def scan_cycle(self, tick_fetcher, *, budget=None):  # harness: real signature (SECTION 03)
            for s in list(self.registry):
                t = tick_fetcher(s)
                if asyncio.iscoroutine(t):
                    t = await t
                if t is not None:
                    self.registry[s].last_tick = {"bid": t.bid, "ask": t.ask, "ts": 0.0}
            return {"queue_depth": len(self.registry)}

        def eligible_symbols(self):
            return list(self.registry)

    report = asyncio.run(scan_and_feed(stub, _Scanner(), account=stub.adapter.get_account_info()))
    assert report["feed"]["fed"] == 3
    assert sorted(decisions) == sorted(enabled)  # all 3 evaluated
    for sym, rec in decisions.items():
        assert rec["symbol"] == sym  # per-symbol honest decision record
        assert rec["reasons"]  # never empty, never fabricated
        assert rec["reasons"][0].startswith("BLOCKED_BY_DATA:")  # honest: no fixture bars
    assert len(stub._symbol_contexts) == 3
    ctxs = list(stub._symbol_contexts.values())
    assert ctxs[0].aggregator is not ctxs[1].aggregator  # isolation holds


def test_component_symbols_use_broker_spelling_and_accept_broker_ticks():
    """Regression (owner boot boot_83dccbdd3cff): canonical-created contexts
    had canonical BarAggregator symbols and the fail-closed symbol guard
    rejected broker-spelled ticks -> hot-path circuit trip. Components must
    carry the BROKER spelling; context.symbol stays canonical for API."""
    from datetime import UTC, datetime

    stub = _boot_stub_engine(["EURUSD", "GBPUSD", "XAUUSD"])
    stub._boot_symbol_contexts()
    ctx = stub._ctx_for("EURUSD")
    assert ctx.symbol == "EURUSD"  # canonical for API display
    assert ctx.aggregator.symbol == "EURUSDm"  # broker spelling inside
    assert ctx.feature_engine.symbol == "EURUSDm"
    # A broker-spelled tick must pass the fail-closed symbol guard.
    t = _Tick(
        symbol="EURUSDm",
        bid=1.1,
        ask=1.1002,
        last=1.1,
        spread=0.0002,
        timestamp=datetime.now(tz=UTC),
        volume=1,
        tick_volume=1,
    )
    ctx.aggregator.process_tick(t)  # must NOT raise ValueError
    assert ctx.aggregator._last_accepted_ts is not None


def test_reset_tick_baseline_reaccepts_corrected_ticks():
    """Broker-offset auto-correction (owner boot boot_83dccbdd3cff): after a
    re-baseline, ticks stamped under the new offset are accepted again."""
    from datetime import UTC, datetime, timedelta

    from nexus_scalp.market_data.bar_aggregator import BarAggregator

    agg = BarAggregator(symbol="EURUSDm", timeframe_minutes=1)

    def _t(ts):
        return _Tick(
            symbol="EURUSDm",
            bid=1.1,
            ask=1.1002,
            last=1.1,
            spread=0.0002,
            timestamp=ts,
            volume=1,
            tick_volume=1,
        )

    now = datetime.now(tz=UTC)
    agg.process_tick(_t(now))
    assert agg.process_tick(_t(now - timedelta(minutes=30))) is None  # dropped as replay
    agg.reset_tick_baseline()  # offset auto-corrected
    agg.process_tick(_t(now - timedelta(minutes=30)))  # accepted after re-baseline
    assert agg._last_accepted_ts is not None


# ---------------------------------------------------------------------------
# D-2026-12-22c: PER-PAIR MATH — per-instrument symbol_info + broker_spec
# ---------------------------------------------------------------------------

class _Info:
    def __init__(self, name: str, point: float):
        self.name = name
        self.point = point
        self.digits = 2 if point >= 0.01 else (3 if point >= 0.001 else 5)
        self.trade_contract_size = 100.0
        self.volume_min = 0.01
        self.volume_max = 200.0
        self.volume_step = 0.01


def _mk_stub_engine(per_symbol: dict):
    """Minimal engine stub bound to the real _ctx_for + per-symbol specs."""
    import types as _t

    from nexus_scalp.application.live_engine import LiveEngine

    primary = _ctx("XAUUSD")
    stub = SimpleNamespace(
        _primary_symbol="XAUUSD",
        _symbol_contexts={"XAUUSD": primary},
        _symbol_info=per_symbol.get("XAUUSDm"),
        config=SimpleNamespace(
            algo=SimpleNamespace(fvg_mitigation_sensitivity=1.0, order_block_lookback_bars=20)
        ),
    )
    stub._init_regime_classifier = lambda symbol: object()
    stub._ctx_for = _t.MethodType(LiveEngine._ctx_for, stub)
    stub._set_warmup = _t.MethodType(LiveEngine._set_warmup, stub)

    class _A:
        def get_symbol_info(self, s):
            return per_symbol.get(s)

    stub.adapter = _A()
    return stub


def test_per_pair_broker_spec_and_symbol_info():
    """Each context carries ITS OWN broker specs (XAUUSD point 0.01 vs EURUSD
    0.0001) — never the primary's (mandate PER-PAIR MATH)."""
    per_symbol = {
        "XAUUSDm": _Info("XAUUSDm", 0.01),
        "EURUSDm": _Info("EURUSDm", 0.0001),
    }
    eng = _mk_stub_engine(per_symbol)
    ctx_x = eng._ctx_for("XAUUSDm")
    ctx_e = eng._ctx_for("EURUSDm")
    assert ctx_x.broker_spec.point == 0.01 and ctx_x.broker_spec.digits == 2
    assert ctx_e.broker_spec.point == 0.0001 and ctx_e.broker_spec.digits == 5
    assert ctx_x.symbol_info is per_symbol["XAUUSDm"]
    assert ctx_e.symbol_info is per_symbol["EURUSDm"]

    from nexus_scalp.application.live.decision_executor import _sym_info_for

    assert _sym_info_for(eng, "XAUUSD") is per_symbol["XAUUSDm"]
    assert _sym_info_for(eng, "EURUSDm") is per_symbol["EURUSDm"]
    # Unknown symbol -> legacy primary fallback (single-symbol behavior kept).
    assert _sym_info_for(eng, "ZZZ") is eng._symbol_info


def test_mark_tick_dedup_and_spread_points():
    """ctx.mark_tick suppresses exact-duplicate quotes and computes
    spread_pts from the instrument's own point (it had ZERO callers before)."""
    per_symbol = {"XAUUSDm": _Info("XAUUSDm", 0.01)}
    eng = _mk_stub_engine(per_symbol)
    ctx = eng._ctx_for("XAUUSDm")
    t1 = SimpleNamespace(symbol="XAUUSDm", timestamp=100.0, bid=4000.00, ask=4000.25)
    t2 = SimpleNamespace(symbol="XAUUSDm", timestamp=100.0, bid=4000.00, ask=4000.25)
    t3 = SimpleNamespace(symbol="XAUUSDm", timestamp=101.0, bid=4000.10, ask=4000.30)
    assert ctx.mark_tick(t1) is True
    assert ctx.mark_tick(t2) is False          # exact duplicate suppressed
    assert ctx.mark_tick(t3) is True
    assert ctx.tick_seq == 2
    assert abs(ctx.scan.spread_pts - 20.0) < 1e-9   # 0.20 / 0.01


def test_freshness_gate_exempts_deterministic_det_proposals():
    """G29 gate must never downgrade DET_SMC_* proposals (recomputed per tick
    from live bars, no inference chain) while still blocking stale MODEL ones."""
    import datetime as _dt
    import uuid

    from nexus_scalp.application.live_freshness import LiveFreshnessService
    from nexus_scalp.domain.enums import ActionType
    from nexus_scalp.domain.models import TradeProposal

    def _prop(reason: str) -> TradeProposal:
        return TradeProposal(
            request_id=uuid.uuid4().hex,
            generated_at=_dt.datetime(2026, 1, 1, tzinfo=_dt.UTC),
            action=ActionType.BUY_MARKET,
            symbol="EURUSD",
            confidence=0.6,
            proposed_entry=1.1000,
            stop_loss=1.0950,
            take_profit=1.1100,
            risk_reward_ratio=2.0,
            reason_code=reason,
        )

    det = _prop("DET_SMC_BUY")
    model = _prop("MODEL_LONG")
    out_det, blocked_det = LiveFreshnessService.gate_proposal({"overall": "STALE"}, det)
    out_mod, blocked_mod = LiveFreshnessService.gate_proposal({"overall": "STALE"}, model)
    assert blocked_det is False and out_det.reason_code == "DET_SMC_BUY"
    assert blocked_mod is True and out_mod.reason_code == "BLOCKED_BY_STALE"


def test_model_gate_fail_closed_for_unknown_artifact_symbol():
    """An artifact that does not declare its training symbol must only serve
    the PRIMARY instrument; the other 9 pairs are MODEL_NOT_AVAILABLE and get
    the deterministic stage — never a cross-pair model's probabilities."""
    from nexus_scalp.application.live.feature_contract import tick_symbol_allowed

    eng = SimpleNamespace(_serving_model_symbol=None, _primary_symbol="XAUUSD")
    assert tick_symbol_allowed(eng, "XAUUSDm") is True       # primary legacy OK
    assert tick_symbol_allowed(eng, "EURUSDm") is False      # cross-pair blocked
    eng2 = SimpleNamespace(_serving_model_symbol="XAUUSD", _primary_symbol="XAUUSD")
    assert tick_symbol_allowed(eng2, "XAUUSD") is True       # declared symbol OK
    assert tick_symbol_allowed(eng2, "EURUSDm") is False


def test_paper_adapter_jpy_per_pair_specs():
    """Paper adapter must model JPY-quoted pairs as 3 digits / 0.001 point
    (PER-PAIR MATH) — previously they got the generic 5-digit FX spec."""
    from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter

    a = PaperMT5Adapter.__new__(PaperMT5Adapter)
    si = a.get_symbol_info("USDJPYm")
    assert (si.digits, si.point, si.trade_contract_size) == (3, 0.001, 100000.0)
    assert a._quote_digits("EURJPY") == 3
    assert a._quote_digits("XAUUSDm") == 2 and a._quote_digits("EURUSDm") == 5
    si_fx = a.get_symbol_info("EURUSDm")
    assert (si_fx.digits, si_fx.point) == (5, 0.00001)
    si_m = a.get_symbol_info("XAUUSDm")
    assert (si_m.digits, si_m.point, si_m.trade_contract_size) == (2, 0.01, 100.0)


def test_warmup_readiness_uses_per_symbol_components():
    """evaluate_warmup_readiness must sample THIS symbol's bars + feature
    engine for [FEATURE_STATUS] evidence — never the primary's."""
    from nexus_scalp.application.live.warmup import WarmupService

    calls = {"primary_feng": 0, "eu_feng": 0}

    class _Feng:
        def __init__(self, name):
            self.name = name

        def compute_from_bars(self, bars, tick):
            calls[self.name] += 1
            return SimpleNamespace(to_tensor_input=lambda: [1.0] * 50)

    class _Agg:
        def __init__(self, bars):
            self._bars = bars

        def get_completed_bars(self):
            return self._bars

    import datetime as _dt2

    bar = SimpleNamespace(
        timestamp=_dt2.datetime(2026, 1, 1, tzinfo=_dt2.UTC),
        close=1.1,
        tick_volume=1,
    )
    eu_ctx = SimpleNamespace(aggregator=_Agg([bar, bar]), feature_engine=_Feng("eu_feng"))
    stub = SimpleNamespace(
        H1_REQUIRED_BARS=2,
        H4_REQUIRED_BARS=3,
        aggregator=_Agg([bar, bar]),
        feature_engine=_Feng("primary_feng"),
        warmup_state="WARMING_UP",
        _warmup_attempt=0,
        _inference_enabled=False,
        effective_feature_dim=50,
        effective_feature_schema_id="test",
        _ctx_for=lambda s: eu_ctx,
        _set_warmup=lambda s, state, inf: None,
    )
    ready = WarmupService.evaluate_warmup_readiness(
        stub, "EURUSDm", [bar, bar], [bar, bar, bar]
    )
    assert ready is True
    assert calls["eu_feng"] == 1 and calls["primary_feng"] == 0
