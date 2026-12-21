"""Fingerprint stability and determinism tests."""

import json
from pathlib import Path

import pytest

from strategy_research.fingerprint import StrategyFingerprinter

SAMPLES = Path(__file__).resolve().parents[1] / "examples" / "sample_strategies"


@pytest.fixture
def fp():
    return StrategyFingerprinter()


def test_deterministic(fp):
    sample = next(SAMPLES.glob("*.json"))
    with open(sample) as f:
        pkg = json.load(f)
    a = fp.fingerprint(pkg)
    b = fp.fingerprint(pkg)
    assert a == b
    assert len(a) == 64  # sha256


def test_different_strategies_differ(fp):
    pkgs = []
    for sample in sorted(SAMPLES.glob("*.json")):
        with open(sample) as f:
            pkgs.append(json.load(f))
    fps = [fp.fingerprint(p) for p in pkgs]
    assert len(set(fps)) == len(fps)


def test_cosmetic_change_same_fingerprint(fp):
    sample = next(SAMPLES.glob("*.json"))
    with open(sample) as f:
        pkg = json.load(f)
    original = fp.fingerprint(pkg)
    pkg["strategy_name"] = "Completely Different Name"
    pkg["research_hypothesis"] = "Changed text that should not affect logic fingerprint"
    pkg["created_at"] = "2099-01-01T00:00:00Z"
    assert fp.fingerprint(pkg) == original
