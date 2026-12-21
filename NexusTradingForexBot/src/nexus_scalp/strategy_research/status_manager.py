"""Track-aware status transitions enforced at every persistence boundary.

Fixes D1 (registry.update_status accepted CHAMPION) and D7 (research vs
governance status share one column): each status track has its own allowed
transitions, and FORBIDDEN_STATUSES are rejected before any write. No code
path can ever set CHAMPION / APPROVED_FOR_LIVE / LIVE_EXECUTION_ENABLED / LIVE.
"""

from __future__ import annotations

from typing import Dict, List, Set

# Statuses that must never be set by any code path, on any track.
FORBIDDEN_STATUSES: Set[str] = {
    "CHAMPION",
    "APPROVED_FOR_LIVE",
    "LIVE_EXECUTION_ENABLED",
    "LIVE",
}

# ---- Research track (lifecycle chain of the v1.0.0 contract) ----
RESEARCH_TRANSITIONS: Dict[str, Set[str]] = {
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
        "BLOCKED_IMPLEMENTATION",
        "REJECTED",
    },
    "IMPLEMENTATION_READY": {
        "BACKTEST_PENDING",
        "REJECTED",
    },
    "BLOCKED_IMPLEMENTATION": {"IMPLEMENTATION_PENDING", "REJECTED"},
    "BACKTEST_PENDING": {
        "BACKTEST_PASS",
        "BACKTEST_FAILED",
        "BACKTEST_INCONCLUSIVE",
        "BLOCKED_DATA_UNAVAILABLE",
        "REJECTED",
    },
    "BACKTEST_PASS": {"OUT_OF_SAMPLE_PENDING", "GOVERNANCE_REVIEW_PENDING", "REJECTED"},
    "BACKTEST_FAILED": {"GOVERNANCE_REVIEW_PENDING", "REJECTED"},
    "BACKTEST_INCONCLUSIVE": {"GOVERNANCE_REVIEW_PENDING", "REJECTED"},
    "BLOCKED_DATA_UNAVAILABLE": {"BACKTEST_PENDING", "REJECTED"},
    "OUT_OF_SAMPLE_PENDING": {
        "OUT_OF_SAMPLE_PASS",
        "OUT_OF_SAMPLE_FAILED",
        "REJECTED",
    },
    "OUT_OF_SAMPLE_PASS": {"ROBUSTNESS_PENDING", "GOVERNANCE_REVIEW_PENDING", "REJECTED"},
    "OUT_OF_SAMPLE_FAILED": {"REJECTED"},
    "ROBUSTNESS_PENDING": {
        "ROBUSTNESS_PASS",
        "ROBUSTNESS_FAILED",
        "REJECTED",
    },
    "ROBUSTNESS_PASS": {"GOVERNANCE_REVIEW_PENDING", "REJECTED"},
    "ROBUSTNESS_FAILED": {"REJECTED"},
    "GOVERNANCE_REVIEW_PENDING": {"OWNER_APPROVAL_REQUIRED", "REJECTED"},
    "OWNER_APPROVAL_REQUIRED": {"REJECTED"},  # owner-only authority; no auto-live
    "REJECTED": set(),  # terminal
}

# ---- Backtest evidence track ----
BACKTEST_TRANSITIONS: Dict[str, Set[str]] = {
    "UNTESTED": {"PENDING", "NOT_APPLICABLE"},
    "PENDING": {"RUNNING", "BLOCKED_DATA_UNAVAILABLE", "NOT_APPLICABLE"},
    "RUNNING": {"PASSED", "FAILED", "INCONCLUSIVE", "BLOCKED_DATA_UNAVAILABLE"},
    "BLOCKED_DATA_UNAVAILABLE": {"PENDING", "NOT_APPLICABLE"},
    "PASSED": set(),  # evidence terminal; re-runs create new evidence rows
    "FAILED": set(),
    "INCONCLUSIVE": set(),
    "NOT_APPLICABLE": set(),
}

# ---- OOS / robustness evidence tracks ----
OOS_TRANSITIONS: Dict[str, Set[str]] = {
    "UNTESTED": {"PENDING", "NOT_APPLICABLE"},
    "PENDING": {"PASSED", "FAILED", "BLOCKED_DATA_UNAVAILABLE"},
    "BLOCKED_DATA_UNAVAILABLE": {"PENDING", "NOT_APPLICABLE"},
    "PASSED": set(),
    "FAILED": set(),
    "NOT_APPLICABLE": set(),
}

ROBUSTNESS_TRANSITIONS: Dict[str, Set[str]] = {
    "UNTESTED": {"PENDING", "NOT_APPLICABLE"},
    "PENDING": {"PASSED", "FAILED", "BLOCKED_DATA_UNAVAILABLE"},
    "BLOCKED_DATA_UNAVAILABLE": {"PENDING", "NOT_APPLICABLE"},
    "PASSED": set(),
    "FAILED": set(),
    "NOT_APPLICABLE": set(),
}

# ---- Governance track ----
GOVERNANCE_TRANSITIONS: Dict[str, Set[str]] = {
    "NOT_STARTED": {"GOVERNANCE_REVIEW_PENDING"},
    "GOVERNANCE_REVIEW_PENDING": {"OWNER_APPROVAL_REQUIRED", "REJECTED"},
    "OWNER_APPROVAL_REQUIRED": {"REJECTED"},  # owner resolves outside this system
    "REJECTED": set(),
}

# ---- Promotion track: code may only ever mark eligibility, never promote ----
PROMOTION_TRANSITIONS: Dict[str, Set[str]] = {
    "NOT_ELIGIBLE": {"ELIGIBILITY_REVIEW"},
    "ELIGIBILITY_REVIEW": {"NOT_ELIGIBLE", "ELIGIBLE_PENDING_OWNER"},
    "ELIGIBLE_PENDING_OWNER": {"NOT_ELIGIBLE"},  # owner approval happens outside
}

TRACKS: Dict[str, Dict[str, Set[str]]] = {
    "research": RESEARCH_TRANSITIONS,
    "backtest": BACKTEST_TRANSITIONS,
    "oos": OOS_TRANSITIONS,
    "robustness": ROBUSTNESS_TRANSITIONS,
    "governance": GOVERNANCE_TRANSITIONS,
    "promotion": PROMOTION_TRANSITIONS,
}


class StatusManager:
    """Enforces allowed lifecycle transitions per track. Never promotes to live."""

    def __init__(self) -> None:
        self.tracks = TRACKS
        self.forbidden = FORBIDDEN_STATUSES

    def can_transition(self, track: str, from_status: str, to_status: str) -> bool:
        if to_status in self.forbidden:
            return False
        table = self.tracks.get(track)
        if table is None:
            return False
        return to_status in table.get(from_status, set())

    def validate_transition(self, track: str, from_status: str, to_status: str) -> None:
        """Raise ValueError for forbidden or illegal transitions.

        This is the single choke point the registry calls before any status
        write (D1); callers must not write status columns without it.
        """
        if to_status in self.forbidden:
            raise ValueError(
                f"Forbidden status '{to_status}'. "
                "This system never promotes strategies to live execution."
            )
        table = self.tracks.get(track)
        if table is None:
            raise ValueError(f"Unknown status track '{track}'")
        if from_status not in table:
            raise ValueError(f"Unknown status '{from_status}' on track '{track}'")
        if to_status not in table[from_status]:
            raise ValueError(
                f"Illegal transition on '{track}': {from_status} -> {to_status}. "
                f"Allowed: {sorted(table[from_status])}"
            )

    def next_statuses(self, track: str, current: str) -> List[str]:
        table = self.tracks.get(track, {})
        return sorted(table.get(current, set()))
