"""Fail-closed validation for the Dar local READ_ONLY terminal-evidence profile.

``ready`` means only that the inert read-only collection profile is structurally
safe. The validator never enables trading; unresolved market/risk inputs remain
reported as blockers and entry_eligible is permanently false in this scaffold.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

APPROVED_PAIRS = (
    "EURUSD",
    "GBPUSD",
    "USDJPY",
    "USDCHF",
    "AUDUSD",
    "USDCAD",
    "NZDUSD",
    "GBPJPY",
    "EURJPY",
)
APPROVED_RISK = {
    "risk_per_trade_percent": 0.25,
    "daily_loss_limit_percent": 1.0,
    "max_overall_drawdown_percent": 5.0,
    "max_aggregate_open_risk_percent": 0.75,
    "max_effective_portfolio_leverage": 2.0,
    "max_concurrent_positions": 3,
    "max_accepted_entries_per_eat_day": 6,
    "max_accepted_entries_per_symbol_per_eat_day": 2,
}


@dataclass(frozen=True)
class ProfileCheck:
    ready: bool
    errors: tuple[str, ...]
    blockers: tuple[str, ...]
    entry_eligible: bool = False


def _get(data: dict[str, Any], dotted: str, default: Any = None) -> Any:
    value: Any = data
    for part in dotted.split("."):
        if not isinstance(value, dict) or part not in value:
            return default
        value = value[part]
    return value


def _find_inline_secrets(node: Any, prefix: str = "") -> list[str]:
    errors: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            name = str(key).casefold()
            if any(token in name for token in ("password", "secret", "api_key", "access_token")):
                if value not in (None, ""):
                    errors.append(f"{path} must not contain a credential")
            errors.extend(_find_inline_secrets(value, path))
    elif isinstance(node, list):
        for idx, value in enumerate(node):
            errors.extend(_find_inline_secrets(value, f"{prefix}[{idx}]"))
    return errors


def validate_profile(profile: Any) -> ProfileCheck:
    """Validate exact mandate values and ensure the profile cannot enable execution."""
    if not isinstance(profile, dict):
        return ProfileCheck(False, ("profile root must be a YAML object",), (), False)
    errors = _find_inline_secrets(profile)
    blockers: list[str] = []
    if profile.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    if profile.get("mode") != "READ_ONLY":
        errors.append("mode must be exactly READ_ONLY")
    terminal = profile.get("terminal")
    if not isinstance(terminal, dict):
        errors.append("terminal must be a mapping")
        terminal = {}
    for key, expected in {
        "auto_discover_existing_only": True,
        "launch_terminal": False,
        "login_or_switch_account": False,
        "require_operator_confirmation_before_profile_creation": True,
    }.items():
        if terminal.get(key) is not expected:
            errors.append(f"terminal.{key} must be {str(expected).lower()}")
    if terminal.get("account_identity_state") != "PENDING_LOCAL_APPROVAL":
        errors.append("terminal.account_identity_state must remain PENDING_LOCAL_APPROVAL")
    for forbidden in ("account_number", "password_env_var", "password", "login", "credentials"):
        if forbidden in terminal and terminal[forbidden] not in (None, ""):
            errors.append(
                f"terminal.{forbidden} is forbidden; discover identity from the active terminal"
            )

    symbols = profile.get("symbols")
    if not isinstance(symbols, dict):
        errors.append("symbols must be a mapping")
        symbols = {}
    if tuple(symbols.get("approved_forex_pairs", ())) != APPROVED_PAIRS:
        errors.append(
            "symbols.approved_forex_pairs must exactly match the nine-pair approved allowlist"
        )
    if symbols.get("xauusd_enabled") is not False:
        errors.append("XAUUSD must remain disabled")
    aliases = symbols.get("broker_aliases")
    if not isinstance(aliases, dict) or set(aliases) != set(APPROVED_PAIRS):
        errors.append("symbols.broker_aliases must contain exactly the nine approved Forex keys")
    else:
        resolved = [
            v.strip().casefold() for v in aliases.values() if isinstance(v, str) and v.strip()
        ]
        if len(resolved) != len(set(resolved)):
            blockers.append("duplicate broker aliases make symbol mapping ambiguous")
        unresolved = [
            pair
            for pair in APPROVED_PAIRS
            if not isinstance(aliases[pair], str) or not aliases[pair].strip()
        ]
        if unresolved:
            blockers.append("unresolved broker symbol aliases: " + ", ".join(unresolved))
    if symbols.get("timeframes") != ["M1", "M5", "M15", "H1"]:
        errors.append("symbols.timeframes must be [M1, M5, M15, H1]")
    if symbols.get("require_operator_resolution_if_ambiguous") is not True:
        errors.append("ambiguous broker symbol mappings must require explicit resolution")

    if _get(profile, "clock.display_timezone") != "Africa/Dar_es_Salaam":
        errors.append("clock.display_timezone must be Africa/Dar_es_Salaam")
    if _get(profile, "clock.canonical_storage_timezone") != "UTC":
        errors.append("clock.canonical_storage_timezone must be UTC")

    risk = profile.get("risk_guardrails")
    if not isinstance(risk, dict):
        errors.append("risk_guardrails must be a mapping")
        risk = {}
    for name, expected in APPROVED_RISK.items():
        actual = risk.get(name)
        if isinstance(expected, int):
            valid = isinstance(actual, int) and not isinstance(actual, bool) and actual == expected
        else:
            valid = (
                isinstance(actual, (int, float))
                and not isinstance(actual, bool)
                and float(actual) == expected
            )
        if not valid:
            errors.append(f"risk_guardrails.{name} must remain exactly {expected}")
    for key, expected in {
        "timezone": "Africa/Dar_es_Salaam",
        "daily_baseline": "EAT_DAY_START_ACTUAL_EQUITY",
        "fail_closed_if_baseline_unknown": True,
        "include_manual_positions": True,
        "block_if_unprotected_position": True,
        "reject_if_stop_risk_or_currency_conversion_unknown": True,
        "entries_enabled": False,
        "live_arming_enabled": False,
    }.items():
        if risk.get(key) != expected:
            errors.append(f"risk_guardrails.{key} must be {expected!r}")

    market = profile.get("market_controls", {})
    for key in (
        "spread_limit_points",
        "volatility_limit",
        "news_calendar_source",
        "news_blackout_minutes_before",
        "news_blackout_minutes_after",
        "rollover_window",
    ):
        if market.get(key) in (None, ""):
            blockers.append(
                f"market_controls.{key} is unconfigured; affected entries must remain blocked"
            )
    if market.get("reject_if_broker_session_unknown") is not True:
        errors.append("unknown broker sessions must fail closed")
    if market.get("stale_market_data_blocks_entries") is not True:
        errors.append("stale market data must block entries")

    supervision = profile.get("supervision", {})
    for key, expected in {
        "reconnect_to_existing_terminal": True,
        "launch_terminal_after_crash": False,
        "stop_new_entries_on_disconnect": True,
        "trading_enabled": False,
    }.items():
        if supervision.get(key) is not expected:
            errors.append(f"supervision.{key} must be {str(expected).lower()}")
    if profile.get("research", {}).get("no_synthetic_production_data") is not True:
        errors.append("synthetic data must never be labeled as production evidence")

    return ProfileCheck(not errors, tuple(errors), tuple(dict.fromkeys(blockers)), False)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate an inert Dar MT5 READ_ONLY evidence profile"
    )
    parser.add_argument("profile", type=Path)
    args = parser.parse_args()
    try:
        data = yaml.safe_load(args.profile.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        print(
            json.dumps(
                {
                    "ready": False,
                    "entry_eligible": False,
                    "errors": [f"cannot read profile: {type(exc).__name__}"],
                    "blockers": [],
                },
                indent=2,
            )
        )
        return 2
    result = validate_profile(data)
    print(
        json.dumps(
            {
                "ready": result.ready,
                "entry_eligible": result.entry_eligible,
                "errors": result.errors,
                "blockers": result.blockers,
            },
            indent=2,
        )
    )
    return 0 if result.ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
