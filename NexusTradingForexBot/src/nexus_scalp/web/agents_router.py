"""Trading-floor REST API — /api/agents/* (authenticated via X-NSE-Token / Bearer).

Every response carries provenance metadata (source / generated_at /
freshness_seconds) and, when real data is missing, a structured error:

    {"ok": false, "error": "MT5_NOT_CONNECTED" | "NO_DATA" |
     "AI_PROVIDER_NOT_CONFIGURED" | "NEWS_NOT_INGESTED", ...}

Mounted by web.server.create_app via install_agents_router().
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from nexus_scalp.agents.contracts import ErrorCodes, envelope, error_envelope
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
    owner_override: bool = False  # explicit, logged owner override (default off)


class ModeIn(BaseModel):
    mode: str
    confirm_phrase: str | None = None
    approve_fingerprint: bool = False


class BacktestIn(BaseModel):
    symbol: str
    strategy: str = "F7_BREAKOUT_RETEST"
    timeframe: str = "M5"
    bars: int = 1000
    cost_pips: float | None = None


def install_agents_router(app) -> None:
    router = APIRouter(
        prefix="/api/agents", tags=["trading-floor"], dependencies=[Depends(require_web_auth)]
    )

    # ---- health / connection -------------------------------------------
    @router.get("/mt5/health")
    def mt5_health():
        floor = get_floor()
        st = floor.gateway.status
        return {
            "ok": st.connected,
            "source": st.source,
            "generated_at": __import__(
                "nexus_scalp.agents.contracts", fromlist=["now_iso"]
            ).now_iso(),
            "freshness_seconds": None,
            "data": {
                "connected": st.connected,
                "mode": st.mode,
                "detail": st.detail,
                "platform": __import__("sys").platform,
                "live_arming_enabled": False,
                "engine_mode": "PAPER/SHADOW",
            },
            **(
                {} if st.connected else {"error": ErrorCodes.MT5_NOT_CONNECTED, "detail": st.detail}
            ),
        }

    @router.get("/floor/agent-status")
    def floor_agent_status():
        """SECTION 11 (S11-2): TRUE per-agent execution evidence derived from
        the append-only tf_events journal — never hardcoded health. An agent
        that has never executed reports NEVER_RAN honestly."""
        from nexus_scalp.agents.operations import agent_execution_status
        from nexus_scalp.agents.contracts import envelope

        floor = get_floor()
        return envelope(agent_execution_status(floor.store), source="DB_RECORDED")

    @router.get("/floor/overview")
    def floor_overview():
        floor = get_floor()
        events = floor.store.query("SELECT * FROM tf_events ORDER BY id DESC LIMIT 30")
        return {
            "ok": True,
            "source": "DB_RECORDED",
            "generated_at": __import__(
                "nexus_scalp.agents.contracts", fromlist=["now_iso"]
            ).now_iso(),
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
            "SELECT * FROM tf_opportunities ORDER BY id DESC LIMIT ?", (limit,)
        )
        if not rows:
            return error_envelope(
                ErrorCodes.NO_DATA,
                "scanner has not run yet — call POST /api/agents/floor/run or "
                "GET .../opportunities?run=true (requires live/paper bars)",
                extra={"table": "tf_opportunities"},
            )
        from nexus_scalp.agents.contracts import SOURCE_DB_RECORDED, age_seconds, envelope

        return envelope(
            {"opportunities": rows},
            source=SOURCE_DB_RECORDED,
            freshness_seconds=age_seconds(rows[0].get("ts_utc")),
        )

    # ---- AGENT 2: analyst ------------------------------------------------
    @router.get("/analyst/setups")
    def analyst_setups(limit: int = 25, run: bool = False):
        floor = get_floor()
        if run:
            return floor.analyst.run()
        rows = floor.store.query("SELECT * FROM tf_setups ORDER BY id DESC LIMIT ?", (limit,))
        if not rows:
            return error_envelope(
                ErrorCodes.NO_DATA,
                "analyst has not run yet — POST /api/agents/floor/run first",
                extra={"table": "tf_setups"},
            )
        import json as _json

        from nexus_scalp.agents.contracts import SOURCE_DB_RECORDED, age_seconds, envelope

        out = []
        for r in rows:
            row = dict(r)
            row["evidence"] = _json.loads(r.get("evidence") or "{}")
            out.append(row)
        return envelope(
            {"setups": out, "ai_provider": out[0].get("ai_provider") if out else "NOT_CONFIGURED"},
            source=SOURCE_DB_RECORDED,
            freshness_seconds=age_seconds(out[0].get("ts_utc") if out else None),
        )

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
        return get_floor().risk.validate(setup.model_dump(), owner_override=setup.owner_override)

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

        rows = get_floor().store.query("SELECT * FROM tf_events ORDER BY id DESC LIMIT ?", (limit,))
        return envelope({"events": rows}, source=SOURCE_DB_RECORDED)

    # ---- market data (live bars/snapshot — replaces static candle/feed files) --
    @router.get("/market/bars")
    def market_bars(symbol: str = "EURUSD", timeframe: str = "M5", count: int = 250):
        floor = get_floor()
        bars = floor.gateway.bars(symbol, timeframe=timeframe, count=min(count, 5000))
        if not bars:
            st = floor.gateway.status
            return error_envelope(
                ErrorCodes.MT5_NOT_CONNECTED if not st.connected else ErrorCodes.NO_DATA,
                f"no bars for {symbol} {timeframe}: {st.detail}",
                extra={"symbol": symbol, "timeframe": timeframe},
            )
        from nexus_scalp.agents.contracts import envelope

        return envelope(
            {"symbol": symbol, "timeframe": timeframe, "bars": bars, "count": len(bars)},
            source=floor.gateway.status.source,
        )

    @router.get("/market/snapshot")
    def market_snapshot():
        floor = get_floor()
        st = floor.gateway.status
        if not st.connected:
            return error_envelope(
                ErrorCodes.MT5_NOT_CONNECTED,
                f"snapshot needs live ticks: {st.detail}",
                extra={"status": st.as_dict()},
            )
        from nexus_scalp.agents import ta as _ta
        from nexus_scalp.agents.contracts import envelope, now_iso

        syms = floor.scanner.watchlist
        out = {}
        for sym in syms:
            t = floor.gateway.tick(sym)
            if not t or t.get("bid") is None:
                continue
            bid, ask = float(t["bid"]), float(t.get("ask") or t["bid"])
            out[sym] = {
                "bid": bid,
                "ask": ask,
                "spread_pips": round((ask - bid) / _ta.display_pip(sym), 2),
                "point": _ta.display_pip(sym),
                "ts_utc": now_iso(),
            }
        if not out:
            return error_envelope(ErrorCodes.NO_DATA, "gateway returned no ticks")
        return envelope(
            {
                "symbols": out,
                "generated_utc": now_iso(),
                "data_class": "LIVE_TICK_FEED",
                "source_label": st.source,
            },
            source=st.source,
        )

    @router.get("/decisions/latest")
    def decisions_latest(limit: int = 25):
        floor = get_floor()
        rows = floor.store.query(
            "SELECT * FROM tf_risk_decisions ORDER BY id DESC LIMIT ?", (limit,)
        )
        if not rows:
            return error_envelope(
                ErrorCodes.NO_DATA, "no risk decisions recorded yet — run the floor"
            )
        import json as _json

        from nexus_scalp.agents.contracts import SOURCE_DB_RECORDED, envelope

        items = []
        for r in rows:
            sizing = _json.loads(r["sizing"] or "null")
            items.append(
                {
                    "instrument": r["symbol"],
                    "family": "LIVE_GATE",
                    "action": "APPROVE_FOR_PAPER"
                    if str(r["verdict"]).startswith("PASS")
                    else "REJECTED_BY_RULES",
                    "state": "READY_FOR_OWNER"
                    if r["verdict"] == "PASS"
                    else (
                        "PASS_WITH_UNVERIFIED"
                        if r["verdict"] == "PASS_WITH_UNVERIFIED"
                        else "NOT_READY"
                    ),
                    "stats": sizing or {},
                    "reason": r["verdict"],
                    "note": "",
                    "costs": "captured from live spread when gateway connected",
                    "origin": f"tf_risk_decisions#{r['id']}",
                    "buttons": ["APPROVE FOR PAPER", "DEFER", "REJECT"],
                }
            )
        return envelope(
            {
                "queue_meta": {
                    "generated_utc": rows[0]["ts_utc"],
                    "gate": "deterministic mandate rules",
                },
                "items": items,
            },
            source=SOURCE_DB_RECORDED,
        )

    @router.get("/report/daily")
    def report_daily():
        floor = get_floor()
        from nexus_scalp.agents.contracts import SOURCE_DB_RECORDED, envelope, now_iso

        reviews = floor.store.query("SELECT * FROM tf_daily_reviews ORDER BY id DESC LIMIT 1")
        events = floor.store.query("SELECT * FROM tf_events ORDER BY id DESC LIMIT 15")
        if not reviews and not events:
            return error_envelope(
                ErrorCodes.NO_DATA, "no daily-review/events yet — run `nexus agents daily-review`"
            )
        lines = [
            f"# DAILY INTELLIGENCE REPORT — {now_iso()} (generated from DB)",
            "",
            "## Daily review",
            "",
        ]
        if reviews:
            import json as _json

            m = _json.loads(reviews[0]["metrics"] or "{}")
            for k, v in m.items():
                lines.append(f"- **{k}**: {v}")
        else:
            lines.append("_no daily review has run yet (NO_DATA, not invented)_")
        lines += ["", "## Recent agent activity", ""]
        for e in events:
            lines.append(
                f"- `{e['ts_utc']}` **{e['agent']}/{e['action']}** — "
                f"{e['status']} {e.get('detail') or ''}"
            )
        return envelope({"markdown": "\n".join(lines)}, source=SOURCE_DB_RECORDED)

    # ---- execution mode switch (owner-controlled, mandate-gated) --------------
    @router.get("/execution/mode")
    def execution_mode_get():
        from nexus_scalp.agents import execution_mode as em

        floor = get_floor()
        return em.describe(floor.store, floor.gateway)

    @router.post("/execution/mode")
    def execution_mode_set(body: ModeIn):
        from nexus_scalp.agents import execution_mode as em

        floor = get_floor()
        return em.set_mode(
            floor.store,
            floor.gateway,
            floor.monitor,
            body.mode.upper(),
            body.confirm_phrase,
            body.approve_fingerprint,
        )

    # ---- BACKTEST LAB (real bars from MT5 when connected) --------------------
    @router.post("/backtest/run")
    def backtest_run(body: BacktestIn):
        from nexus_scalp.agents.backtest import run_backtest

        floor = get_floor()
        res = run_backtest(
            floor.gateway,
            body.symbol,
            body.strategy,
            body.timeframe,
            body.bars,
            body.cost_pips,
            store=floor.store,
        )
        if not res.get("ok"):
            return error_envelope(
                res.get("error", "INTERNAL_ERROR"), res.get("detail", "backtest failed")
            )
        return envelope(res, source=res.get("source"))

    @router.get("/backtest/results")
    def backtest_results(limit: int = 20):
        import json as _json

        from nexus_scalp.agents.contracts import SOURCE_DB_RECORDED, envelope

        rows = get_floor().store.query(
            "SELECT * FROM tf_backtests ORDER BY id DESC LIMIT ?", (limit,)
        )
        out = []
        for r in rows:
            out.append({**_json.loads(r["result_json"] or "{}"), "id": r["id"]})
        return envelope({"backtests": out}, source=SOURCE_DB_RECORDED)

    @router.post("/floor/run")
    def floor_run(execute: bool = True):
        return get_floor().run_pass(execute=execute)

    app.include_router(router)
