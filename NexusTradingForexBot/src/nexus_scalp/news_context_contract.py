"""Lightweight canonical news-context field order shared across model layers.

Kept outside ``model_generation`` so schema hashing and CLI status snapshots
can inspect the contract without importing the training/model package (and its
heavy tensor runtime).
"""

from __future__ import annotations

NEWS_CONTEXT_FIELDS: tuple[str, ...] = (
    "active_high_impact_events",
    "xauusd_relevance",
    "usd_relevance",
    "bullish_pressure",
    "bearish_pressure",
    "conflict_score",
    "novelty",
    "freshness",
    "confidence",
    "source_consensus",
    "news_state",
    "time_since_event_sec",
)
