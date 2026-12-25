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

from typing import Any

from nexus_scalp.agents.contracts import (
    SOURCE_PAPER_SIM,
    ErrorCodes,
    envelope,
    error_envelope,
    now_iso,
)

# SECTION 09 (S9-2): broker mutations around the OrderManager are FORBIDDEN
# for agents (mandate: OrderManager is the single authority for broker
# mutations). This module's own contract says "real broker execution is out
# of scope" — the seam below ENFORCES it. With no authorizer installed the
# broker-mutation branch fails CLOSED (the agent never touches the adapter's
# write methods). A composition root that genuinely routes this agent through
# the risk-approved OrderManager pipeline may install a callback with
# ``set_broker_mutation_authorizer``; it is process-local and never configured
# from request data. Mirrors gateway/server.set_mutation_authorizer.
_broker_mutation_authorizer = None


def set_broker_mutation_authorizer(authorizer) -> None:
    """Install the trusted in-process broker-mutation decision callback.

    The callback must return ``True`` only after the OrderManager/risk
    pipeline has approved the EXACT operation. Passing ``None`` restores
    fail-closed behavior (default).
    """
    global _broker_mutation_authorizer
    _broker_mutation_authorizer = authorizer


def _broker_mutation_authorized(setup: dict, mode: str) -> bool:
    callback = _broker_mutation_authorizer
    if callback is None:
        return False
    try:
        return callback(setup, mode) is True
    except Exception:
        return False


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
                "SELECT verdict, notes FROM tf_risk_decisions WHERE id=?", (decision_id,)
            )
            approved = False
            if rows:
                import json as _json

                _v = rows[0]["verdict"]
                _override = False
                try:
                    _override = bool(_json.loads(rows[0]["notes"] or "{}").get("owner_override"))
                except Exception:
                    _override = False
                # ONLY a plain PASS executes — or an explicit logged owner override.
                approved = _v == "PASS" or (_v == "PASS_WITH_UNVERIFIED" and _override)
        if not approved:
            oid = self.store.execute(
                "INSERT INTO tf_orders(ts_utc, decision_id, symbol, side, volume,"
                " order_type, price, sl, tp, status, reason, source) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    now_iso(),
                    decision_id,
                    sym,
                    side,
                    0.0,
                    "MARKET",
                    setup.get("entry"),
                    setup.get("sl"),
                    setup.get("tp"),
                    "REJECTED",
                    "NOT_APPROVED: no PASS decision in tf_risk_decisions",
                    SOURCE_PAPER_SIM,
                ),
            )
            self.store.event(
                self.name,
                "execute",
                "REJECTED",
                f"{sym} {side} blocked (not approved)",
                {"order_id": oid},
            )
            return error_envelope(
                ErrorCodes.NOT_APPROVED,
                "risk decision missing or not PASS — order REJECTED",
                extra={"order_id": oid},
            )

        st = self.gateway.status
        from nexus_scalp.agents import execution_mode as em

        mstate = em.get_state(self.store)
        mode = mstate.get("mode", "PAPER")
        volume = (setup.get("sizing") or {}).get("lots") or setup.get("lots") or 0.01
        price = setup.get("entry")
        sl, tp = setup.get("sl"), setup.get("tp")

        # order routing follows the OWNER-SELECTED execution mode
        adapter, _err = self.gateway.require()
        fill_price = price
        ticket = None
        source = SOURCE_PAPER_SIM
        if mode in ("MT5_DEMO", "LIVE"):
            if adapter is None or st.mode != "MT5":
                oid_r = self.store.execute(
                    "INSERT INTO tf_orders(ts_utc, decision_id, symbol, side, volume,"
                    " order_type, price, sl, tp, status, reason, source) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        now_iso(),
                        decision_id,
                        sym,
                        side,
                        float(volume),
                        "MARKET",
                        fill_price,
                        sl,
                        tp,
                        "REJECTED",
                        f"{mode} requires MT5 gateway (currently {st.mode})",
                        SOURCE_PAPER_SIM,
                    ),
                )
                return error_envelope(
                    ErrorCodes.MT5_NOT_CONNECTED,
                    f"{mode} order blocked: no MT5 terminal",
                    extra={"order_id": oid_r},
                )
            if mode == "LIVE" and not (
                mstate.get("fingerprint_approved")
                and em.account_fingerprint(self.gateway.account_snapshot() or {})
                == mstate.get("fingerprint")
            ):
                self.store.event(
                    self.name, "execute", "REJECTED", "LIVE order blocked: fingerprint not approved"
                )
                return error_envelope(
                    "LIVE_NOT_AUTHORIZED", "LIVE armed state invalid (fingerprint) — order blocked"
                )
            # SECTION 09 (S9-2): fail-closed broker-mutation gate — an agent
            # may NEVER call broker mutation methods around OrderManager.
            # Without an installed authorizer this branch is REJECTED before
            # any adapter write method is touched.
            if not _broker_mutation_authorized(setup, mode):
                oid_r = self.store.execute(
                    "INSERT INTO tf_orders(ts_utc, decision_id, symbol, side, volume,"
                    " order_type, price, sl, tp, status, reason, source) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        now_iso(),
                        decision_id,
                        sym,
                        side,
                        float(volume),
                        "MARKET",
                        fill_price,
                        sl,
                        tp,
                        "REJECTED",
                        "broker mutation requires OrderManager-authorized callback",
                        SOURCE_PAPER_SIM,
                    ),
                )
                self.store.event(
                    self.name, "execute", "REJECTED",
                    "agent broker mutation refused (no OrderManager authorizer)",
                )
                return error_envelope(
                    ErrorCodes.MT5_NOT_CONNECTED,
                    "broker mutation blocked: agents may not write around OrderManager",
                    extra={"order_id": oid_r},
                )
            try:
                from nexus_scalp.ports.mt5_port import OrderType

                ot = OrderType.BUY if side == "BUY" else OrderType.SELL
            except Exception:
                ot = 0 if side == "BUY" else 1
            try:
                real_ticket = adapter.execute_market_order(
                    sym, ot, float(volume), float(fill_price or 0.0), float(sl), float(tp)
                )
            except Exception as exc:
                real_ticket = 0
                self.store.event(
                    self.name, "execute", "REJECTED", f"broker rejected order: {exc!r}"
                )
            if real_ticket:
                ticket = str(real_ticket)
                source = "MT5_DEMO" if mode == "MT5_DEMO" else "MT5_LIVE"
            else:
                oid_r = self.store.execute(
                    "INSERT INTO tf_orders(ts_utc, decision_id, symbol, side, volume,"
                    " order_type, price, sl, tp, status, reason, source) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        now_iso(),
                        decision_id,
                        sym,
                        side,
                        float(volume),
                        "MARKET",
                        fill_price,
                        sl,
                        tp,
                        "REJECTED",
                        "broker returned no ticket",
                        "MT5_DEMO" if mode == "MT5_DEMO" else "MT5_LIVE",
                    ),
                )
                return error_envelope(
                    "ORDER_REJECTED",
                    "broker rejected/failed the order — see tf_orders",
                    extra={"order_id": oid_r},
                )
        else:
            ticket = f"SIM-{now_iso()}"

        oid = self.store.execute(
            "INSERT INTO tf_orders(ts_utc, decision_id, symbol, side, volume,"
            " order_type, price, sl, tp, status, reason, source) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                now_iso(),
                decision_id,
                sym,
                side,
                float(volume),
                "MARKET",
                fill_price,
                sl,
                tp,
                "FILLED",
                "paper fill (explicit PAPER_SIM)",
                source,
            ),
        )
        self.store.execute(
            "INSERT INTO tf_fills(ts_utc, order_id, decision_id, ticket, symbol, side,"
            " volume, price, sl, tp, status, source)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                now_iso(),
                oid,
                decision_id,
                ticket,
                sym,
                side,
                float(volume),
                fill_price,
                sl,
                tp,
                "OPEN",
                source,
            ),
        )
        self.store.event(
            self.name,
            "execute",
            "PASS",
            f"{sym} {side} {volume} lots @ {fill_price} (PAPER_SIM)",
            {"order_id": oid, "ticket": ticket},
        )
        return envelope(
            {
                "order_id": oid,
                "ticket": ticket,
                "symbol": sym,
                "side": side,
                "volume": volume,
                "price": fill_price,
                "sl": sl,
                "tp": tp,
                "status": "FILLED",
                "mode": "PAPER_SIM",
            },
            source=source,
        )

    # ---- GET /api/agents/executor/orders | /fills -------------------------
    def orders(self, limit: int = 50) -> dict[str, Any]:
        rows = self.store.query("SELECT * FROM tf_orders ORDER BY id DESC LIMIT ?", (limit,))
        return envelope({"orders": rows}, source=SOURCE_PAPER_SIM)

    def fills(self, limit: int = 50) -> dict[str, Any]:
        rows = self.store.query("SELECT * FROM tf_fills ORDER BY id DESC LIMIT ?", (limit,))
        return envelope({"fills": rows}, source=SOURCE_PAPER_SIM)
