"""Risk-mandate time boundaries shared by risk and persistence layers."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

#: SECTION 15 (S15-1): the mandate timezone and the 07:00 EAT daily report.
EAT_TZ = ZoneInfo("Africa/Dar_es_Salaam")
EAT_DAILY_REPORT_HOUR = 7


def eat_day(now: datetime) -> date:
    """Convert an aware instant to the mandate's EAT calendar date."""
    if now.tzinfo is None:
        raise ValueError("timezone-aware timestamp required")
    return now.astimezone(EAT_TZ).date()


def eat_day_key(now: datetime) -> str:
    """Stable ISO key (YYYY-MM-DD) of the mandate's EAT calendar day."""
    return eat_day(now).isoformat()


def daily_report_due(now: datetime, last_sent_eat_day: str | None) -> str | None:
    """S15-1: wall-clock 07:00 Africa/Dar_es_Salaam daily-report schedule.

    Returns the EAT day key when the 07:00 report is DUE for this instant and
    not yet sent for that EAT day; None otherwise. Aware timestamps only.
    Replaces the free-running 24h interval that drifted with process start
    and reset phase on every restart (S15-1).
    """
    if now.tzinfo is None:
        raise ValueError("timezone-aware timestamp required")
    local = now.astimezone(EAT_TZ)
    key = local.date().isoformat()
    if last_sent_eat_day == key:
        return None
    if local.hour >= EAT_DAILY_REPORT_HOUR:
        return key
    return None
