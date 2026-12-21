"""Controlled status transitions. No automatic promotion to live."""

from __future__ import annotations

from typing import Dict, List, Optional, Set


# Allowed transitions (from -> set of allowed to)
ALLOWED_TRANSITIONS: Dict[str, Set[str]] = {
    "RESEARCH_CANDIDATE": {
        "SCHEMA_VALIDATION_FAILED",
        "DUPLICATE_REJECTED",
        "IMPLEMENTATION_PENDING",
        "REJECTED",
    },
    "SCHEMA_VALIDATION_FAILED": {"REJECTED"},
    "DUPLICATE_REJECTED": {"REJECTED"},
    "IMPLEMENTATION_PENDING": {
        "IMPLEMENTATION_READY",
        "REJECTED",
    },
    "IMPLEMENTATION_READY": {
        "BACKTEST_PENDING",
        "REJECTED",
    },
    "BACKTEST_PENDING": {
        "BACKTEST_FAILED",
        "BACKTEST_INCONCLUSIVE",
        "BACKTEST_PASS",
        "REJECTED",
    },
    "BACKTEST_FAILED": {"REJECTED", "GOVERNANCE_REVIEW_PENDING"},
    "BACKTEST_INCONCLUSIVE": {"REJECTED", "GOVERNANCE_REVIEW_PENDING"},
    "BACKTEST_PASS": {
        "OUT_OF_SAMPLE_PENDING",
        "GOVERNANCE_REVIEW_PENDING",
    },
    "OUT_OF_SAMPLE_PENDING": {
        "OUT_OF_SAMPLE_FAILED",
        "ROBUSTNESS_PENDING",
        "REJECTED",
    },
    "OUT_OF_SAMPLE_FAILED": {"REJECTED"},
    "ROBUSTNESS_PENDING": {
        "ROBUSTNESS_FAILED",
        "GOVERNANCE_REVIEW_PENDING",
        "REJECTED",
    },
    "ROBUSTNESS_FAILED": {"REJECTED"},
    "GOVERNANCE_REVIEW_PENDING": {
        "OWNER_APPROVAL_REQUIRED",
        "REJECTED",
    },
    "OWNER_APPROVAL_REQUIRED": {"REJECTED"},  # No auto-live
    "REJECTED": set(),  # terminal
}

# Statuses that must never be set by this package
FORBIDDEN_STATUSES = {
    "CHAMPION",
    "APPROVED_FOR_LIVE",
    "LIVE_EXECUTION_ENABLED",
    "LIVE",
}


class StatusManager:
    """Enforces allowed lifecycle transitions. Never promotes to live."""

    def __init__(self):
        self.allowed = ALLOWED_TRANSITIONS
        self.forbidden = FORBIDDEN_STATUSES

    def can_transition(self, from_status: str, to_status: str) -> bool:
        if to_status in self.forbidden:
            return False
        allowed = self.allowed.get(from_status, set())
        return to_status in allowed

    def validate_transition(self, from_status: str, to_status: str) -> None:
        if to_status in self.forbidden:
            raise ValueError(
                f"Forbidden status '{to_status}'. "
                "This package never promotes strategies to live execution."
            )
        if not self.can_transition(from_status, to_status):
            raise ValueError(
                f"Illegal transition: {from_status} -> {to_status}. "
                f"Allowed: {sorted(self.allowed.get(from_status, set()))}"
            )

    def next_statuses(self, current: str) -> List[str]:
        return sorted(self.allowed.get(current, set()))
