"""Interlink: MultiInstrumentScanner -> LiveEngine runtime (mission §4/§5/§7).

Wires the real multi-instrument scanner into the engine's per-cycle runtime:

- ``govern_universe``: broker-catalogue discovery -> audited, bounded union of
  eligible instruments into ``execution.enabled_symbols`` AND the live
  ``signal_policy.enabled_symbols`` (supersedes the XAUUSD-only operator
  ruling with an explicit, logged operator-visible change; the policy gate
  itself is never bypassed — MORE symbols become eligible, nothing else).
- ``scan_and_feed``: bounded-concurrency tick refresh for every eligible
  instrument, then each fresh tick is fed through the EXISTING per-tick path
  (``LiveEngine._process_tick_pipeline``) — the central RiskEngine and
  OrderManager remain the ONLY execution authority.
- Latency metrics (honest labels): scan cycle ms, per-symbol scan ms, per-
  symbol pipeline ms (composite tick->decision->dispatch), queue depth,
  stale/dropped counts. No stage-level claims without stage-level timers.

Failure policy: a scanner/feed failure logs an ERROR and the cycle returns the
failure in its report — it NEVER fabricates ticks and NEVER blocks position
management of existing trades.
"""

from __future__ import annotations

import time
from datetime import UTC
from typing import Any

from nexus_scalp.application.live.multi_scanner import MultiInstrumentScanner


def build_scanner(engine: Any, **kwargs: Any) -> MultiInstrumentScanner:
    adapter = getattr(engine, "adapter", None) or getattr(engine, "mt5_adapter", None)
    # SECTION 1 (2026-12-22, master mandate D): the scanner enumerates the
    # BROKER CATALOGUE. `execution.enabled_symbols` is an explicit OPERATOR
    # SCOPE (empty = no restriction, the default); a non-empty scope is
    # applied LOUDLY in discovery (OPERATOR_RESTRICTED + WARN + report).
    # The historical hardcoded 9-pair allowlist and the
    # max_instruments=len(allowlist) cap are REMOVED — the hard cap is
    # `multi_symbol.max_instruments` (configurable, default 512).
    from nexus_scalp.application.live.feature_contract import symbols_match
    from nexus_scalp.application.live.multi_symbol import owner_universe, probe_broker_spelling

    cfg = getattr(engine, "config", None)
    scope: list[str] = []
    for sym in owner_universe(cfg):
        # Empirically resolve the spelling the terminal serves (EURUSDm-style)
        # and suffix-fold dedupe so one scope entry never appears twice.
        resolved = probe_broker_spelling(adapter, str(sym))
        if any(symbols_match(resolved, a) for a in scope):
            continue
        scope.append(resolved)
    kwargs.setdefault("allowlist", scope or None)
    try:
        max_instruments = int(getattr(getattr(cfg, "multi_symbol", None), "max_instruments", 512) or 512)
    except Exception:
        max_instruments = 512
    kwargs.setdefault("max_instruments", max_instruments)
    scanner = MultiInstrumentScanner(adapter, **kwargs)
    load = getattr(scanner, "load", None)
    try:
        import os

        reg_path = os.environ.get("NEXUS_SCANNER_REGISTRY", "artifacts/scanner_registry.json")
        if callable(load):
            load(reg_path)
    except Exception:
        pass
    return scanner


def govern_universe(engine: Any, scanner: MultiInstrumentScanner) -> dict[str, Any]:
    """Resolve the ACTIVE universe from the broker catalogue.

    SECTION 1 (2026-12-22, master mandate D): the active universe is the
    DYNAMIC broker catalogue, filtered only by structural eligibility and
    the explicit operator scope (``execution.enabled_symbols`` at boot;
    empty = no restriction). Discovery expands to everything the broker
    serves — never shrunk to a static list, and gold/XAUUSD is never
    excluded by historical configuration. Out-of-scope instruments are
    excluded LOUDLY (``OPERATOR_RESTRICTED`` + report). The resolved
    universe is written back to ``execution.enabled_symbols`` (the
    established D-34 ticket-matching contract: canonicals + broker
    spellings) and injected into the policy symbol gate. Returns the
    discovery report plus the universe diff.
    """

    from nexus_scalp.application.live.feature_contract import symbols_match

    rep = scanner.discover()
    exec_cfg = getattr(getattr(engine, "config", None), "execution", None)
    scope = [str(s) for s in (getattr(exec_cfg, "enabled_symbols", None) or [])]
    admitted: dict[str, str] = {}  # canonical -> broker spelling
    restricted: dict[str, str] = {}
    for name, st in sorted(scanner.registry.items()):
        if not getattr(st, "eligible", False):
            continue
        canon = str(getattr(st, "canonical", "") or name)
        if scope and not any(symbols_match(canon, s) or symbols_match(name, s) for s in scope):
            # LOUD operator scope — never silent.
            restricted[name] = "OPERATOR_RESTRICTED"
            continue
        if any(symbols_match(canon, k) or symbols_match(name, v) for k, v in admitted.items()):
            continue
        admitted[canon] = name
    canonicals = sorted(admitted.keys())[: scanner.max_instruments]
    # Write-back list = canonicals + their broker spellings (the D-34
    # ticket-matching contract; fold-consistent, one instrument one entry).
    universe = sorted({*canonicals, *(admitted[c] for c in canonicals)})
    before = list(getattr(exec_cfg, "enabled_symbols", []) or []) if exec_cfg else []
    try:
        if exec_cfg is not None:
            exec_cfg.enabled_symbols = universe  # resolved ACTIVE universe (D-34 contract)
            exec_cfg.active_universe = universe
    except Exception:
        pass
    policy = getattr(engine, "signal_policy", None)
    if policy is not None:
        # The policy symbol gate now admits the broker-resolved universe —
        # this is where the historical XAUUSD-only reversion is prevented.
        policy.enabled_symbols = list(universe)
    try:
        audit = getattr(engine, "audit", None)
        log_fn = getattr(audit, "log_event", None) or getattr(audit, "record_event", None)
        if callable(log_fn):
            log_fn(
                "scanner_universe_governed",
                f"catalogue={rep.get('summary', {}).get('candidates_count', rep.get('discovered', '?'))} "
                f"eligible={rep.get('summary', {}).get('eligible_count', rep.get('eligible', '?'))} "
                f"restricted={len(restricted)} active={universe}",
            )
    except Exception:
        pass
    return {
        **rep,
        "universe_before": before,
        "universe_after": universe,
        "admitted_map": admitted,
        "approved_universe": canonicals,
        "active_universe": universe,
        "scope": scope,
        "scope_source": "execution.enabled_symbols" if scope else None,
        "restricted": restricted,
    }


def scan_period_ms(engine: Any, *, now: float | None = None) -> float:
    """Adaptive scan cadence — faithful port of the reference's
    UpdateScanPeriod (SCAN_SLOW_MS 1000 idle / SCAN_FAST_MS 250 when an armed
    candidate is near trigger, SCAN_APPROACH_ATR=1.0). Our candidate analog:
    a deterministic signal raised within its dup-TTL window, or a proposal
    record from the current scan window -> approach -> fast."""
    exec_cfg = getattr(getattr(engine, "config", None), "execution", None)
    ms_cfg = getattr(exec_cfg, "multi_symbol", None)
    slow = float(getattr(ms_cfg, "scan_interval_ms", 1000) or 1000)
    fast = float(getattr(ms_cfg, "scan_fast_ms", 250) or 250)
    now = now if now is not None else time.time()
    approach = False
    contexts = getattr(engine, "_symbol_contexts", None) or {}
    for ctx in contexts.values():
        det = getattr(ctx, "det_engine", None)
        last_sig = getattr(det, "_last_signal", None)
        if isinstance(last_sig, dict) and last_sig:
            if now - max(last_sig.values()) < 300.0:  # dup-TTL window
                approach = True
                break
    return fast if approach else slow


async def scan_and_feed(
    engine: Any, scanner: MultiInstrumentScanner, *, account: Any = None
) -> dict[str, Any]:
    """One scanner cycle + per-symbol feed through the real tick pipeline."""
    adapter = getattr(engine, "adapter", None) or getattr(engine, "mt5_adapter", None)
    raw_ticks: dict[str, Any] = {}

    def fetch(sym: str) -> Any:
        # The real adapters expose get_last_tick (the runtime loop polls with
        # it); the other names are compatibility fallbacks.
        fn = (
            getattr(adapter, "get_last_tick", None)
            or getattr(adapter, "get_broker_tick", None)
            or getattr(adapter, "get_tick", None)
        )
        t = fn(sym) if callable(fn) else None
        if t is not None:
            raw_ticks[sym] = t
        return t

    report = await scanner.scan_cycle(fetch)

    if account is None:
        for getter in ("get_account_snapshot", "get_account_info"):
            snap = getattr(adapter, getter, None)
            try:
                account = snap() if callable(snap) else None
            except Exception:
                account = None
            if account is not None:
                break
    if account is None:
        account = getattr(engine, "_account_snapshot", None) or getattr(engine, "account", None)

    feed = {"fed": 0, "skipped_no_account": 0, "errors": {}, "pipeline_ms": {}}
    pipeline = getattr(engine, "_process_tick_pipeline", None)
    if not callable(pipeline):
        report["feed"] = {"error": "NO_TICK_PIPELINE"}
        return report
    if account is None:
        feed["skipped_no_account"] = len(scanner.eligible_symbols())

    for sym in scanner.eligible_symbols():
        st = scanner.registry[sym]
        raw = raw_ticks.get(sym)
        t = st.last_tick or {}
        tick = raw if (raw is not None and hasattr(raw, "symbol")) else _make_tick(sym, t)
        if tick is None or account is None:
            continue
        t0 = time.perf_counter()
        try:
            pipeline(tick, account)
            feed["fed"] += 1
        except Exception as exc:
            feed["errors"][sym] = f"{type(exc).__name__}: {exc}"
        feed["pipeline_ms"][sym] = round((time.perf_counter() - t0) * 1000.0, 2)

    report["feed"] = feed
    return report


def _make_tick(sym: str, t: dict[str, Any]) -> Any:
    bid, ask = t.get("bid"), t.get("ask")
    if bid is None or ask is None:
        return None
    try:
        from datetime import datetime

        from nexus_scalp.market_data.contracts import TickData  # type: ignore

        return TickData(
            symbol=sym,
            timestamp=t.get("ts") or datetime.now(UTC),
            bid=float(bid),
            ask=float(ask),
            volume=0,
        )
    except Exception:
        pass
    try:
        from nexus_scalp.signals.policy import TickData  # type: ignore

        return TickData(symbol=sym, timestamp=t.get("ts"), bid=float(bid), ask=float(ask), volume=0)
    except Exception:
        return {"symbol": sym, "bid": bid, "ask": ask, "timestamp": t.get("ts")}
