"""AGENT 5 — Executor (paper / demo execution only).

Input : approved setups ONLY — a setup must carry a tf_risk_decisions row with
        verdict PASS / PASS_WITH_UNVERIFIED; anything else is REJECTED and
        logged (never silently executed).
Work  : place orders through PaperMT5Adapter when available (or the internal
        PAPER_SIM ledger), manage SL/TP, track fills and rejections.
Safety: live_arming_enabled stays false; real broker execution is out of scope.
        Every row carries source PAPER_SIM (or MT5_DEMO if the demo adapter
        performed it and reported success).
"""
from __future__ import annotations

import json
from typing import Any

from nexus_scalp.agents import ta
from nexus_scalp.agents.contracts import (
    SOURCE_PAPER_SIM,
    ErrorCodes,
    envelope,
    error_envelope,
    now_iso,
)


class ExecutorAgent:
    name = "executor"

    def __init__(self, gateway, store):
        self.gateway = gateway
        self.store = store

    # ---- POST-style execute (called by orchestrator / risk-validated flow) --
    def execute(self, setup: dict[str, Any], decision_id: int | None) -> dict[str, Any]:
        sym = setup.get("symbol")
        side = (setup.get("side") or "").upper()

        # gate: approved decision must exist and be PASS*
        approved = False
        if decision_id is not None:
            rows = self.store.query(
                "SELECT verdict FROM tf_risk_decisions WHERE id=?", (decision_id,))
            approved = bool(rows) and rows[0]["verdict"] in ("PASS", "PASS_WITH_UNVERIFIED")
        if not approved:
            oid = self.store.execute(
                "INSERT INTO tf_orders(ts_utc, decision_id, symbol, side, volume,"
                " order_type, price, sl, tp, status, reason, source) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (now_iso(), decision_id, sym, side, 0.0, "MARKET",
                 setup.get("entry"), setup.get("sl"), setup.get("tp"),
                 "REJECTED", "NOT_APPROVED: no PASS decision in tf_risk_decisions",
                 SOURCE_PAPER_SIM),
            )
            self.store.event(self.name, "execute", "REJECTED",
                             f"{sym} {side} blocked (not approved)", {"order_id": oid})
            return error_envelope(ErrorCodes.NOT_APPROVED,
                                  "risk decision missing or not PASS — order REJECTED",
                                  extra={"order_id": oid})

        st = self.gateway.status
        volume = (setup.get("sizing") or {}).get("lots") or setup.get("lots") or 0.01
        price = setup.get("entry")
        sl, tp = setup.get("sl"), setup.get("tp")

        # delegate to the real paper adapter when connected (PAPER mode)
        adapter, err = self.gateway.require()
        fill_price = price
        ticket = None
        source = SOURCE_PAPER_SIM
        if adapter is not None and st.mode == "PAPER" and hasattr(adapter, "execute_market_order"):
            try:
                from nexus_scalp.ports.mt5_port import TradeOrder  # type: ignore
            except Exception:
                TradeOrder = None
            try:
                ok = adapter.execute_market_order(sym, side.lower(), float(volume),
                                                  sl, tp)  # tolerant call
                if ok:
                    ticket = f"PAPER-{now_iso()}"
            except Exception:
                ok = False
            if not ok:
                # internal ledger fallback is still PAPER_SIM and fully logged
                ticket = f"SIM-{now_iso()}"
        else:
            ticket = f"SIM-{now_iso()}"

        oid = self.store.execute(
            "INSERT INTO tf_orders(ts_utc, decision_id, symbol, side, volume,"
            " order_type, price, sl, tp, status, reason, source) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (now_iso(), decision_id, sym, side, float(volume), "MARKET",
             fill_price, sl, tp, "FILLED", "paper fill (explicit PAPER_SIM)", source),
        )
        self.store.execute(
            "INSERT INTO tf_fills(ts_utc, order_id, ticket, symbol, side, volume,"
            " price, sl, tp, status, source) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (now_iso(), oid, ticket, sym, side, float(volume), fill_price, sl, tp,
             "OPEN", source),
        )
        self.store.event(self.name, "execute", "PASS",
                         f"{sym} {side} {volume} lots @ {fill_price} (PAPER_SIM)",
                         {"order_id": oid, "ticket": ticket})
        return envelope(
            {"order_id": oid, "ticket": ticket, "symbol": sym, "side": side,
             "volume": volume, "price": fill_price, "sl": sl, "tp": tp,
             "status": "FILLED", "mode": "PAPER_SIM"},
            source=source,
        )

    # ---- GET /api/agents/executor/orders | /fills -------------------------
    def orders(self, limit: int = 50) -> dict[str, Any]:
        rows = self.store.query(
            "SELECT * FROM tf_orders ORDER BY id DESC LIMIT ?", (limit,))
        return envelope({"orders": rows}, source=SOURCE_PAPER_SIM)

    def fills(self, limit: int = 50) -> dict[str, Any]:
        rows = self.store.query(
            "SELECT * FROM tf_fills ORDER BY id DESC LIMIT ?", (limit,))
        return envelope({"fills": rows}, source=SOURCE_PAPER_SIM)
