"""AGENT 3 — Research (news / catalyst / sentiment).

Input : real ingested news rows (tf_research table + any news subsystem
        tables that exist), economic calendar if present, configured sources.
Work  : summarise real items, flag high-impact events / blackout windows,
        score sentiment with timestamps and source URLs.

HONESTY: when nothing has been ingested the response is exactly

    {"ok": false, "error": "NEWS_NOT_INGESTED", ...}

— never fabricated headlines, scores or sentiment.
"""
from __future__ import annotations

import json
from typing import Any

from nexus_scalp.agents.contracts import (
    SOURCE_DB_RECORDED,
    ErrorCodes,
    envelope,
    error_envelope,
    now_iso,
)


class ResearchAgent:
    name = "research"

    def __init__(self, gateway, store):
        self.gateway = gateway
        self.store = store

    # ---- ingest (real items only; called by a fetcher/CLI, never invented) --
    def ingest(self, items: list[dict[str, Any]]) -> int:
        n = 0
        for it in items:
            if not it.get("headline") and not it.get("summary"):
                continue
            self.store.execute(
                "INSERT INTO tf_research(ts_utc, kind, headline, summary, sentiment,"
                " impact, source_url, source) VALUES (?,?,?,?,?,?,?,?)",
                (now_iso(), it.get("kind", "news"), it.get("headline"),
                 it.get("summary"), it.get("sentiment"), it.get("impact"),
                 it.get("source_url"), it.get("source", SOURCE_DB_RECORDED)),
            )
            n += 1
        if n:
            self.store.event(self.name, "ingest_news", "PASS", f"{n} items ingested")
        return n

    # ---- context for analyst/risk/dashboard -------------------------------
    def context(self, limit: int = 20) -> dict[str, Any]:
        rows = self.store.query(
            "SELECT * FROM tf_research ORDER BY id DESC LIMIT ?", (limit,))
        if not rows:
            self.store.event(self.name, "context", "NEWS_NOT_INGESTED", "tf_research empty")
            return error_envelope(
                ErrorCodes.NEWS_NOT_INGESTED,
                "no news/catalyst items have been ingested yet — run "
                "`nexus agents ingest-news` or wire a news source",
                extra={"table": "tf_research", "rows": 0},
            )

        impacts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
        sentiments = []
        blackout = False
        for r in rows:
            imp = (r.get("impact") or "LOW").upper()
            impacts[imp] = impacts.get(imp, 0) + 1
            if r.get("sentiment") is not None:
                try:
                    sentiments.append(float(r["sentiment"]))
                except (TypeError, ValueError):
                    pass
            if imp == "HIGH":
                blackout = True

        avg_sent = round(sum(sentiments) / len(sentiments), 3) if sentiments else None
        items = [{k: r[k] for k in ("ts_utc", "kind", "headline", "summary",
                                    "sentiment", "impact", "source_url", "source")
                  if k in r} for r in rows]
        return envelope(
            {
                "items": items,
                "summary": {
                    "count": len(rows),
                    "impact_counts": impacts,
                    "avg_sentiment": avg_sent,
                    "high_impact_blackout": blackout,
                },
                "source_note": "all items read from tf_research (DB_RECORDED)",
            },
            source=SOURCE_DB_RECORDED,
        )

    def blackout_active(self) -> bool | None:
        """True/False when news exists, None when nothing ingested (fail-closed
        labelling — risk manager shows NOT_VERIFIED instead of a fake PASS)."""
        rows = self.store.query(
            "SELECT impact FROM tf_research ORDER BY id DESC LIMIT 50")
        if not rows:
            return None
        return any((r.get("impact") or "").upper() == "HIGH" for r in rows)
