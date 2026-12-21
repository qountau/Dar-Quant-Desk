"""AGENT 6 — Monitor & Portfolio (positions, P&L, alerts) + learning summaries.

Input : real MT5/paper account state + DB-recorded fills/equity points.
Work  : track open positions & P&L, equity curve, exposure, drawdown; push
        alerts into tf_events; serve portfolio + learning summaries that are
        ALWAYS computed from DB rows — never from static files.
"""
from __future__ import annotations

import json
from typing import Any

from nexus_scalp.agents.contracts import (
    SOURCE_DB_RECORDED,
    SOURCE_PAPER_SIM,
    ErrorCodes,
    envelope,
    error_envelope,
    now_iso,
)


class MonitorPortfolioAgent:
    name = "monitor"

    def __init__(self, gateway, store):
        self.gateway = gateway
        self.store = store

    # ---- bookkeeping -----------------------------------------------------
    def record_snapshot(self) -> dict[str, Any]:
        """Append real position + equity rows for this run (called by orchestrator)."""
        acct = self.gateway.account_snapshot() or {}
        equity = _f(acct.get("equity"))
        balance = _f(acct.get("balance")) or equity
        positions = self.gateway.positions()

        floating = 0.0
        for p in positions:
            pnl = _f(p.get("profit") or p.get("floating_pnl") or p.get("pnl"))
            if pnl:
                floating += pnl
            self.store.execute(
                "INSERT INTO tf_positions(ts_utc, ticket, symbol, side, volume, entry,"
                " current, sl, tp, floating_pnl, source) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (now_iso(), str(p.get("ticket", "")), p.get("symbol"),
                 p.get("type") or p.get("side"), _f(p.get("volume")),
                 _f(p.get("price_open") or p.get("entry")), _f(p.get("price_current")),
                 _f(p.get("sl")), _f(p.get("tp")), pnl, SOURCE_PAPER_SIM),
            )

        if equity is not None:
            eq_rows = self.store.query(
                "SELECT equity FROM tf_equity ORDER BY id DESC LIMIT 200")
            peak = max([r["equity"] for r in eq_rows] + [equity])
            dd = max(0.0, (peak - equity) / peak * 100.0) if peak else 0.0
            self.store.execute(
                "INSERT INTO tf_equity(ts_utc, balance, equity, floating, drawdown_pct,"
                " source) VALUES (?,?,?,?,?,?)",
                (now_iso(), balance, equity, floating, dd, SOURCE_PAPER_SIM))

        self.store.event(self.name, "snapshot", "PASS",
                         f"{len(positions)} positions · equity={equity}")
        return {"positions": len(positions), "equity": equity, "floating": floating}

    def alert(self, level: str, message: str) -> None:
        self.store.event(self.name, f"alert:{level}", level.upper(), message)

    # ---- GET /api/agents/portfolio/summary -------------------------------
    def portfolio_summary(self) -> dict[str, Any]:
        eq = self.store.query("SELECT * FROM tf_equity ORDER BY id DESC LIMIT 500")
        fills = self.store.query("SELECT * FROM tf_fills ORDER BY id DESC LIMIT 500")
        if not eq and not fills:
            return error_envelope(
                ErrorCodes.NO_DATA,
                "no recorded equity/fills yet — the monitor journal fills once the "
                "gateway is connected and the floor runs",
                extra={"table_hint": ["tf_equity", "tf_fills"]},
            )

        equity_now = eq[0]["equity"] if eq else None
        balance_now = eq[0]["balance"] if eq else None
        peak = max((r["equity"] for r in eq), default=None)
        dd_now = eq[0]["drawdown_pct"] if eq else 0.0

        closed = [f for f in fills if f.get("status") == "CLOSED"]
        wins = [f for f in closed if (_f(f.get("realized_pnl")) or 0) > 0]
        total = len(closed)
        win_rate = round(len(wins) / total * 100.0, 2) if total else None
        realized = sum((_f(f.get("realized_pnl")) or 0.0) for f in closed)

        curve = [{"t": r["ts_utc"], "equity": r["equity"],
                  "drawdown_pct": r["drawdown_pct"]} for r in reversed(eq[-100:])]

        return envelope(
            {
                "balance": balance_now,
                "equity": equity_now,
                "equity_curve": curve,
                "peak_equity": peak,
                "drawdown_pct": dd_now,
                "open_fills": len([f for f in fills if f.get("status") == "OPEN"]),
                "closed_trades": total,
                "win_rate_pct": win_rate,
                "realized_pnl": round(realized, 2),
                "exposure_open_risk_pct": self._open_risk_pct(),
            },
            source=SOURCE_DB_RECORDED if eq else SOURCE_PAPER_SIM,
            freshness_seconds=None,
        )

    def _open_risk_pct(self) -> float | None:
        rows = self.store.query(
            "SELECT sizing FROM tf_risk_decisions WHERE verdict LIKE 'PASS%' "
            "ORDER BY id DESC LIMIT 10")
        if not rows:
            return None
        total = 0.0
        for r in rows:
            try:
                s = json.loads(r["sizing"] or "{}")
                total += float(s.get("risk_usd") or 0.0)
            except (TypeError, ValueError):
                pass
        return round(total, 2)

    # ---- GET /api/agents/learning/summary ---------------------------------
    def learning_summary(self) -> dict[str, Any]:
        """Regenerated from DB tables (tf_lessons/tf_rules/tf_daily_reviews) —
        the dashboard must read THIS, never public/data/*.json."""
        lessons = self.store.query("SELECT * FROM tf_lessons ORDER BY id DESC LIMIT 50")
        rules = self.store.query("SELECT * FROM tf_rules ORDER BY updated_utc DESC")
        reviews = self.store.query("SELECT * FROM tf_daily_reviews ORDER BY id DESC LIMIT 10")
        if not lessons and not reviews:
            return error_envelope(
                ErrorCodes.NO_DATA,
                "no daily review has run yet — run `nexus agents daily-review` to "
                "compute lessons from recorded outcomes",
                extra={"tables": ["tf_lessons", "tf_daily_reviews", "tf_rules"]},
            )
        last = None
        if reviews:
            r0 = reviews[0]
            try:
                last = {"run_utc": r0["run_utc"],
                        "metrics": json.loads(r0["metrics"] or "{}"),
                        "failures": json.loads(r0["failures"] or "[]"),
                        "lessons_created": r0["lessons_created"]}
            except (TypeError, ValueError):
                last = {"run_utc": r0["run_utc"], "metrics": {}}
        return envelope(
            {
                "last_review": last,
                "lessons": [{k: l[k] for k in ("created_utc", "category", "lesson",
                                               "evidence", "status") if k in l}
                            for l in lessons],
                "active_rules": [{"name": r["name"], "value": r["value"],
                                  "updated_utc": r["updated_utc"], "origin": r["origin"]}
                                 for r in rules],
                "negatives_preserved": self.store.query(
                    "SELECT COUNT(*) AS n FROM tf_risk_decisions WHERE verdict='REJECT'"
                )[0]["n"],
            },
            source=SOURCE_DB_RECORDED,
        )


def _f(v: Any) -> float | None:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None
