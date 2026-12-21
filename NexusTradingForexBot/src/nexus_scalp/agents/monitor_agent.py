"""AGENT 6 — Monitor & Portfolio (positions, P&L, alerts) + learning summaries.

Input : real MT5/paper account state + DB-recorded fills/equity points.
Work  : reconcile tf_fills -> tf_positions every cycle (open/close, SL/TP
        simulation from real ticks in PAPER), compute P&L and TRUE exposure
        (sum of per-position SL risk USD / equity — never a mislabelled sum of
        past decisions), write equity curve points; serve portfolio + learning
        summaries ALWAYS computed from DB rows — never from static files.
"""

from __future__ import annotations

import json
from typing import Any

from nexus_scalp.agents import ta
from nexus_scalp.agents.contracts import (
    SOURCE_DB_RECORDED,
    ErrorCodes,
    envelope,
    error_envelope,
    now_iso,
)

_MODE_SOURCE = {"PAPER": "PAPER_SIM", "MT5_DEMO": "MT5_DEMO", "LIVE": "MT5_LIVE"}


class MonitorPortfolioAgent:
    name = "monitor"

    def __init__(self, gateway, store):
        self.gateway = gateway
        self.store = store

    # ---- reconciliation: tf_fills <-> tf_positions --------------------------
    def reconcile(self) -> dict[str, Any]:
        """Single source of truth for the position book.

        - OPEN fills whose SL/TP is hit by the current tick are CLOSED here
          (PAPER simulation from real ticks; identical SL/TP logic to broker
          behaviour) with realized_pnl computed from price math.
        - tf_positions mirrors the OPEN fills exactly (insert/close rows),
          so monitor counts, portfolio summary and exposure can never disagree.
        """
        fills = self.store.query("SELECT * FROM tf_fills ORDER BY id ASC")
        open_fills = [f for f in fills if f.get("status") == "OPEN"]
        closed_now: list[dict[str, Any]] = []

        for f in list(open_fills):
            cur = self._current_price(f.get("symbol"))
            if cur is None or f.get("price") is None:
                continue
            side = (f.get("side") or "").upper()
            sl, tp = _f(f.get("sl")), _f(f.get("tp"))
            hit = None
            if side == "BUY":
                if sl is not None and cur <= sl:
                    hit = sl
                elif tp is not None and cur >= tp:
                    hit = tp
            elif side == "SELL":
                if sl is not None and cur >= sl:
                    hit = sl
                elif tp is not None and cur <= tp:
                    hit = tp
            if hit is None:
                continue
            entry = _f(f.get("price")) or 0.0
            vol = _f(f.get("volume")) or 0.0
            direction = 1.0 if side == "BUY" else -1.0
            pnl = round(
                (hit - entry) * ta.contract_size(f.get("symbol") or "") * vol * direction, 2
            )
            self.store.execute(
                "UPDATE tf_fills SET status='CLOSED', close_price=?, realized_pnl=?,"
                " closed_utc=? WHERE id=?",
                (hit, pnl, now_iso(), f.get("id")),
            )
            self.store.execute(
                "UPDATE tf_positions SET status='CLOSED', close_price=?, realized_pnl=?,"
                " closed_utc=? WHERE ticket=? AND (status='OPEN' OR status IS NULL)",
                (hit, pnl, now_iso(), f.get("ticket")),
            )
            closed_now.append(
                {
                    "ticket": f.get("ticket"),
                    "close_price": hit,
                    "realized_pnl": pnl,
                    "hit": "SL" if hit == sl else "TP",
                }
            )
            open_fills.remove(f)

        # open book = remaining OPEN fills; close any stale position rows
        open_tickets = {str(f.get("ticket")) for f in open_fills}
        stale = self.store.query("SELECT * FROM tf_positions WHERE status='OPEN' OR status IS NULL")
        mismatches = 0
        for p in stale:
            if str(p.get("ticket")) not in open_tickets:
                self.store.execute(
                    "UPDATE tf_positions SET status='CLOSED', closed_utc=? WHERE id=?",
                    (now_iso(), p.get("id")),
                )
                mismatches += 1

        for f in open_fills:
            cur = self._current_price(f.get("symbol"))
            entry = _f(f.get("price")) or 0.0
            vol = _f(f.get("volume")) or 0.0
            direction = 1.0 if (f.get("side") or "").upper() == "BUY" else -1.0
            floating = (
                round((cur - entry) * ta.contract_size(f.get("symbol") or "") * vol * direction, 2)
                if cur is not None
                else 0.0
            )
            exists = self.store.query(
                "SELECT id FROM tf_positions WHERE ticket=? AND (status='OPEN' OR status IS NULL)",
                (str(f.get("ticket")),),
            )
            if exists:
                self.store.execute(
                    "UPDATE tf_positions SET current=?, floating_pnl=? WHERE id=?",
                    (cur, floating, exists[0]["id"]),
                )
            else:
                self.store.execute(
                    "INSERT INTO tf_positions(ts_utc, ticket, symbol, side, volume,"
                    " entry, current, sl, tp, floating_pnl, status, source)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        now_iso(),
                        str(f.get("ticket")),
                        f.get("symbol"),
                        f.get("side"),
                        vol,
                        entry,
                        cur,
                        _f(f.get("sl")),
                        _f(f.get("tp")),
                        floating,
                        "OPEN",
                        f.get("source") or "PAPER_SIM",
                    ),
                )
                mismatches += 1  # a fill existed without a position row = mismatch fixed

        return {
            "open_positions": len(open_fills),
            "closed_this_cycle": closed_now,
            "mismatches_fixed": mismatches,
        }

    def _current_price(self, symbol: Any) -> float | None:
        if not symbol or self.gateway is None:
            return None
        try:
            tick = self.gateway.tick(symbol) or {}
        except Exception:
            return None
        bid, ask = _f(tick.get("bid")), _f(tick.get("ask"))
        if bid is not None and ask is not None:
            return (bid + ask) / 2.0
        return bid if bid is not None else ask

    def _source_label(self) -> str:
        try:
            from nexus_scalp.agents import execution_mode as em

            mode = em.get_state(self.store).get("mode", "PAPER")
            return _MODE_SOURCE.get(mode, "PAPER_SIM")
        except Exception:
            return "PAPER_SIM"

    # ---- bookkeeping -----------------------------------------------------
    def record_snapshot(self) -> dict[str, Any]:
        """Reconcile the position book, then append a real equity row."""
        rec = self.reconcile()
        acct = self.gateway.account_snapshot() or {}
        equity = _f(acct.get("equity"))
        balance = _f(acct.get("balance")) or equity
        floating = (
            self.store.query(
                "SELECT COALESCE(SUM(floating_pnl),0) AS s FROM tf_positions"
                " WHERE status='OPEN' OR status IS NULL"
            )[0]["s"]
            or 0.0
        )
        src = self._source_label()

        if equity is not None:
            eq_rows = self.store.query("SELECT equity FROM tf_equity ORDER BY id DESC LIMIT 200")
            peak = max([r["equity"] for r in eq_rows] + [equity])
            dd = max(0.0, (peak - equity) / peak * 100.0) if peak else 0.0
            self.store.execute(
                "INSERT INTO tf_equity(ts_utc, balance, equity, floating, drawdown_pct,"
                " source) VALUES (?,?,?,?,?,?)",
                (now_iso(), balance, equity, floating, dd, src),
            )

        self.store.event(
            self.name,
            "snapshot",
            "PASS",
            f"{rec['open_positions']} open positions · equity={equity}"
            + (
                f" · closed {len(rec['closed_this_cycle'])} this cycle"
                if rec["closed_this_cycle"]
                else ""
            ),
            {"reconciliation": rec},
        )
        return {
            "positions": rec["open_positions"],
            "equity": equity,
            "floating": floating,
            "reconciliation": rec,
        }

    def alert(self, level: str, message: str) -> None:
        self.store.event(self.name, f"alert:{level}", level.upper(), message)

    # ---- exposure: sum of per-position SL risk USD / equity -----------------
    def _open_risk(self) -> dict[str, Any]:
        open_fills = self.store.query("SELECT * FROM tf_fills WHERE status='OPEN' ORDER BY id ASC")
        risk_usd = 0.0
        missing_sl = 0
        for f in open_fills:
            entry, sl = _f(f.get("price")), _f(f.get("sl"))
            vol = _f(f.get("volume")) or 0.0
            if entry is None or sl is None:
                missing_sl += 1
                continue
            risk_usd += abs(entry - sl) * ta.contract_size(f.get("symbol") or "") * vol
        eq = self.store.query("SELECT equity FROM tf_equity ORDER BY id DESC LIMIT 1")
        equity = _f(eq[0]["equity"]) if eq else None
        if equity is None and self.gateway is not None:
            acct = self.gateway.account_snapshot() or {}
            equity = _f(acct.get("equity")) or _f(acct.get("balance"))
        pct = round(risk_usd / equity * 100.0, 3) if equity else None
        return {
            "open_risk_usd": round(risk_usd, 2),
            "open_risk_pct": pct,
            "positions_missing_sl": missing_sl,
            "method": "sum(|entry-sl| * contract_size * volume) over OPEN fills / equity",
        }

    # ---- GET /api/agents/portfolio/summary -------------------------------
    def portfolio_summary(self) -> dict[str, Any]:
        try:
            rec = self.reconcile()  # counts can never disagree with tf_fills
        except Exception as exc:
            rec = {"error": f"reconciliation failed: {exc!r}"}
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
        open_fills = [f for f in fills if f.get("status") == "OPEN"]
        exposure = self._open_risk()

        curve = [
            {"t": r["ts_utc"], "equity": r["equity"], "drawdown_pct": r["drawdown_pct"]}
            for r in reversed(eq[-100:])
        ]

        return envelope(
            {
                "balance": balance_now,
                "equity": equity_now,
                "equity_curve": curve,
                "peak_equity": peak,
                "drawdown_pct": dd_now,
                "open_fills": len(open_fills),
                "open_positions": len(open_fills),  # == tf_positions OPEN after reconcile
                "closed_trades": total,
                "win_rate_pct": win_rate,
                "realized_pnl": round(realized, 2),
                "exposure_open_risk_pct": exposure["open_risk_pct"],
                "exposure_open_risk_usd": exposure["open_risk_usd"],
                "exposure_method": exposure["method"],
                "positions_missing_sl": exposure["positions_missing_sl"],
                "reconciliation": rec,
            },
            source=SOURCE_DB_RECORDED if eq else self._source_label(),
            freshness_seconds=None,
        )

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
                last = {
                    "run_utc": r0["run_utc"],
                    "metrics": json.loads(r0["metrics"] or "{}"),
                    "failures": json.loads(r0["failures"] or "[]"),
                    "lessons_created": r0["lessons_created"],
                }
            except (TypeError, ValueError):
                last = {"run_utc": r0["run_utc"], "metrics": {}}
        return envelope(
            {
                "last_review": last,
                "lessons": [
                    {
                        k: l[k]
                        for k in ("created_utc", "category", "lesson", "evidence", "status")
                        if k in l
                    }
                    for l in lessons
                ],
                "active_rules": [
                    {
                        "name": r["name"],
                        "value": r["value"],
                        "updated_utc": r["updated_utc"],
                        "origin": r["origin"],
                    }
                    for r in rules
                ],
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
