"""Durable local strategy registry (SQLite). Modular interface for later replacement."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class StrategyRegistry:
    """
    Persistent registry of strategy packages, versions, fingerprints, and status history.
    Does not overwrite historical versions.
    """

    def __init__(self, db_path: Path | str = "data/registry/strategies.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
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
                    validation_status TEXT NOT NULL,
                    backtest_status TEXT NOT NULL,
                    out_of_sample_status TEXT NOT NULL,
                    robustness_status TEXT NOT NULL,
                    governance_status TEXT NOT NULL,
                    promotion_status TEXT NOT NULL,
                    source_path TEXT,
                    normalized_path TEXT,
                    is_current INTEGER DEFAULT 1,
                    PRIMARY KEY (strategy_id, strategy_version)
                );

                CREATE TABLE IF NOT EXISTS status_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    strategy_id TEXT NOT NULL,
                    strategy_version TEXT NOT NULL,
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

                CREATE INDEX IF NOT EXISTS idx_strategies_fp ON strategies(fingerprint);
                CREATE INDEX IF NOT EXISTS idx_strategies_status ON strategies(validation_status);
                CREATE INDEX IF NOT EXISTS idx_status_history_sid ON status_history(strategy_id);
                """
            )

    def register(
        self,
        package: Dict[str, Any],
        fingerprint: str,
        source_path: Optional[str] = None,
        normalized_path: Optional[str] = None,
        initial_status: str = "RESEARCH_CANDIDATE",
    ) -> bool:
        """Insert a new strategy version. Returns True if newly inserted."""
        strategy_id = package["strategy_id"]
        version = package["strategy_version"]
        now = datetime.now(timezone.utc).isoformat()

        with self._conn() as conn:
            # Check if this exact version already exists
            cur = conn.execute(
                "SELECT 1 FROM strategies WHERE strategy_id=? AND strategy_version=?",
                (strategy_id, version),
            )
            if cur.fetchone():
                return False

            # Mark previous versions of same ID as not current
            conn.execute(
                "UPDATE strategies SET is_current=0 WHERE strategy_id=?",
                (strategy_id,),
            )

            conn.execute(
                """
                INSERT INTO strategies (
                    strategy_id, strategy_version, fingerprint, package_json,
                    research_run_id, created_at, ingested_at,
                    validation_status, backtest_status, out_of_sample_status,
                    robustness_status, governance_status, promotion_status,
                    source_path, normalized_path, is_current
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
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
                    package.get("backtest_status", "UNTESTED"),
                    package.get("out_of_sample_status", "UNTESTED"),
                    package.get("robustness_status", "UNTESTED"),
                    package.get("governance_status", "NOT_STARTED"),
                    package.get("promotion_status", "NOT_ELIGIBLE"),
                    source_path,
                    normalized_path,
                ),
            )

            # Fingerprint index
            conn.execute(
                """
                INSERT OR IGNORE INTO fingerprints (fingerprint, strategy_id, strategy_version, first_seen)
                VALUES (?, ?, ?, ?)
                """,
                (fingerprint, strategy_id, version, now),
            )

            # Status history
            conn.execute(
                """
                INSERT INTO status_history (strategy_id, strategy_version, from_status, to_status, reason, changed_at)
                VALUES (?, ?, NULL, ?, ?, ?)
                """,
                (strategy_id, version, initial_status, "Initial ingestion", now),
            )

            # Audit
            conn.execute(
                """
                INSERT INTO audit_events (strategy_id, strategy_version, event_type, details, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    strategy_id,
                    version,
                    "REGISTERED",
                    json.dumps({"fingerprint": fingerprint, "source": source_path}),
                    now,
                ),
            )
        return True

    def get_fingerprint_map(self) -> Dict[str, Tuple[str, str]]:
        """Return fingerprint -> (strategy_id, version) for all known fingerprints."""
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

    def update_status(
        self,
        strategy_id: str,
        version: str,
        new_status: str,
        reason: str = "",
        actor: str = "system",
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            row = conn.execute(
                "SELECT validation_status FROM strategies WHERE strategy_id=? AND strategy_version=?",
                (strategy_id, version),
            ).fetchone()
            if not row:
                raise KeyError(f"Strategy {strategy_id} v{version} not found")
            old = row["validation_status"]
            conn.execute(
                "UPDATE strategies SET validation_status=? WHERE strategy_id=? AND strategy_version=?",
                (new_status, strategy_id, version),
            )
            conn.execute(
                """
                INSERT INTO status_history
                (strategy_id, strategy_version, from_status, to_status, reason, changed_at, actor)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (strategy_id, version, old, new_status, reason, now, actor),
            )
            conn.execute(
                """
                INSERT INTO audit_events (strategy_id, strategy_version, event_type, details, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    strategy_id,
                    version,
                    "STATUS_CHANGE",
                    json.dumps({"from": old, "to": new_status, "reason": reason}),
                    now,
                ),
            )

    def list_by_status(self, status: str) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT package_json FROM strategies WHERE validation_status=? AND is_current=1",
                (status,),
            ).fetchall()
        return [json.loads(r["package_json"]) for r in rows]

    def get_status_history(self, strategy_id: str, version: str) -> List[Dict]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT from_status, to_status, reason, changed_at, actor
                FROM status_history
                WHERE strategy_id=? AND strategy_version=?
                ORDER BY id
                """,
                (strategy_id, version),
            ).fetchall()
        return [dict(r) for r in rows]
