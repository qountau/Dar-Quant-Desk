"""Compatibility checks for the canonical news-context schema field order."""

from __future__ import annotations

from nexus_scalp.model_generation.models import (
    NewsContextSchema,
    SampleContract,
    default_news_context_schema,
)
from nexus_scalp.news_context_contract import NEWS_CONTEXT_FIELDS

_EXPECTED_V1_FIELDS = (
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


def test_news_context_field_order_is_v1_compatible() -> None:
    """The shared constant preserves the exact pre-extraction v1 vector order."""
    schema = default_news_context_schema()
    assert NEWS_CONTEXT_FIELDS == _EXPECTED_V1_FIELDS
    assert tuple(schema.fields) == _EXPECTED_V1_FIELDS
    assert schema.dimension == len(_EXPECTED_V1_FIELDS) == 12


def test_news_context_schema_round_trip_and_vectorization() -> None:
    """Pydantic serialization preserves schema metadata and vector position."""
    schema = default_news_context_schema()
    payload = schema.model_dump(mode="json")
    restored = NewsContextSchema.model_validate_json(schema.model_dump_json())
    assert restored.model_dump(mode="json") == payload

    vector = restored.vectorize(
        {
            "xauusd_relevance": 0.75,
            "confidence": None,
            "news_state": "NOT_NUMERIC",
        }
    )
    assert len(vector) == 12
    assert vector[restored.fields.index("xauusd_relevance")] == 0.75
    assert vector[restored.fields.index("confidence")] == 0.0
    assert vector[restored.fields.index("news_state")] == 0.0


def test_sample_contract_serialization_keeps_news_context_compatibility() -> None:
    """Training sample consumers retain news IDs/context through JSON round-trip."""
    sample = SampleContract(
        sample_id="schema-compatibility-test",
        timestamp="2026-12-13T12:00:00Z",
        feature_vector=[0.0] * 50,
        news_context={"xauusd_relevance": 0.75},
        news_context_schema_id="news_context_v1",
    )
    restored = SampleContract.model_validate_json(sample.model_dump_json())
    assert restored.news_context_schema_id == "news_context_v1"
    assert restored.news_context == {"xauusd_relevance": 0.75}
    assert restored.model_dump(mode="json") == sample.model_dump(mode="json")
