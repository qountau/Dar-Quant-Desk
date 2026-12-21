"""Trading-floor REST API — /api/agents/* (authenticated via X-NSE-Token / Bearer).

Every response carries provenance metadata (source / generated_at /
freshness_seconds) and, when real data is missing, a structured error:

    {"ok": false, "error": "MT5_NOT_CONNECTED" | "NO_DATA" |
     "AI_PROVIDER_NOT_CONFIGURED" | "NEWS_NOT_INGESTED", ...}

Mounted by web.server.create_app via install_agents_router().
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from nexus_scalp.agents.contracts import ErrorCodes, error_envelope
from nexus_scalp.web.auth import require_web_auth

_floor_cache: dict[str, Any] = {}


def get_floor():
    """Lazy singleton TradingFloor (own DB path via NEXUS_TRADING_FLOOR_DB)."""
    if "floor" not in _floor_cache:
        from nexus_scalp.agents.orchestrator import TradingFloor
        _floor_cache["floor"] = TradingFloor()
    return _floor_cache["floor"]


class SetupIn(BaseModel):
    symbol: str
    side: str = Field(pattern="^(BUY|SELL)$")
    entry: float
    sl: float
    tp: float
    setup_id: str | None = None
    lots: float | None = None


def install_agents_router(app) -> None:
    router = APIRouter(prefix="/api/agents", tags=["trading-floor"],
                       dependencies=[Depends(require_web_auth)])

    # ---- health / connection -------------------------------------------
    @router.get("/mt5/health")
    def mt5_health():
        floor = get_floor()
        st = floor.gateway.status
        return {
            "ok": st.connected,
            "source": st.source,
            "generated_at": __import__("nexus_scalp.agents.contracts", fromlist=["now_iso"]).now_iso(),
            "freshness_seconds": None,
            "data": {
                "connected": st.connected,
                "mode": st.mode,
                "detail": st.detail,
                "platform": __import__("sys").platform,
                "live_arming_enabled": False,
                "engine_mode": "PAPER/SHADOW",
            },
            **({} if st.connected else {
                "error": ErrorCodes.MT5_NOT_CONNECTED, "detail": st.detail}),
        }

    @router.get("/floor/overview")
    def floor_overview():
        floor = get_floor()
        events = floor.store.query(
            "SELECT * FROM tf_events ORDER BY id DESC LIMIT 30")
        return {
            "ok": True,
            "source": "DB_RECORDED",
            "generated_at": __import__("nexus_scalp.agents.contracts", fromlist=["now_iso"]).now_iso(),
            "freshness_seconds": None,
            "data": {
                "gateway": floor.gateway.status.as_dict(),
                "watchlist": floor.scanner.watchlist,
                "recent_events": events,
            },
        }

    # ---- AGENT 1: scanner ----------------------------------------------
    @router.get("/scanner/opportunities")
    def scanner_opportunities(limit: int = 25, run: bool = False):
        floor = get_floor()
        if run:
            return floor.scanner.run()
        rows = floor.store.query(
            "SELECT * FROM tf_opportunities ORDER BY id DESC LIMIT ?", (limit,))
        if not rows:
            return error_envelope(
                ErrorCodes.NO_DATA,
                "scanner has not run yet — call POST /api/agents/floor/run or "
                "GET .../opportunities?run=true (requires live/paper bars)",
                extra={"table": "tf_opportunities"})
        from nexus_scalp.agents.contracts import SOURCE_DB_RECORDED, envelope, age_seconds
        return envelope({"opportunities": rows}, source=SOURCE_DB_RECORDED,
                        freshness_seconds=age_seconds(rows[0].get("ts_utc")))

    # ---- AGENT 2: analyst ------------------------------------------------
    @router.get("/analyst/setups")
    def analyst_setups(limit: int = 25, run: bool = False):
        floor = get_floor()
        if run:
            return floor.analyst.run()
        rows = floor.store.query(
            "SELECT * FROM tf_setups ORDER BY id DESC LIMIT ?", (limit,))
        if not rows:
            return error_envelope(
                ErrorCodes.NO_DATA,
                "analyst has not run yet — POST /api/agents/floor/run first",
                extra={"table": "tf_setups"})
        import json as _json
        from nexus_scalp.agents.contracts import SOURCE_DB_RECORDED, envelope, age_seconds
        out = []
        for r in rows:
            r = dict(r)
            r["evidence"] = _json.loads(r.get("evidence") or "{}")
            out.append(r)
        return envelope({"setups": out, "ai_provider":
                         out[0].get("ai_provider") if out else "NOT_CONFIGURED"},
                        source=SOURCE_DB_RECORDED,
                        freshness_seconds=age_seconds(out[0].get("ts_utc") if out else None))

    # ---- AGENT 3: research -----------------------------------------------
    @router.get("/research/context")
    def research_context(limit: int = 20):
        return get_floor().research.context(limit=limit)

    # ---- AGENT 4: risk ----------------------------------------------------
    @router.get("/risk/checks")
    def risk_checks():
        return get_floor().risk.checks()

    @router.post("/risk/validate")
    def risk_validate(setup: SetupIn):
        return get_floor().risk.validate(setup.model_dump())

    # ---- AGENT 5: executor -------------------------------------------------
    @router.get("/executor/orders")
    def executor_orders(limit: int = 50):
        return get_floor().executor.orders(limit=limit)

    @router.get("/executor/fills")
    def executor_fills(limit: int = 50):
        return get_floor().executor.fills(limit=limit)

    # ---- AGENT 6: portfolio + learning --------------------------------------
    @router.get("/portfolio/summary")
    def portfolio_summary():
        return get_floor().monitor.portfolio_summary()

    @router.get("/learning/summary")
    def learning_summary():
        return get_floor().monitor.learning_summary()

    # ---- events + orchestration ----------------------------------------------
    @router.get("/events")
    def events(limit: int = 60):
        from nexus_scalp.agents.contracts import SOURCE_DB_RECORDED, envelope
        rows = get_floor().store.query(
            "SELECT * FROM tf_events ORDER BY id DESC LIMIT ?", (limit,))
        return envelope({"events": rows}, source=SOURCE_DB_RECORDED)

    @router.post("/floor/run")
    def floor_run(execute: bool = True):
        return get_floor().run_pass(execute=execute)

    app.include_router(router)
