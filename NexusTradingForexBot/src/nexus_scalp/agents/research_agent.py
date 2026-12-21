"""AGENT 3 — Research (news / catalyst / sentiment).

Input : REAL ingested news rows in tf_research, populated from the engine's own
        news/calendar workers (artifacts/news.db: news_articles +
        calendar_events) via ingest_from_engine(). No fabricated headlines,
        sentiment or impact — items without real metadata keep NULL fields.
Work  : summarise real items, flag high-impact events / blackout windows over a
        DEFINED window (news: past 24h; calendar: past 24h .. next 4h), so old
        items can never keep a blackout active forever.

HONESTY: when nothing has been ingested and the engine news DB is absent/empty,
the response is exactly

    {"ok": false, "error": "NEWS_NOT_INGESTED", ...}

— never fabricated headlines, scores or sentiment.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from nexus_scalp.agents.contracts import (
    SOURCE_DB_RECORDED,
    ErrorCodes,
    envelope,
    error_envelope,
    now_iso,
)

# ---- blackout window policy (documented; audit item D) ----------------------
NEWS_LOOKBACK_HOURS = 24  # news items older than 24h never block
CALENDAR_LOOKAHEAD_HOURS = 4  # scheduled HIGH events block up to 4h ahead
CALENDAR_LOOKBACK_HOURS = 24

_ENGINE_DB_DEFAULT = Path("artifacts") / "news.db"


def _parse_ts(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        s = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    except (TypeError, ValueError):
        return None


def map_impact(raw: Any) -> str | None:
    """Deterministic importance -> HIGH/MEDIUM/LOW; unknown -> None (never invented)."""
    s = str(raw or "").strip().upper()
    if s in ("HIGH", "MAJOR", "CRITICAL"):
        return "HIGH"
    if s in ("MEDIUM", "MODERATE", "NORMAL"):
        return "MEDIUM"
    if s in ("LOW", "MINOR"):
        return "LOW"
    return None


class ResearchAgent:
    name = "research"

    def __init__(self, gateway, store):
        self.gateway = gateway
        self.store = store

    # ---- ingest (real items only; never invented) --------------------------
    def ingest(self, items: list[dict[str, Any]]) -> int:
        n = 0
        for it in items:
            if not it.get("headline") and not it.get("summary"):
                continue
            ts = it.get("ts_utc") or now_iso()  # preserve real event time when given
            self.store.execute(
                "INSERT INTO tf_research(ts_utc, kind, headline, summary, sentiment,"
                " impact, source_url, source) VALUES (?,?,?,?,?,?,?,?)",
                (
                    ts,
                    it.get("kind", "news"),
                    it.get("headline"),
                    it.get("summary"),
                    it.get("sentiment"),
                    it.get("impact"),
                    it.get("source_url"),
                    it.get("source", SOURCE_DB_RECORDED),
                ),
            )
            n += 1
        if n:
            self.store.event(self.name, "ingest_news", "PASS", f"{n} items ingested")
        return n

    # ---- ingest from the ENGINE's real news/calendar tables -----------------
    def ingest_from_engine(
        self, engine_db: str | os.PathLike[str] | None = None, max_rows: int = 200
    ) -> int:
        """Read recent rows from the engine's own news DB (artifacts/news.db —
        `news_articles` written by the news worker, `calendar_events` by the
        calendar worker) and mirror them into tf_research with their ORIGINAL
        timestamps. Returns the number of new rows. Degrades to 0 (and an
        event) when the DB/tables are absent — never fabricates items.
        """
        db_path = Path(engine_db or os.environ.get("NEXUS_NEWS_DB") or _ENGINE_DB_DEFAULT)
        if not db_path.exists():
            self.store.event(
                self.name, "ingest_from_engine", "NOT_VERIFIED", f"engine news db absent: {db_path}"
            )
            return 0
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            conn.row_factory = sqlite3.Row
        except sqlite3.Error as exc:
            self.store.event(
                self.name, "ingest_from_engine", "NOT_VERIFIED", f"cannot open {db_path}: {exc}"
            )
            return 0
        try:
            tables = {
                r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            existing = {
                (r.get("headline"), r.get("ts_utc"))
                for r in self.store.query(
                    "SELECT headline, ts_utc FROM tf_research ORDER BY id DESC LIMIT 1000"
                )
            }
            items: list[dict[str, Any]] = []

            if "calendar_events" in tables:
                for r in conn.execute(
                    "SELECT * FROM calendar_events ORDER BY scheduled_at DESC LIMIT ?", (max_rows,)
                ):
                    key = (r["title"], r["scheduled_at"])
                    if key in existing:
                        continue
                    items.append(
                        {
                            "kind": "calendar_event",
                            "headline": r["title"],
                            "summary": (
                                f"{r['country']} · scheduled {r['scheduled_at']} · "
                                f"actual={r['actual'] or '—'} forecast={r['forecast'] or '—'} "
                                f"previous={r['previous'] or '—'}"
                            ),
                            "sentiment": None,  # only ever real values; calendar has none
                            "impact": map_impact(r["importance"]),
                            "source_url": r["source_url"] or None,
                            "ts_utc": r["scheduled_at"],
                            "source": "DB_RECORDED",
                        }
                    )
            if "news_articles" in tables:
                for r in conn.execute(
                    "SELECT * FROM news_articles WHERE is_duplicate=0 "
                    "ORDER BY published_at DESC LIMIT ?",
                    (max_rows,),
                ):
                    key = (r["title"], r["published_at"])
                    if key in existing:
                        continue
                    items.append(
                        {
                            "kind": "news",
                            "headline": r["title"],
                            "summary": r["summary"] or None,
                            "sentiment": None,  # no real sentiment analysis -> NULL
                            "impact": map_impact(r["importance"]),
                            "source_url": r["canonical_url"] or None,
                            "ts_utc": r["published_at"],
                            "source": "DB_RECORDED",
                        }
                    )
            n = self.ingest(items) if items else 0
            if not n:
                self.store.event(
                    self.name,
                    "ingest_from_engine",
                    "PASS",
                    f"engine db present ({db_path}) — 0 new rows",
                )
            return n
        except sqlite3.Error as exc:
            self.store.event(
                self.name, "ingest_from_engine", "NOT_VERIFIED", f"engine db read failed: {exc}"
            )
            return 0
        finally:
            conn.close()

    # ---- blackout policy (shared by context + blackout_active) --------------
    @staticmethod
    def _blackout_from_rows(rows: list[dict[str, Any]]) -> tuple[bool, list[dict[str, Any]]]:
        now = datetime.now(UTC)
        cutoff_past = now - timedelta(hours=NEWS_LOOKBACK_HOURS)
        cal_past = now - timedelta(hours=CALENDAR_LOOKBACK_HOURS)
        cal_future = now + timedelta(hours=CALENDAR_LOOKAHEAD_HOURS)
        active: list[dict[str, Any]] = []
        for r in rows:
            if (r.get("impact") or "").upper() != "HIGH":
                continue
            ts = _parse_ts(r.get("ts_utc"))
            if ts is None:
                continue  # undated item cannot assert a live blackout
            kind = (r.get("kind") or "news").lower()
            if kind == "calendar_event":
                in_window = cal_past <= ts <= cal_future
            else:
                in_window = cutoff_past <= ts <= now
            if in_window:
                active.append(
                    {"ts_utc": r.get("ts_utc"), "kind": kind, "headline": r.get("headline")}
                )
        return bool(active), active

    # ---- context for analyst/risk/dashboard -------------------------------
    def context(self, limit: int = 20) -> dict[str, Any]:
        try:
            self.ingest_from_engine()  # keep tf_research fed from real engine rows
        except Exception as exc:  # best-effort; never blocks the response
            self.store.event(self.name, "ingest_from_engine", "NOT_VERIFIED", str(exc))
        rows = self.store.query("SELECT * FROM tf_research ORDER BY id DESC LIMIT ?", (limit,))
        if not rows:
            self.store.event(self.name, "context", "NEWS_NOT_INGESTED", "tf_research empty")
            return error_envelope(
                ErrorCodes.NEWS_NOT_INGESTED,
                "no news/catalyst items ingested — engine news db "
                "(artifacts/news.db) empty or absent",
                extra={"table": "tf_research", "rows": 0},
            )

        impacts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
        sentiments = []
        for r in rows:
            imp = (r.get("impact") or "LOW").upper()
            impacts[imp] = impacts.get(imp, 0) + 1
            if r.get("sentiment") is not None:
                try:
                    sentiments.append(float(r["sentiment"]))
                except (TypeError, ValueError):
                    pass

        blackout, active_items = self._blackout_from_rows(rows)
        avg_sent = round(sum(sentiments) / len(sentiments), 3) if sentiments else None
        items = [
            {
                k: r[k]
                for k in (
                    "ts_utc",
                    "kind",
                    "headline",
                    "summary",
                    "sentiment",
                    "impact",
                    "source_url",
                    "source",
                )
                if k in r
            }
            for r in rows
        ]
        return envelope(
            {
                "items": items,
                "summary": {
                    "count": len(rows),
                    "impact_counts": impacts,
                    "avg_sentiment": avg_sent,
                    "high_impact_blackout": blackout,
                    "blackout_items": active_items,
                    "blackout_window": {
                        "news_hours": NEWS_LOOKBACK_HOURS,
                        "calendar_past_hours": CALENDAR_LOOKBACK_HOURS,
                        "calendar_ahead_hours": CALENDAR_LOOKAHEAD_HOURS,
                    },
                },
                "source_note": "items mirror real engine rows (DB_RECORDED); "
                "sentiment NULL unless a real score exists",
            },
            source=SOURCE_DB_RECORDED,
        )

    def blackout_active(self) -> bool | None:
        """True/False when news exists, None when nothing ingested (fail-closed
        labelling — risk manager shows NOT_VERIFIED instead of a fake PASS)."""
        rows = self.store.query("SELECT * FROM tf_research ORDER BY id DESC LIMIT 200")
        if not rows:
            return None
        blackout, _ = self._blackout_from_rows(rows)
        return blackout
