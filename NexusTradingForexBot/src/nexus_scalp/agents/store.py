"""Trading-floor persistence — dedicated SQLite store (audit trail + runtime state).

One sqlite database (default artifacts/trading_floor.db, override with
NEXUS_TRADING_FLOOR_DB). All agent outputs land here; the daily learning job
and the API summaries read from here — never from static files.

Tables
------
tf_events        every agent action (append-only journal)
tf_opportunities scanner output (ranked, multi-pair)
tf_setups        analyst candidates (entry/SL/TP/confidence/evidence)
tf_research      news/catalyst/sentiment context items
tf_risk_decisions rule-by-rule verdicts + sizing + final PASS/REJECT
tf_orders        executor order attempts (approved or rejected)
tf_fills         simulated fills (PAPER_SIM) / demo fills (MT5_DEMO)
tf_positions     position snapshots per run
tf_equity        equity curve points per run
tf_lessons       daily-learning lessons (derived from real outcomes)
tf_rules         active learning rules/weights (persisted, updated by review)
tf_daily_reviews daily-review run summaries (metrics computed from DB)
tf_agent_state   per-agent persisted state (kv, json)
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

_DEFAULT_DB = Path("artifacts") / "trading_floor.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tf_events(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL, agent TEXT NOT NULL, action TEXT NOT NULL,
  status TEXT NOT NULL, detail TEXT, payload TEXT
);
CREATE TABLE IF NOT EXISTS tf_opportunities(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL, symbol TEXT NOT NULL, timeframe TEXT NOT NULL,
  rank REAL, price REAL, spread REAL, atr_pips REAL, momentum REAL,
  volatility REAL, tick_activity REAL, session TEXT, score REAL,
  metrics TEXT, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tf_setups(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL, symbol TEXT NOT NULL, side TEXT NOT NULL,
  entry REAL, entry_low REAL, entry_high REAL, sl REAL, tp REAL,
  confidence REAL, reason TEXT, evidence TEXT, regime TEXT,
  ai_provider TEXT, status TEXT, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tf_research(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL, kind TEXT NOT NULL, headline TEXT,
  summary TEXT, sentiment REAL, impact TEXT, source_url TEXT,
  source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tf_risk_decisions(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL, setup_id TEXT, symbol TEXT, side TEXT,
  verdict TEXT NOT NULL, rules TEXT, sizing TEXT, notes TEXT,
  source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tf_orders(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL, decision_id TEXT, symbol TEXT, side TEXT,
  volume REAL, order_type TEXT, price REAL, sl REAL, tp REAL,
  status TEXT NOT NULL, reason TEXT, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tf_fills(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL, order_id INTEGER, decision_id INTEGER, ticket TEXT,
  symbol TEXT, side TEXT, volume REAL, price REAL, sl REAL, tp REAL,
  status TEXT NOT NULL, close_price REAL, realized_pnl REAL, closed_utc TEXT,
  source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tf_positions(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL, ticket TEXT, symbol TEXT, side TEXT,
  volume REAL, entry REAL, current REAL, sl REAL, tp REAL,
  floating_pnl REAL, status TEXT DEFAULT 'OPEN', close_price REAL,
  realized_pnl REAL, closed_utc TEXT, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tf_equity(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL, balance REAL, equity REAL, floating REAL,
  drawdown_pct REAL, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tf_lessons(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_utc TEXT NOT NULL, category TEXT, lesson TEXT NOT NULL,
  evidence TEXT, status TEXT, review_id INTEGER
);
CREATE TABLE IF NOT EXISTS tf_rules(
  name TEXT PRIMARY KEY, value TEXT NOT NULL, updated_utc TEXT NOT NULL,
  origin TEXT
);
CREATE TABLE IF NOT EXISTS tf_daily_reviews(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_utc TEXT NOT NULL, metrics TEXT, failures TEXT,
  lessons_created INTEGER, notes TEXT
);
CREATE TABLE IF NOT EXISTS tf_backtests(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL, symbol TEXT NOT NULL, strategy TEXT NOT NULL,
  timeframe TEXT NOT NULL, bars INTEGER, source TEXT, result_json TEXT
);
CREATE TABLE IF NOT EXISTS tf_agent_state(
  agent TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,
  updated_utc TEXT NOT NULL,
  PRIMARY KEY (agent, key)
);
"""


class TradingFloorStore:
    """Thread-safe-enough sqlite wrapper (single connection + lock)."""

    def __init__(self, db_path: str | os.PathLike[str] | None = None):
        path = Path(db_path or os.environ.get("NEXUS_TRADING_FLOOR_DB") or _DEFAULT_DB)
        # SECTION 13 (S13-3): distinguish fresh provisioning from an EXISTING
        # database. A missing file/parent directory legitimately means "first
        # run" (fresh-install bootstrap, bug298) — but per §13 it must be
        # EXPLICIT, never silent: a deleted/lost DB file is indistinguishable
        # from fresh install at this layer, so the provisioning is logged
        # loudly and recorded as a durable event.
        fresh_provision = not path.exists()
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(_SCHEMA)
            # additive migrations for DBs created before these columns existed
            for stmt in (
                "ALTER TABLE tf_fills ADD COLUMN decision_id INTEGER",
                "ALTER TABLE tf_fills ADD COLUMN close_price REAL",
                "ALTER TABLE tf_fills ADD COLUMN realized_pnl REAL",
                "ALTER TABLE tf_fills ADD COLUMN closed_utc TEXT",
                "ALTER TABLE tf_positions ADD COLUMN status TEXT DEFAULT 'OPEN'",
                "ALTER TABLE tf_positions ADD COLUMN close_price REAL",
                "ALTER TABLE tf_positions ADD COLUMN realized_pnl REAL",
                "ALTER TABLE tf_positions ADD COLUMN closed_utc TEXT",
            ):
                try:
                    self._conn.execute(stmt)
                except sqlite3.OperationalError:
                    pass  # column already present
            self._conn.commit()
        if fresh_provision:
            import logging as _logging

            _logging.getLogger("nexus_scalp.agents.store").warning(
                "trading-floor DB provisioned NEW (path=%s) — no prior state "
                "present; a lost/deleted file is indistinguishable from a "
                "fresh install at this layer (S13-3 explicit signal)",
                path,
            )
            try:
                self.event("store", "db_provisioned", "NEW", str(path))
            except Exception:
                pass
    def execute(self, sql: str, params: tuple | list = ()) -> int:
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return int(cur.lastrowid or 0)

    def query(self, sql: str, params: tuple | list = ()) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def event(
        self, agent: str, action: str, status: str, detail: str = "", payload: dict | None = None
    ) -> int:
        return self.execute(
            "INSERT INTO tf_events(ts_utc, agent, action, status, detail, payload) "
            "VALUES (?,?,?,?,?,?)",
            (
                time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                agent,
                action,
                status,
                detail,
                json.dumps(payload) if payload else None,
            ),
        )

    # ---- agent state kv --------------------------------------------------
    def set_state(self, agent: str, key: str, value: Any) -> None:
        self.execute(
            "INSERT OR REPLACE INTO tf_agent_state(agent, key, value, updated_utc) "
            "VALUES (?,?,?,?)",
            (agent, key, json.dumps(value), time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
        )

    def get_state(self, agent: str, key: str, default: Any = None) -> Any:
        rows = self.query("SELECT value FROM tf_agent_state WHERE agent=? AND key=?", (agent, key))
        if not rows:
            return default
        try:
            return json.loads(rows[0]["value"])
        except (TypeError, ValueError):
            return default

    def close(self) -> None:
        with self._lock:
            self._conn.close()
