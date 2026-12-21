"""Schema validation tests."""

import json
from pathlib import Path

import pytest

from strategy_research.schema_validator import SchemaValidator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schemas" / "strategy_package.schema.json"
SAMPLES = ROOT / "examples" / "sample_strategies"


@pytest.fixture
def validator():
    return SchemaValidator(SCHEMA)


def test_schema_loads(validator):
    assert validator.schema["$id"].endswith("v1.0.0")


def test_valid_samples(validator):
    for sample in SAMPLES.glob("*.json"):
        if sample.name.startswith("INVALID"):
            continue
        is_valid, errors, pkg = validator.validate_file(sample)
        assert is_valid, f"{sample.name} failed: {errors}"
        assert pkg["validation_status"] == "RESEARCH_CANDIDATE"
        assert "UNTESTED" in pkg["labels"]
        assert "NOT_APPROVED_FOR_LIVE" in pkg["labels"]


def test_invalid_missing_required(validator):
    bad = {
        "schema_version": "1.0.0",
        "strategy_id": "STRAT-2026-12-21-BAD",
        # missing most required fields
    }
    is_valid, errors = validator.validate(bad)
    assert not is_valid
    assert len(errors) > 5


def test_invalid_wrong_risk(validator):
    # Load a valid sample and break the risk mandate
    sample = next(SAMPLES.glob("*.json"))
    with open(sample) as f:
        pkg = json.load(f)
    pkg["strategy_risk_interface"]["risk_per_trade_pct"] = 1.0  # forbidden
    is_valid, errors = validator.validate(pkg)
    assert not is_valid
    assert any("risk_per_trade_pct" in e for e in errors)


def test_invalid_schema_version(validator):
    sample = next(SAMPLES.glob("*.json"))
    with open(sample) as f:
        pkg = json.load(f)
    pkg["schema_version"] = "0.9.0"
    is_valid, errors = validator.validate(pkg)
    assert not is_valid
