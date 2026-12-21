"""Risk-mandate time boundaries shared by risk and persistence layers."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo


def eat_day(now: datetime) -> date:
    """Convert an aware instant to the mandate's EAT calendar date."""
    if now.tzinfo is None:
        raise ValueError("timezone-aware timestamp required")
    return now.astimezone(ZoneInfo("Africa/Dar_es_Salaam")).date()
