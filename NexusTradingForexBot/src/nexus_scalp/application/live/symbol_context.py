"""Per-symbol isolated market-processing context (multi-symbol mandate §4.1).

Mirrors the reference EA's ``SymCtx`` struct (EliteLiquidityScalper_Pro_v3_
MultiSymbol_v501.mq5:4600) translated to the Python runtime: every approved
instrument owns its OWN bars, features, regime, warmup, tick dedup and scan
status. EURUSD must never inherit GBPUSD's candles, regime or warmup.

Shared (central, never duplicated): RiskEngine, OrderManager, SignalPolicy
whitelist, audit, account state. This module is state-only — it never
executes orders and never touches the broker.

Per-symbol processing services are lazily created on first tick so a
9-pair universe pays only for what the broker actually delivers.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class BrokerSpec:
    """Cached broker specification for one instrument (SymCtx spec fields).

    Read once from adapter.get_symbol_info; refreshed when the adapter
    reports a repair. Values drive lot math, tick-size alignment and the
    spread filter — never guessed.
    """

    point: float = 0.0
    digits: int = 0
    tick_size: float = 0.0
    contract_size: float = 0.0
    volume_min: float = 0.0
    volume_max: float = 0.0
    volume_step: float = 0.0
    stops_level: int = 0
    freeze_level: int = 0
    trade_contract_size_ok: bool = False
    source: str = "UNSET"

    @classmethod
    def from_symbol_info(cls, info: Any) -> BrokerSpec:
        def _f(name: str) -> float:
            v = getattr(info, name, 0.0)
            try:
                return float(v or 0.0)
            except Exception:
                return 0.0

        def _i(name: str) -> int:
            try:
                return int(getattr(info, name, 0) or 0)
            except Exception:
                return 0

        return cls(
            point=_f("point"),
            digits=_i("digits"),
            tick_size=_f("tick_size") or _f("trade_tick_size"),
            contract_size=_f("contract_size") or _f("trade_contract_size"),
            volume_min=_f("volume_min"),
            volume_max=_f("volume_max") or 100.0,
            volume_step=_f("volume_step") or 0.01,
            stops_level=_i("stops_level"),
            freeze_level=_i("freeze_level"),
            trade_contract_size_ok=True,
            source="adapter.get_symbol_info",
        )


@dataclass
class SymbolScanStatus:
    """Observable per-symbol scan state for the dashboard/ops monitor.

    Real values only. ``last_decision_reason`` keeps the honest rejection
    chain visible per instrument (NO_TICK / FEATURES_NOT_READY /
    HTF_WARMUP_INCOMPLETE / MODEL_NOT_AVAILABLE / SYMBOL_NOT_ENABLED /
    PROBS_UNAVAILABLE_DEGRADED / NO_TRADE ...).
    """

    symbol: str
    approved: bool = True
    broker_symbol: str = ""
    feed_status: str = "NO_TICK"  # NO_TICK | LIVE | STALE | CLOSED
    last_tick_ts: float = 0.0
    tick_age_sec: float = float("inf")
    bid: float = 0.0
    ask: float = 0.0
    spread_pts: float = 0.0
    bars_m1: int = 0
    features_status: str = "NOT_STARTED"
    warmup_state: str = "WARMING_UP"
    #: SECTION 06 (S6-1): truth-stamped by the pipeline — MODEL_AVAILABLE
    #  (a model serves THIS instrument), MODEL_NOT_AVAILABLE (no model /
    #  inference disabled — the deterministic stage runs instead),
    #  MODEL_DEGRADED (the serving model raised on the last attempt).
    model_status: str = "MODEL_NOT_AVAILABLE"
    last_inference_ts: float = 0.0
    last_decision: str = ""
    last_decision_reason: str = ""
    decisions_total: int = 0
    buy_total: int = 0
    sell_total: int = 0
    no_trade_total: int = 0
    blocked_total: int = 0
    pipeline_errors: int = 0
    last_error: str = ""
    last_pass_ms: float = 0.0

    def snapshot(self) -> dict[str, Any]:
        # SECTION 04 (S4-9): age and staleness are DERIVED from the real last
        # tick stamp at read time — never a stale cached 0.0. A feed that has
        # gone quiet is reported STALE (30s, the adapter tick-staleness law),
        # never presented as LIVE.
        age: float = float("inf")
        if self.last_tick_ts > 0:
            age = max(0.0, time.time() - float(self.last_tick_ts))
        status = self.feed_status
        if status == "LIVE" and age > 30.0:
            status = "STALE"
        return {
            "symbol": self.symbol,
            "approved": self.approved,
            "broker_symbol": self.broker_symbol,
            "feed_status": status,
            "tick_age_sec": (round(age, 2) if age != float("inf") else None),
            "bid": self.bid,
            "ask": self.ask,
            "spread_pts": round(self.spread_pts, 2),
            "bars_m1": self.bars_m1,
            "features_status": self.features_status,
            "warmup_state": self.warmup_state,
            "model_status": self.model_status,
            "last_decision": self.last_decision,
            "last_decision_reason": self.last_decision_reason,
            "decisions_total": self.decisions_total,
            "buy_total": self.buy_total,
            "sell_total": self.sell_total,
            "no_trade_total": self.no_trade_total,
            "blocked_total": self.blocked_total,
            "pipeline_errors": self.pipeline_errors,
            "last_error": self.last_error,
            "last_pass_ms": round(self.last_pass_ms, 2),
        }


@dataclass
class SymbolContext:
    """One instrument's fully isolated market-processing state.

    Owns (mandate §4.1): BarAggregator, feature state, MarketRegimeClassifier,
    tick dedup, feed epoch, warmup status, inference state, decision history.
    The primary symbol's context REUSES the engine's existing instances so the
    single-symbol behavior is byte-identical (regression-safe refactor).
    """

    symbol: str
    aggregator: Any
    feature_engine: Any
    regime_classifier: Any
    broker_spec: BrokerSpec = field(default_factory=BrokerSpec)
    #: Raw adapter SymbolInfo for THIS instrument (PER-PAIR MATH): risk
    #: sizing / position management must use the proposal's own symbol specs
    #: (digits, contract_size, volume limits), never the primary's.
    symbol_info: Any = None
    scan: SymbolScanStatus = field(default_factory=lambda: SymbolScanStatus(symbol=""))
    # Warmup / inference gate state — PER SYMBOL (EURUSD must not be "warm"
    # because XAUUSD has H1/H4 history).
    warmup_state: str = "WARMING_UP"
    inference_enabled: bool = False
    # Tick dedup + feed epoch (SymCtx lastM1Bar/newM1 pattern).
    last_tick_id: str = ""
    last_tick_ts: float = 0.0
    feed_epoch: int = 0
    tick_seq: int = 0
    # Deterministic strategy state (MQL5 port): last signal ts per direction
    # for duplicate-signal prevention.
    last_signal_ts: float = 0.0
    last_signal_dir: int = 0
    last_regime_state: Any = None
    #: Deterministic SMC strategy engine (MQL5 port) — per symbol, lazy.
    det_engine: Any = None
    created_at: float = field(default_factory=time.time)
    #: SECTION 04 (S4-2): per-instrument liquidity governor (the 70D
    #: liquidity block + causal gate must come from THIS instrument's bars —
    #: never another symbol's last warm). Primary ctx reuses the engine's
    #: instance; created lazily per instrument.
    liquidity_governor: Any = None
    #: SECTION 04 (S4-4): per-instrument rolling retrain/feature records.
    #: The primary ctx SHARES the engine deque object (legacy readers keep
    #: working byte-identically); other instruments own isolated buffers so
    #: gold records can never mix into EURUSD training/radar state.
    rolling_feature_records: Any = None
    #: SECTION 04 (S4-10): per-instrument feed-epoch tracker (reconnect
    #: replay shield). Connection epochs fan out to every tracker.
    feed_tracker: Any = None
    #: SECTION 04 (S4-1): identity alignment performed at first contact
    #: (broker spelling known) — one-shot flag.
    identity_aligned: bool = False

    def __post_init__(self) -> None:
        self.scan.symbol = self.symbol
        self.scan.warmup_state = self.warmup_state

    def mark_tick(self, tick: Any) -> bool:
        """Dedup one tick. Returns True when this is a NEW tick for the symbol."""
        tid = f"{getattr(tick, 'timestamp', '')}|{getattr(tick, 'bid', '')}|{getattr(tick, 'ask', '')}"
        if tid == self.last_tick_id:
            return False
        self.last_tick_id = tid
        self.tick_seq += 1
        ts = getattr(tick, "timestamp", None)
        try:
            self.last_tick_ts = float(ts.timestamp()) if ts is not None else time.time()
        except Exception:
            self.last_tick_ts = time.time()
        self.scan.last_tick_ts = self.last_tick_ts
        self.scan.tick_age_sec = 0.0
        self.scan.bid = float(getattr(tick, "bid", 0.0) or 0.0)
        self.scan.ask = float(getattr(tick, "ask", 0.0) or 0.0)
        # SECTION 04 (S4-9): the feed observability vocabulary is LIVE data,
        # not a dead default — a processed tick is proof of LIFE at this stamp.
        self.scan.feed_status = "LIVE"
        if self.scan.ask > 0 and self.scan.bid > 0 and self.broker_spec.point > 0:
            self.scan.spread_pts = (self.scan.ask - self.scan.bid) / self.broker_spec.point
        return True

    def sync_warmup(self, state: str, inference_enabled: bool) -> None:
        self.warmup_state = state
        self.inference_enabled = inference_enabled
        self.scan.warmup_state = state
