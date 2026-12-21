from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import yaml

from tools.mt5_local_bridge.profile import APPROVED_PAIRS, APPROVED_RISK, validate_profile

ROOT = Path(__file__).resolve().parents[2]


def _template() -> dict:
    return yaml.safe_load(
        (ROOT / "configs/mt5_demo/broker.example.yaml").read_text(encoding="utf-8")
    )


def test_readonly_profile_is_structurally_safe_but_entries_are_blocked():
    result = validate_profile(_template())
    assert result.ready
    assert result.entry_eligible is False
    assert result.errors == ()
    assert any("unresolved broker symbol aliases" in item for item in result.blockers)
    assert any("spread_limit_points" in item for item in result.blockers)
    assert any("news_calendar_source" in item for item in result.blockers)


def test_approved_mandate_values_are_exact_and_profile_limits_are_not_loosened():
    profile = _template()
    assert tuple(profile["symbols"]["approved_forex_pairs"]) == APPROVED_PAIRS
    assert profile["symbols"]["xauusd_enabled"] is False
    assert isinstance(profile["risk_guardrails"], dict)
    for key, value in APPROVED_RISK.items():
        assert profile["risk_guardrails"][key] == value
    profile["risk_guardrails"]["max_accepted_entries_per_eat_day"] = 30
    result = validate_profile(profile)
    assert not result.ready
    assert any("max_accepted_entries_per_eat_day must remain exactly 6" in e for e in result.errors)


def test_profile_rejects_mode_drift_xauusd_and_any_execution_enablement():
    profile = _template()
    profile["mode"] = "LIVE"
    profile["symbols"]["xauusd_enabled"] = True
    profile["risk_guardrails"]["entries_enabled"] = True
    result = validate_profile(profile)
    assert not result.ready
    assert any("mode must be exactly READ_ONLY" in e for e in result.errors)
    assert any("XAUUSD must remain disabled" in e for e in result.errors)
    assert any("entries_enabled must be False" in e for e in result.errors)


def test_profile_rejects_inline_passwords_and_login_switching():
    profile = _template()
    profile["terminal"]["password"] = "do-not-store"
    profile["terminal"]["login_or_switch_account"] = True
    result = validate_profile(profile)
    assert not result.ready
    assert any("must not contain a credential" in e for e in result.errors)
    assert any("login_or_switch_account must be false" in e for e in result.errors)


def test_ambiguous_aliases_are_blockers_and_not_silently_selected():
    profile = _template()
    profile["symbols"]["broker_aliases"]["EURUSD"] = "EURUSD.a"
    profile["symbols"]["broker_aliases"]["GBPUSD"] = "EURUSD.a"
    result = validate_profile(profile)
    assert result.ready
    assert result.entry_eligible is False
    assert any("duplicate broker aliases" in item for item in result.blockers)


def test_profile_validation_does_not_mutate_input():
    profile = _template()
    original = deepcopy(profile)
    validate_profile(profile)
    assert profile == original
