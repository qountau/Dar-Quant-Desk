"""Ingestion pipeline tests using temporary directories."""

import json
import shutil
from pathlib import Path

import pytest

from strategy_research.ingestion import IngestionPipeline
from strategy_research.queue_manager import QueueManager

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "examples" / "sample_strategies"


@pytest.fixture
def tmp_env(tmp_path):
    """Create a temporary package environment."""
    # Copy schema
    schema_dir = tmp_path / "schemas"
    schema_dir.mkdir()
    shutil.copy(ROOT / "schemas" / "strategy_package.schema.json", schema_dir)

    # Data dirs
    for d in ["incoming", "processed", "rejected", "registry", "handoffs/research", "handoffs/backtest"]:
        (tmp_path / "data" / d).mkdir(parents=True)

    (tmp_path / "output" / "daily_reports").mkdir(parents=True)

    # Copy one sample into incoming
    sample = next(SAMPLES.glob("STRAT-2026-12-21-MOM001.json"))
    shutil.copy(sample, tmp_path / "data" / "incoming" / sample.name)

    return tmp_path


def test_successful_ingestion(tmp_env):
    pipe = IngestionPipeline(base_dir=tmp_env)
    summary = pipe.run_batch()
    assert summary["processed_count"] == 1
    assert summary["success_count"] == 1
    result = summary["results"][0]
    assert result["success"] is True
    assert result["status"] == "RESEARCH_CANDIDATE"
    assert result["fingerprint"] is not None
    assert result["research_handoff"] is not None
    assert result["backtest_handoff"] is not None
    assert "UNTESTED" in result["backtest_handoff"]["labels"] or result["backtest_handoff"]["backtest_status"] == "UNTESTED"


def test_duplicate_rejection(tmp_env):
    pipe = IngestionPipeline(base_dir=tmp_env)
    # First ingestion
    pipe.run_batch()
    # Put the same file again
    sample = next(SAMPLES.glob("STRAT-2026-12-21-MOM001.json"))
    shutil.copy(sample, tmp_env / "data" / "incoming" / "dup.json")
    summary = pipe.run_batch()
    assert summary["processed_count"] == 1
    result = summary["results"][0]
    assert result["success"] is False
    assert result["status"] == "DUPLICATE_REJECTED"


def test_invalid_schema_rejection(tmp_env):
    bad = {"schema_version": "1.0.0", "strategy_id": "STRAT-BAD"}
    bad_path = tmp_env / "data" / "incoming" / "bad.json"
    with open(bad_path, "w") as f:
        json.dump(bad, f)
    pipe = IngestionPipeline(base_dir=tmp_env)
    # Clear the good sample first? Keep it; we process all
    # Remove the good one for this test
    for f in (tmp_env / "data" / "incoming").glob("STRAT-*.json"):
        f.unlink()
    summary = pipe.run_batch()
    assert summary["success_count"] == 0
    assert any("SCHEMA_VALIDATION_FAILED" in str(r.get("status")) or r.get("errors") for r in summary["results"])
