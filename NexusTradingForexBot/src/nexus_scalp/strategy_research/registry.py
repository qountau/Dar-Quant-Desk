"""Durable strategy registry (SQLite) with track-aware status enforcement.

Fixes:
- D1: EVERY status write passes StatusManager.validate_transition() at this
  persistence boundary. `update_status(..., "CHAMPION")` raises before any
  write; no code path can bypass the transition tables.
- D7: research/backtest/oos/robustness/governance/promotion statuses live in
  separate columns and each has its own transition table.
- D9: a durable dispatch_outbox survives crashes between registration and
  agent dispatch (recovery via `pending_outbox()`).
- D10: audit events are written for registrations and rejections without
  silent exception swallowing.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .status_manager import TRACKS, StatusManager

_TRACK_COLUMNS = {
    "research": "research_status",
    "backtest": "backtest_status",
    "oos": "oos_status",
    "robustness": "robustness_status",
    "governance": "governance_status",
    "promotion": "promotion_status",
}

_INITIAL_BY_TRACK = {
    "research": "RESEARCH_CANDIDATE",
    "backtest": "UNTESTED",
    "oos": "UNTESTED",
    "robustness": "UNTESTED",
    "governance": "NOT_STARTED",
    "promotion": "NOT_ELIGIBLE",
}

_OUTBOX_STATES = {"PENDING", "DISPATCHED", "ACKED", "FAILED", "DLQ"}


class RegistryError(Exception):
    pass


class StrategyRegistry:
    def __init__(
        self,
        db_path: Path | str = "data/strategy_research/registry.db",
        status_manager: Optional[StatusManager] = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.status = status_manager or StatusManager()
        self._init_db()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(str(self.db_path), timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS strategies (
                    strategy_id TEXT NOT NULL,
                    strategy_version TEXT NOT NULL,
                    fingerprint TEXT NOT NULL,
                    package_json TEXT NOT NULL,
                    research_run_id TEXT,
                    created_at TEXT,
                    ingested_at TEXT NOT NULL,
                    research_status TEXT NOT NULL,
                    backtest_status TEXT NOT NULL,
                    out_of_sample_status TEXT NOT NULL,
                    robustness_status TEXT NOT NULL,
                    governance_status TEXT NOT NULL,
                    promotion_status TEXT NOT NULL,
                    source_path TEXT,
                    normalized_path TEXT,
                    content_sha256 TEXT,
                    is_current INTEGER DEFAULT 1,
                    PRIMARY KEY (strategy_id, strategy_version)
                );
                CREATE TABLE IF NOT EXISTS status_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    strategy_id TEXT NOT NULL,
                    strategy_version TEXT NOT NULL,
                    track TEXT NOT NULL,
                    from_status TEXT,
                    to_status TEXT NOT NULL,
                    reason TEXT,
                    changed_at TEXT NOT NULL,
                    actor TEXT DEFAULT 'ingestion_pipeline'
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    strategy_id TEXT,
                    strategy_version TEXT,
                    event_type TEXT NOT NULL,
                    details TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS fingerprints (
                    fingerprint TEXT PRIMARY KEY,
                    strategy_id TEXT NOT NULL,
                    strategy_version TEXT NOT NULL,
                    first_seen TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS dispatch_outbox (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kind TEXT NOT NULL,
                    strategy_id TEXT NOT NULL,
                    strategy_version TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    state TEXT NOT NULL DEFAULT 'PENDING',
                    attempts INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_strategies_fp ON strategies(fingerprint);
                CREATE INDEX IF NOT EXISTS idx_strategies_research ON strategies(research_status);
                CREATE INDEX IF NOT EXISTS idx_status_history_sid ON status_history(strategy_id);
                CREATE INDEX IF NOT EXISTS idx_outbox_state ON dispatch_outbox(state);
                """
            )

    # ---- registration ----

    def register(
        self,
        package: Dict[str, Any],
        fingerprint: str,
        source_path: Optional[str] = None,
        normalized_path: Optional[str] = None,
        content_sha256: Optional[str] = None,
        initial_status: str = "RESEARCH_CANDIDATE",
        actor: str = "ingestion_pipeline",
    ) -> bool:
        """Insert a new strategy version idempotently. Returns True if inserted.

        initial_status must be a legal state of the research track; forbidden
        statuses (CHAMPION & co) raise ValueError (D1) before any write.
        """
        if initial_status in self.status.forbidden:
            raise ValueError(
                f"Forbidden status '{initial_status}'. "
                "This system never promotes strategies to live execution."
            )
        if initial_status not in TRACKS["research"]:
            raise ValueError(f"Unknown initial research status '{initial_status}'")
        strategy_id = package["strategy_id"]
        version = package["strategy_version"]
        now = datetime.now(timezone.utc).isoformat()

        with self._conn() as conn:
            cur = conn.execute(
                "SELECT 1 FROM strategies WHERE strategy_id=? AND strategy_version=?",
                (strategy_id, version),
            )
            if cur.fetchone():
                return False

            conn.execute(
                "UPDATE strategies SET is_current=0 WHERE strategy_id=?",
                (strategy_id,),
            )
            conn.execute(
                """
                INSERT INTO strategies (
                    strategy_id, strategy_version, fingerprint, package_json,
                    research_run_id, created_at, ingested_at,
                    research_status, backtest_status, out_of_sample_status,
                    robustness_status, governance_status, promotion_status,
                    source_path, normalized_path, content_sha256, is_current
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    strategy_id,
                    version,
                    fingerprint,
                    json.dumps(package, ensure_ascii=False),
                    package.get("research_run_id"),
                    package.get("created_at"),
                    now,
                    initial_status,
                    _INITIAL_BY_TRACK["backtest"],
                    _INITIAL_BY_TRACK["oos"],
                    _INITIAL_BY_TRACK["robustness"],
                    _INITIAL_BY_TRACK["governance"],
                    _INITIAL_BY_TRACK["promotion"],
                    source_path,
                    normalized_path,
                    content_sha256,
                ),
            )
            conn.execute(
                "INSERT OR IGNORE INTO fingerprints (fingerprint, strategy_id, strategy_version, first_seen) VALUES (?, ?, ?, ?)",
                (fingerprint, strategy_id, version, now),
            )
            conn.execute(
                "INSERT INTO status_history (strategy_id, strategy_version, track, from_status, to_status, reason, changed_at, actor) VALUES (?, ?, 'research', NULL, ?, 'Initial ingestion', ?, ?)",
                (strategy_id, version, initial_status, now, actor),
            )
            conn.execute(
                "INSERT INTO audit_events (strategy_id, strategy_version, event_type, details, created_at) VALUES (?, ?, 'REGISTERED', ?, ?)",
                (
                    strategy_id,
                    version,
                    json.dumps(
                        {
                            "fingerprint": fingerprint,
                            "source": source_path,
                            "content_sha256": content_sha256,
                        }
                    ),
                    now,
                ),
            )
        return True

    def log_rejection(
        self,
        strategy_id: Optional[str],
        version: Optional[str],
        code: str,
        details: Dict[str, Any],
    ) -> None:
        """Durable audit for rejections even when no strategy row exists (D10)."""
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO audit_events (strategy_id, strategy_version, event_type, details, created_at) VALUES (?, ?, ?, ?, ?)",
                (
                    strategy_id,
                    version,
                    "REJECTED",
                    json.dumps({"code": code, **details}, ensure_ascii=False),
                    now,
                ),
            )

    # ---- status transitions (D1 choke point) ----

    def update_status(
        self,
        strategy_id: str,
        version: str,
        track: str,
        new_status: str,
        reason: str = "",
        actor: str = "system",
    ) -> None:
        if track not in _TRACK_COLUMNS:
            raise RegistryError(f"Unknown status track '{track}'")
        # Fail foremost on forbidden statuses (D1): a CHAMPION write attempt is
        # rejected before any lookup or write happens.
        if new_status in self.status.forbidden:
            raise ValueError(
                f"Forbidden status '{new_status}'. "
                "This system never promotes strategies to live execution."
            )
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            row = conn.execute(
                f"SELECT {_TRACK_COLUMNS[track]} FROM strategies WHERE strategy_id=? AND strategy_version=?",
                (strategy_id, version),
            ).fetchone()
            if not row:
                raise KeyError(f"Strategy {strategy_id} v{version} not found")
            old = row[_TRACK_COLUMNS[track]]
            # THE choke point: forbidden/illegal transitions raise BEFORE write.
            self.status.validate_transition(track, old, new_status)
            conn.execute(
                f"UPDATE strategies SET {_TRACK_COLUMNS[track]}=? WHERE strategy_id=? AND strategy_version=?",
                (new_status, strategy_id, version),
            )
            conn.execute(
                "INSERT INTO status_history (strategy_id, strategy_version, track, from_status, to_status, reason, changed_at, actor) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (strategy_id, version, track, old, new_status, reason, now, actor),
            )
            conn.execute(
                "INSERT INTO audit_events (strategy_id, strategy_version, event_type, details, created_at) VALUES (?, ?, 'STATUS_CHANGE', ?, ?)",
                (
                    strategy_id,
                    version,
                    json.dumps({"track": track, "from": old, "to": new_status, "reason": reason}),
                    now,
                ),
            )

    # ---- dispatch outbox (D9) ----

    def enqueue_dispatch(
        self,
        kind: str,
        strategy_id: str,
        version: str,
        payload: Dict[str, Any],
    ) -> int:
        if kind not in {"RESEARCH", "BACKTEST"}:
            raise RegistryError(f"Unknown outbox kind '{kind}'")
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO dispatch_outbox (kind, strategy_id, strategy_version, payload_json, state, attempts, created_at, updated_at) VALUES (?, ?, ?, ?, 'PENDING', 0, ?, ?)",
                (kind, strategy_id, version, json.dumps(payload, ensure_ascii=False), now, now),
            )
            return int(cur.lastrowid)

    def pending_outbox(self, kind: Optional[str] = None) -> List[Dict[str, Any]]:
        """Outbox rows to (re)dispatch: PENDING + FAILED with attempts left."""
        q = "SELECT * FROM dispatch_outbox WHERE state IN ('PENDING','FAILED') AND attempts < 3"
        args: Tuple[Any, ...] = ()
        if kind:
            q += " AND kind=?"
            args = (kind,)
        q += " ORDER BY id"
        with self._conn() as conn:
            rows = conn.execute(q, args).fetchall()
        return [dict(r) for r in rows]

    def mark_outbox(self, row_id: int, state: str, error: Optional[str] = None) -> None:
        if state not in _OUTBOX_STATES:
            raise RegistryError(f"Unknown outbox state '{state}'")
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            conn.execute(
                "UPDATE dispatch_outbox SET state=?, attempts=attempts+1, last_error=?, updated_at=? WHERE id=?",
                (state, error, now, row_id),
            )

    # ---- reads ----

    def get_fingerprint_map(self) -> Dict[str, Tuple[str, str]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT fingerprint, strategy_id, strategy_version FROM fingerprints"
            ).fetchall()
        return {r["fingerprint"]: (r["strategy_id"], r["strategy_version"]) for r in rows}

    def get_all_current_packages(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT package_json FROM strategies WHERE is_current=1"
            ).fetchall()
        return [json.loads(r["package_json"]) for r in rows]

    def get_package(self, strategy_id: str, version: Optional[str] = None) -> Optional[Dict]:
        with self._conn() as conn:
            if version:
                row = conn.execute(
                    "SELECT package_json FROM strategies WHERE strategy_id=? AND strategy_version=?",
                    (strategy_id, version),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT package_json FROM strategies WHERE strategy_id=? AND is_current=1",
                    (strategy_id,),
                ).fetchone()
        return json.loads(row["package_json"]) if row else None

    def get_status_snapshot(self, strategy_id: str, version: str) -> Dict[str, str]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT research_status, backtest_status, out_of_sample_status, robustness_status, governance_status, promotion_status FROM strategies WHERE strategy_id=? AND strategy_version=?",
                (strategy_id, version),
            ).fetchone()
        return dict(row) if row else {}

    def get_status_history(self, strategy_id: str, version: str) -> List[Dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT track, from_status, to_status, reason, changed_at, actor FROM status_history WHERE strategy_id=? AND strategy_version=? ORDER BY id",
                (strategy_id, version),
            ).fetchall()
        return [dict(r) for r in rows]
