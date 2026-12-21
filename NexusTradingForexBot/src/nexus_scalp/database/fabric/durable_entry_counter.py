"""SQLite persistence adapter for durable accepted-entry reservations.

This infrastructure module keeps the portfolio risk domain independent of a
specific database driver. The current configured store is SQLite; external
PostgreSQL provisioning/release verification remains a separate requirement.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterable
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any

from nexus_scalp.risk.time_policy import eat_day


class DurableEntryCounter:
    """SQLite transaction-safe accepted-entry counts, idempotent by request id.

    A reservation is committed only after broker acceptance. The unique key
    prevents replayed requests from incrementing counters twice. SQLite's
    BEGIN IMMEDIATE serializes competing writers across processes.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        self._lock = threading.RLock()
        with self._connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS accepted_entries (
                account_id TEXT NOT NULL, eat_day TEXT NOT NULL, symbol TEXT NOT NULL,
                request_id TEXT NOT NULL, accepted_at TEXT NOT NULL,
                broker_order_id TEXT, correlation_key TEXT,
                PRIMARY KEY(account_id, request_id))""")
            db.execute("""CREATE TABLE IF NOT EXISTS entry_reservations (
                account_id TEXT NOT NULL, eat_day TEXT NOT NULL, symbol TEXT NOT NULL,
                request_id TEXT NOT NULL, reserved_at TEXT NOT NULL, state TEXT NOT NULL,
                correlation_key TEXT,
                PRIMARY KEY(account_id, request_id))""")
            reservation_columns = {
                row[1] for row in db.execute("PRAGMA table_info(entry_reservations)")
            }
            if "correlation_key" not in reservation_columns:
                db.execute("ALTER TABLE entry_reservations ADD COLUMN correlation_key TEXT")
            db.execute("""CREATE TABLE IF NOT EXISTS entry_results (
                account_id TEXT NOT NULL, request_id TEXT NOT NULL, broker_order_id TEXT,
                correlation_key TEXT, status TEXT NOT NULL, requested_volume REAL,
                filled_volume REAL NOT NULL DEFAULT 0, updated_at TEXT NOT NULL,
                PRIMARY KEY(account_id, request_id))""")
            db.execute(
                "CREATE INDEX IF NOT EXISTS entry_results_correlation_idx "
                "ON entry_results(account_id, correlation_key)"
            )
            db.execute("""CREATE TABLE IF NOT EXISTS entry_broker_links (
                account_id TEXT NOT NULL, request_id TEXT NOT NULL, record_kind TEXT NOT NULL,
                broker_record_id TEXT NOT NULL, position_id TEXT, event_at TEXT,
                PRIMARY KEY(account_id,request_id,record_kind,broker_record_id))""")
            db.execute("""CREATE TABLE IF NOT EXISTS unmatched_broker_entries (
                account_id TEXT NOT NULL, broker_order_id TEXT NOT NULL, symbol TEXT NOT NULL,
                correlation_key TEXT, state TEXT, first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL, PRIMARY KEY(account_id, broker_order_id))""")
            columns = {row[1] for row in db.execute("PRAGMA table_info(accepted_entries)")}
            if "broker_order_id" not in columns:
                db.execute("ALTER TABLE accepted_entries ADD COLUMN broker_order_id TEXT")
            if "correlation_key" not in columns:
                db.execute("ALTER TABLE accepted_entries ADD COLUMN correlation_key TEXT")

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.execute("PRAGMA busy_timeout=10000")
        return db

    @contextmanager
    def _connection(self):
        db = self._connect()
        try:
            yield db
        finally:
            db.close()

    def counts(self, account_id: str, eat_day: date, symbol: str) -> tuple[int, int]:
        with self._connection() as db:
            (total_accepted,) = db.execute(
                "SELECT count(*) FROM accepted_entries WHERE account_id=? AND eat_day=?",
                (account_id, eat_day.isoformat()),
            ).fetchone()
            (total_reserved,) = db.execute(
                "SELECT count(*) FROM entry_reservations WHERE account_id=? AND eat_day=?",
                (account_id, eat_day.isoformat()),
            ).fetchone()
            (symbol_accepted,) = db.execute(
                "SELECT count(*) FROM accepted_entries WHERE account_id=? AND eat_day=? AND symbol=?",
                (account_id, eat_day.isoformat(), symbol),
            ).fetchone()
            (symbol_reserved,) = db.execute(
                "SELECT count(*) FROM entry_reservations WHERE account_id=? AND eat_day=? AND symbol=?",
                (account_id, eat_day.isoformat(), symbol),
            ).fetchone()
        return int(total_accepted + total_reserved), int(symbol_accepted + symbol_reserved)

    def reserve_entry(
        self,
        account_id: str,
        eat_day: date,
        symbol: str,
        request_id: str,
        reserved_at: datetime,
        *,
        max_daily: int = 6,
        max_per_symbol: int = 2,
        correlation_key: str | None = None,
    ) -> tuple[bool, str]:
        """Atomically reserve EAT entry capacity before broker submit.

        SQLite BEGIN IMMEDIATE serializes competing processes. Unresolved
        reservations remain counted after restart and must be reconciled from
        broker history; they are never silently expired.
        """
        if not all((account_id, symbol, request_id)):
            return False, "identity_missing"
        if max_daily <= 0 or max_per_symbol <= 0:
            return False, "invalid_entry_caps"
        with self._lock, self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute(
                "SELECT 1 FROM accepted_entries WHERE account_id=? AND request_id=?",
                (account_id, request_id),
            ).fetchone():
                db.execute("COMMIT")
                return False, "request_already_accepted"
            existing = db.execute(
                "SELECT state FROM entry_reservations WHERE account_id=? AND request_id=?",
                (account_id, request_id),
            ).fetchone()
            if existing:
                db.execute("COMMIT")
                return False, f"request_already_reserved:{existing[0]}"
            prior_result = db.execute(
                "SELECT status FROM entry_results WHERE account_id=? AND request_id=?",
                (account_id, request_id),
            ).fetchone()
            if prior_result:
                db.execute("COMMIT")
                return False, f"request_already_processed:{prior_result[0]}"
            (total,) = db.execute(
                """SELECT
                (SELECT count(*) FROM accepted_entries WHERE account_id=? AND eat_day=?) +
                (SELECT count(*) FROM entry_reservations WHERE account_id=? AND eat_day=?)""",
                (account_id, eat_day.isoformat(), account_id, eat_day.isoformat()),
            ).fetchone()
            (per_symbol,) = db.execute(
                """SELECT
                (SELECT count(*) FROM accepted_entries WHERE account_id=? AND eat_day=? AND symbol=?) +
                (SELECT count(*) FROM entry_reservations WHERE account_id=? AND eat_day=? AND symbol=?)""",
                (account_id, eat_day.isoformat(), symbol, account_id, eat_day.isoformat(), symbol),
            ).fetchone()
            if total >= max_daily:
                db.execute("COMMIT")
                return False, "daily_accepted_entry_limit_reached"
            if per_symbol >= max_per_symbol:
                db.execute("COMMIT")
                return False, "symbol_accepted_entry_limit_reached"
            db.execute(
                """INSERT INTO entry_reservations
                (account_id,eat_day,symbol,request_id,reserved_at,state,correlation_key)
                VALUES (?,?,?,?,?,'RESERVED',?)""",
                (
                    account_id,
                    eat_day.isoformat(),
                    symbol,
                    request_id,
                    reserved_at.isoformat(),
                    correlation_key,
                ),
            )
            if correlation_key:
                db.execute(
                    """INSERT OR IGNORE INTO entry_results
                    (account_id,request_id,correlation_key,status,requested_volume,filled_volume,updated_at)
                    VALUES (?,?,?,'RESERVED',NULL,0,?)""",
                    (account_id, request_id, correlation_key, reserved_at.isoformat()),
                )
            db.execute("COMMIT")
            return True, "reserved"

    def record_accepted(
        self,
        account_id: str,
        eat_day: date,
        symbol: str,
        request_id: str,
        accepted_at: datetime,
        broker_order_id: str | None = None,
        correlation_key: str | None = None,
        requested_volume: float | None = None,
    ) -> bool:
        if not all((account_id, symbol, request_id)):
            raise ValueError("account, symbol and request_id are required")
        with self._lock, self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            cur = db.execute(
                "INSERT OR IGNORE INTO accepted_entries "
                "(account_id,eat_day,symbol,request_id,accepted_at,broker_order_id,correlation_key) "
                "VALUES (?,?,?,?,?,?,?)",
                (
                    account_id,
                    eat_day.isoformat(),
                    symbol,
                    request_id,
                    accepted_at.isoformat(),
                    broker_order_id,
                    correlation_key,
                ),
            )
            db.execute(
                "DELETE FROM entry_reservations WHERE account_id=? AND request_id=?",
                (account_id, request_id),
            )
            db.execute(
                """INSERT INTO entry_results
                (account_id,request_id,broker_order_id,correlation_key,status,requested_volume,filled_volume,updated_at)
                VALUES (?,?,?,?,'ACCEPTED',?,0,?)
                ON CONFLICT(account_id,request_id) DO UPDATE SET
                broker_order_id=COALESCE(excluded.broker_order_id,entry_results.broker_order_id),
                correlation_key=COALESCE(excluded.correlation_key,entry_results.correlation_key),
                status=CASE WHEN entry_results.status IN ('FILLED','PARTIAL_FILL')
                            THEN entry_results.status ELSE 'ACCEPTED' END,
                requested_volume=COALESCE(excluded.requested_volume,entry_results.requested_volume),
                updated_at=excluded.updated_at""",
                (
                    account_id,
                    request_id,
                    broker_order_id,
                    correlation_key,
                    requested_volume,
                    accepted_at.isoformat(),
                ),
            )
            db.execute("COMMIT")
            return cur.rowcount == 1

    def mark_unknown(self, account_id: str, request_id: str) -> bool:
        """Keep uncertain submit capacity reserved until history reconciliation."""
        with self._lock, self._connection() as db:
            cur = db.execute(
                "UPDATE entry_reservations SET state='UNKNOWN' WHERE account_id=? AND request_id=?",
                (account_id, request_id),
            )
            db.execute(
                "UPDATE entry_results SET status='UNKNOWN', updated_at=? "
                "WHERE account_id=? AND request_id=?",
                (datetime.now().astimezone().isoformat(), account_id, request_id),
            )
            return cur.rowcount == 1

    def release_definitively_rejected(self, account_id: str, request_id: str) -> bool:
        """Release only after an authoritative broker rejection, never a transport timeout."""
        with self._lock, self._connection() as db:
            cur = db.execute(
                "DELETE FROM entry_reservations WHERE account_id=? AND request_id=?",
                (account_id, request_id),
            )
            if cur.rowcount == 1:
                db.execute(
                    "UPDATE entry_results SET status='REJECTED', updated_at=? "
                    "WHERE account_id=? AND request_id=?",
                    (datetime.now().astimezone().isoformat(), account_id, request_id),
                )
            return cur.rowcount == 1

    def request_context(self, request_id: str) -> dict[str, str] | None:
        """Resolve the durable owning account/day for callback replay safety."""
        with self._connection() as db:
            row = db.execute(
                """SELECT account_id,eat_day,symbol,COALESCE(correlation_key,'')
                FROM entry_reservations WHERE request_id=? ORDER BY reserved_at DESC LIMIT 1""",
                (request_id,),
            ).fetchone()
            if row is None:
                row = db.execute(
                    """SELECT account_id,eat_day,symbol,COALESCE(correlation_key,'')
                    FROM accepted_entries WHERE request_id=? ORDER BY accepted_at DESC LIMIT 1""",
                    (request_id,),
                ).fetchone()
        if row is None:
            return None
        return dict(
            zip(("account_id", "eat_day", "symbol", "correlation_key"), map(str, row), strict=True)
        )

    def result_state(self, account_id: str, request_id: str) -> dict[str, Any] | None:
        with self._connection() as db:
            row = db.execute(
                """SELECT broker_order_id,correlation_key,status,requested_volume,
                filled_volume,updated_at FROM entry_results WHERE account_id=? AND request_id=?""",
                (account_id, request_id),
            ).fetchone()
        if row is None:
            return None
        return dict(
            zip(
                (
                    "broker_order_id",
                    "correlation_key",
                    "status",
                    "requested_volume",
                    "filled_volume",
                    "updated_at",
                ),
                row,
                strict=True,
            )
        )

    def broker_links(self, account_id: str, request_id: str) -> list[dict[str, str | None]]:
        with self._connection() as db:
            rows = db.execute(
                """SELECT record_kind,broker_record_id,position_id,event_at
                FROM entry_broker_links WHERE account_id=? AND request_id=?
                ORDER BY record_kind,broker_record_id""",
                (account_id, request_id),
            ).fetchall()
        return [
            dict(
                zip(
                    ("record_kind", "broker_record_id", "position_id", "event_at"), row, strict=True
                )
            )
            for row in rows
        ]

    def unresolved(self, account_id: str) -> list[dict[str, str]]:
        with self._connection() as db:
            rows = db.execute(
                """SELECT eat_day,symbol,request_id,state,COALESCE(correlation_key,'')
                FROM entry_reservations WHERE account_id=? ORDER BY reserved_at""",
                (account_id,),
            ).fetchall()
        return [
            dict(
                zip(
                    ("eat_day", "symbol", "request_id", "state", "correlation_key"),
                    row,
                    strict=True,
                )
            )
            for row in rows
        ]

    def reconcile_broker_records(
        self,
        account_id: str,
        orders: Iterable[dict[str, Any]],
        deals: Iterable[dict[str, Any]],
        captured_at: datetime,
    ) -> dict[str, Any]:
        """Idempotently reconcile actual broker orders/deals to local intents.

        Accepted unmatched broker entries are imported under a ticket-based key
        and separately reported. An unresolved reservation is released only
        when complete history contains an authoritative no-fill rejection,
        cancellation, or expiry. Partial fills remain one logical accepted entry.
        """
        order_rows, deal_rows = list(orders), list(deals)
        captured_text = captured_at.isoformat()
        deals_by_order: dict[str, list[dict[str, Any]]] = {}
        seen_deal_tickets: set[str] = set()
        duplicate_deals: list[str] = []
        deduplicated_deals: list[dict[str, Any]] = []
        for deal in deal_rows:
            deal_ticket = str(deal.get("ticket") or "")
            if deal_ticket and deal_ticket in seen_deal_tickets:
                duplicate_deals.append(deal_ticket)
                continue
            if deal_ticket:
                seen_deal_tickets.add(deal_ticket)
            deduplicated_deals.append(deal)
            order_id = str(deal.get("order") or "")
            if order_id:
                deals_by_order.setdefault(order_id, []).append(deal)
        deal_rows = deduplicated_deals
        seen_tickets: set[str] = set()
        duplicates: list[str] = []
        unmatched: list[dict[str, Any]] = []
        matched = 0
        imported = 0
        accepted_count = 0
        with self._lock, self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            for row in order_rows:
                ticket = str(row.get("ticket") or "")
                symbol = str(row.get("symbol") or "")
                if not ticket or not symbol:
                    unmatched.append({"kind": "BROKER_ORDER_IDENTITY_MISSING", "ticket": ticket})
                    continue
                if ticket in seen_tickets:
                    duplicates.append(ticket)
                    continue
                seen_tickets.add(ticket)
                comment = str(row.get("comment") or "")
                state = row.get("state")
                fills = deals_by_order.get(ticket, [])
                filled = sum(max(0.0, float(deal.get("volume") or 0.0)) for deal in fills)
                order_status = (
                    "FILLED"
                    if state == 4
                    else "PARTIAL_FILL"
                    if state == 3 or filled > 0
                    else "ACCEPTED"
                    if state == 1
                    else "REJECTED"
                    if state == 5
                    else "CANCELLED_NO_FILL"
                    if state in (2, 6)
                    else "UNKNOWN"
                )
                accepted_at = row.get("accepted_at")
                if not isinstance(accepted_at, datetime):
                    accepted_at = captured_at
                correlation = comment if comment.startswith("NQ-") else None
                reservation = None
                if correlation:
                    reservation = db.execute(
                        """SELECT request_id,eat_day,symbol FROM entry_reservations
                        WHERE account_id=? AND correlation_key=?""",
                        (account_id, correlation),
                    ).fetchone()
                    if reservation is None:
                        reservation = db.execute(
                            """SELECT request_id,eat_day,symbol FROM accepted_entries
                            WHERE account_id=? AND correlation_key=?""",
                            (account_id, correlation),
                        ).fetchone()
                if reservation is None:
                    reservation = db.execute(
                        """SELECT request_id,eat_day,symbol FROM entry_results r
                        JOIN accepted_entries a USING(account_id,request_id)
                        WHERE r.account_id=? AND r.broker_order_id=?""",
                        (account_id, ticket),
                    ).fetchone()
                if reservation:
                    request_id, eat_day_text, reserved_symbol = reservation
                    provisional_id = f"broker:{ticket}"
                    provisional = db.execute(
                        "DELETE FROM accepted_entries WHERE account_id=? AND request_id=?",
                        (account_id, provisional_id),
                    )
                    if provisional.rowcount:
                        db.execute(
                            "DELETE FROM entry_results WHERE account_id=? AND request_id=?",
                            (account_id, provisional_id),
                        )
                        db.execute(
                            "DELETE FROM entry_broker_links WHERE account_id=? AND request_id=?",
                            (account_id, provisional_id),
                        )
                        imported = max(0, imported - 1)
                    if reserved_symbol != symbol:
                        unmatched.append(
                            {
                                "kind": "RESERVATION_SYMBOL_MISMATCH",
                                "ticket": ticket,
                                "reservation_symbol": reserved_symbol,
                                "broker_symbol": symbol,
                            }
                        )
                        continue
                    db.execute(
                        "DELETE FROM unmatched_broker_entries WHERE account_id=? AND broker_order_id=?",
                        (account_id, ticket),
                    )
                    matched += 1
                elif order_status in {"ACCEPTED", "PARTIAL_FILL", "FILLED"}:
                    request_id = f"broker:{ticket}"
                    eat_day_text = eat_day(accepted_at).isoformat()
                    imported += 1
                    unmatched.append(
                        {
                            "kind": "UNMATCHED_BROKER_ENTRY",
                            "ticket": ticket,
                            "symbol": symbol,
                            "state": order_status,
                        }
                    )
                    db.execute(
                        """INSERT INTO unmatched_broker_entries
                        VALUES (?,?,?,?,?,?,?) ON CONFLICT(account_id,broker_order_id)
                        DO UPDATE SET symbol=excluded.symbol, correlation_key=excluded.correlation_key,
                        state=excluded.state, last_seen_at=excluded.last_seen_at""",
                        (
                            account_id,
                            ticket,
                            symbol,
                            correlation,
                            str(state),
                            captured_text,
                            captured_text,
                        ),
                    )
                else:
                    request_id = None
                    eat_day_text = eat_day(accepted_at).isoformat()
                if request_id:
                    db.execute(
                        """INSERT OR IGNORE INTO entry_broker_links
                        (account_id,request_id,record_kind,broker_record_id,position_id,event_at)
                        VALUES (?,?, 'ORDER', ?, NULL, ?)""",
                        (account_id, request_id, ticket, accepted_at.isoformat()),
                    )
                    for deal in fills:
                        deal_ticket = str(deal.get("ticket") or "")
                        if deal_ticket:
                            db.execute(
                                "DELETE FROM unmatched_broker_entries WHERE account_id=? AND broker_order_id=?",
                                (account_id, f"DEAL:{deal_ticket}"),
                            )
                            db.execute(
                                """INSERT OR IGNORE INTO entry_broker_links
                                (account_id,request_id,record_kind,broker_record_id,position_id,event_at)
                                VALUES (?,?, 'DEAL', ?, ?, ?)""",
                                (
                                    account_id,
                                    request_id,
                                    deal_ticket,
                                    str(deal.get("position_id") or "") or None,
                                    str(deal.get("event_at") or "") or None,
                                ),
                            )
                if order_status in {"ACCEPTED", "PARTIAL_FILL", "FILLED"}:
                    if not request_id:
                        request_id = f"broker:{ticket}"
                    db.execute(
                        """INSERT OR IGNORE INTO accepted_entries
                        (account_id,eat_day,symbol,request_id,accepted_at,broker_order_id,correlation_key)
                        VALUES (?,?,?,?,?,?,?)""",
                        (
                            account_id,
                            eat_day_text,
                            symbol,
                            request_id,
                            accepted_at.isoformat(),
                            ticket,
                            correlation,
                        ),
                    )
                    db.execute(
                        "DELETE FROM entry_reservations WHERE account_id=? AND request_id=?",
                        (account_id, request_id),
                    )
                    db.execute(
                        """INSERT INTO entry_results
                        (account_id,request_id,broker_order_id,correlation_key,status,requested_volume,filled_volume,updated_at)
                        VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(account_id,request_id) DO UPDATE SET
                        broker_order_id=excluded.broker_order_id,
                        correlation_key=COALESCE(excluded.correlation_key,entry_results.correlation_key),
                        status=excluded.status,
                        requested_volume=COALESCE(excluded.requested_volume,entry_results.requested_volume),
                        filled_volume=MAX(entry_results.filled_volume,excluded.filled_volume),
                        updated_at=excluded.updated_at""",
                        (
                            account_id,
                            request_id,
                            ticket,
                            correlation,
                            order_status,
                            row.get("volume_initial"),
                            filled,
                            captured_text,
                        ),
                    )
                    accepted_count += 1
                    if reservation:
                        db.execute(
                            "DELETE FROM unmatched_broker_entries WHERE account_id=? AND broker_order_id=?",
                            (account_id, ticket),
                        )
                elif order_status in {"REJECTED", "CANCELLED_NO_FILL"} and request_id:
                    db.execute(
                        "DELETE FROM entry_reservations WHERE account_id=? AND request_id=?",
                        (account_id, request_id),
                    )
                    db.execute(
                        """INSERT INTO entry_results
                        (account_id,request_id,broker_order_id,correlation_key,status,requested_volume,filled_volume,updated_at)
                        VALUES (?,?,?,?,?, ?,0,?) ON CONFLICT(account_id,request_id) DO UPDATE SET
                        broker_order_id=COALESCE(excluded.broker_order_id,entry_results.broker_order_id),
                        status=excluded.status, updated_at=excluded.updated_at""",
                        (
                            account_id,
                            request_id,
                            ticket,
                            correlation,
                            order_status,
                            row.get("volume_initial"),
                            captured_text,
                        ),
                    )
            # Deals without an order are not discarded; their order may lie
            # outside broker retention or history may be incomplete.
            for deal in deal_rows:
                ticket = str(deal.get("ticket") or "")
                order_id = str(deal.get("order") or "")
                if not ticket or not order_id or order_id not in seen_tickets:
                    unmatched.append(
                        {
                            "kind": "UNMATCHED_BROKER_DEAL",
                            "deal_ticket": ticket,
                            "order_id": order_id,
                        }
                    )
                    if ticket:
                        db.execute(
                            """INSERT INTO unmatched_broker_entries
                            VALUES (?,?,?,?,?,?,?) ON CONFLICT(account_id,broker_order_id)
                            DO UPDATE SET symbol=excluded.symbol,state=excluded.state,
                            last_seen_at=excluded.last_seen_at""",
                            (
                                account_id,
                                f"DEAL:{ticket}",
                                str(deal.get("symbol") or "UNKNOWN"),
                                None,
                                "UNMATCHED_DEAL",
                                captured_text,
                                captured_text,
                            ),
                        )
            persisted_unmatched = db.execute(
                """SELECT broker_order_id,symbol,state
                FROM unmatched_broker_entries WHERE account_id=?""",
                (account_id,),
            ).fetchall()
            current_unmatched_ids = {
                str(
                    row.get("ticket")
                    or (f"DEAL:{row.get('deal_ticket')}" if row.get("deal_ticket") else "")
                )
                for row in unmatched
            }
            for broker_id, symbol, state in persisted_unmatched:
                if broker_id not in current_unmatched_ids:
                    unmatched.append(
                        {
                            "kind": "PERSISTED_UNMATCHED_BROKER_RECORD",
                            "broker_order_id": broker_id,
                            "symbol": symbol,
                            "state": state,
                        }
                    )
            db.execute("COMMIT")
        return {
            "status": "RECONCILED"
            if not unmatched and not duplicates and not duplicate_deals
            else "INCONSISTENCIES_FOUND",
            "orders_seen": len(order_rows),
            "deals_seen": len(deal_rows),
            "matched_orders": matched,
            "unmatched_broker_orders_imported": imported,
            "accepted_order_records": accepted_count,
            "duplicate_order_tickets": duplicates,
            "duplicate_deal_tickets": duplicate_deals,
            "unmatched": unmatched,
            "unresolved_reservations": self.unresolved(account_id),
        }

    def reconcile_history(
        self, account_id: str, entries: Iterable[tuple[date, str, str, datetime]]
    ) -> None:
        """Merge broker-confirmed accepted entry history; caller proves range completeness."""
        items = list(entries)
        rows = [
            (account_id, day.isoformat(), symbol, request_id, ts.isoformat(), None)
            for day, symbol, request_id, ts in items
        ]
        with self._lock, self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            db.executemany(
                """INSERT OR IGNORE INTO accepted_entries
                (account_id,eat_day,symbol,request_id,accepted_at,broker_order_id) VALUES (?,?,?,?,?,?)""",
                rows,
            )
            for _day, _symbol, request_id, _timestamp in items:
                db.execute(
                    "DELETE FROM entry_reservations WHERE account_id=? AND request_id=?",
                    (account_id, request_id),
                )
            db.execute("COMMIT")
