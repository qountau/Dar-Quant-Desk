"""Multi-symbol instrument monitoring API (mandate §11 — real states only).

Surfaces each approved instrument's isolated scan status: feed, spread, bars,
warmup, model availability, last decision + its honest reason, per-symbol
error counts. Everything is read from the live engine's SymbolContext state —
never fabricated, structured errors when the engine or a context is absent.

Envelope contract (web/api_v1/common.py): ``ok(request, data)`` and
``fail(request, code, message=...)`` take the FastAPI ``request`` FIRST.
Handlers are wrapped so this router can never return an unhandled 500.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from nexus_scalp.web.api_v1.common import (
    fail,
    fail_internal_logged,
    get_engine,
    ok,
    utc_now_iso,
)

router = APIRouter(prefix="/api/v1/multi-symbol", tags=["multi-symbol"])


@router.get("/status")
def multi_symbol_status(request: Request) -> Any:
    try:
        engine = get_engine(request)
        if engine is None:
            return fail(
                request,
                "RESOURCE_UNAVAILABLE",
                message="ENGINE_NOT_ATTACHED — start the engine (nse run); "
                "this endpoint reads live runtime state only",
            )
        cfg = getattr(getattr(engine, "config", None), "execution", None)
        from nexus_scalp.application.live.feature_contract import symbols_match

        approved: list[str] = []
        for s in getattr(cfg, "enabled_symbols", None) or []:
            if not any(symbols_match(str(s), a) for a in approved):
                approved.append(str(s))
        contexts = getattr(engine, "_symbol_contexts", {}) or {}
        # live universe verification (agent A): active universe ∩ broker-served,
        # suffix-tolerant. SECTION 03 (E5): discover_universe expects a CONFIG
        # (it reads execution.enabled_symbols as the operator scope) — the old
        # call passed the approved NAMES LIST, which silently reduced every
        # check to "no scope" and lost the restriction semantics.
        try:
            from nexus_scalp.application.live.multi_symbol import discover_universe

            adapter = getattr(engine, "adapter", None) or getattr(engine, "mt5_adapter", None)
            universe_check = discover_universe(adapter, getattr(engine, "config", None))
        except Exception as exc:  # honest degraded state, never fabricated
            universe_check = {"error": f"{type(exc).__name__}: {exc}"}
        # SECTION 03 (E6): scanner/runtime reconciliation — counts come
        # STRAIGHT from the scanner registry and the last scan report so the
        # dashboard can never disagree with the runtime records.
        scanner = getattr(engine, "_multi_scanner", None)
        scanner_records: dict[str, Any] = {"available": False}
        if scanner is not None:
            registry = getattr(scanner, "registry", {}) or {}
            last_report = getattr(engine, "_multi_scanner_last_report", None) or {}
            scanner_records = {
                "available": True,
                "registered": len(registry),
                "eligible": sum(
                    1 for st in registry.values() if getattr(st, "eligible", False)
                ),
                "states": scanner.state_histogram()
                if hasattr(scanner, "state_histogram")
                else {},
                "last_cycle_ms": last_report.get("cycle_ms"),
                "last_queue_depth": last_report.get("queue_depth"),
                "last_scanned": last_report.get("scanned"),
                "last_stale": len(last_report.get("stale") or []),
            }
        instruments = []
        for sym in approved:
            ctx = contexts.get(sym)
            if ctx is None:
                for k, v in contexts.items():
                    if symbols_match(str(sym), str(k)):
                        ctx = v
                        break
            if ctx is None:
                instruments.append(
                    {
                        "symbol": sym,
                        "approved": True,
                        "feed_status": "NO_TICK",
                        "warmup_state": "NOT_STARTED",
                        "model_status": "MODEL_NOT_AVAILABLE",
                        "last_decision_reason": "NO_TICK (context not yet created)",
                    }
                )
                continue
            row = ctx.scan.snapshot()
            # SECTION 03 (E2/E6): merge the scanner lifecycle state for the
            # same instrument (fold-matched against the broker registry).
            if scanner is not None:
                for bname, st in (getattr(scanner, "registry", {}) or {}).items():
                    if symbols_match(str(sym), bname) or symbols_match(
                        str(sym), str(getattr(st, "canonical", ""))
                    ):
                        row["scanner_state"] = getattr(st, "state", None)
                        row["scanner_state_reason"] = getattr(st, "state_reason", None)
                        row["scanner_freshness_ts"] = getattr(st, "freshness_ts", None)
                        row["scanner_ineligible_reason"] = getattr(
                            st, "ineligible_reason", ""
                        )
                        break
            instruments.append(row)
        return ok(
            request,
            {
                "generated_at": utc_now_iso(),
                "mode": getattr(getattr(cfg, "mode", None), "value", None),
                "multi_symbol_enabled": bool(
                    getattr(getattr(cfg, "multi_symbol", None), "enabled", False)
                ),
                "deterministic_signals": bool(
                    getattr(getattr(cfg, "multi_symbol", None), "deterministic_signals", False)
                ),
                "primary_symbol": getattr(engine, "_primary_symbol", None),
                "approved_universe": approved,
                "contexts_alive": sorted(contexts.keys()),
                "universe_verification": universe_check,
                "scanner": scanner_records,
                "instruments": instruments,
                "provenance": "ENGINE_STATE_RECORDED",
            },
        )
    except Exception as exc:
        return fail_internal_logged(
            request, __import__("logging").getLogger(__name__), "multi_symbol.status", exc
        )


@router.get("/strategy/{symbol}")
def multi_symbol_strategy(symbol: str, request: Request) -> Any:
    try:
        engine = get_engine(request)
        if engine is None:
            return fail(request, "RESOURCE_UNAVAILABLE", message="ENGINE_NOT_ATTACHED")
        contexts = getattr(engine, "_symbol_contexts", {}) or {}
        ctx = contexts.get(str(symbol).upper()) or contexts.get(symbol)
        det = getattr(engine, "_last_det_record", None)
        payload: dict[str, Any] = {
            "generated_at": utc_now_iso(),
            "symbol": symbol,
            "scan": ctx.scan.snapshot() if ctx is not None else None,
            "deterministic_last_record": det if (det and det.get("symbol") == symbol) else None,
            "det_engine_state": (
                "ATTACHED"
                if (ctx is not None and getattr(ctx, "det_engine", None))
                else "NOT_ATTACHED"
            ),
            "provenance": "ENGINE_STATE_RECORDED",
        }
        return ok(request, payload)
    except Exception as exc:
        return fail_internal_logged(
            request, __import__("logging").getLogger(__name__), "multi_symbol.strategy", exc
        )
