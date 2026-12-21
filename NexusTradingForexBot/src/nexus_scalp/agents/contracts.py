"""Trading-floor contracts: provenance envelope + structured errors.

Every API response produced by the agent layer carries:

    ok               bool
    source           MT5_LIVE | MT5_DEMO | PAPER_SIM | DB_RECORDED | COMPUTED_FROM_BARS
    generated_at     ISO8601 UTC
    freshness_seconds age of the underlying data when known, else null
    data | error     payload or structured error

Error shape (rule 0.3 of the mission):

    {"ok": false, "error": "MT5_NOT_CONNECTED", "detail": "...", ...}
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

# ---- provenance sources (closed vocabulary) -------------------------------
SOURCE_MT5_LIVE = "MT5_LIVE"
SOURCE_MT5_DEMO = "MT5_DEMO"
SOURCE_PAPER_SIM = "PAPER_SIM"
SOURCE_DB_RECORDED = "DB_RECORDED"
SOURCE_COMPUTED_FROM_BARS = "COMPUTED_FROM_BARS"


class ErrorCodes:
    MT5_NOT_CONNECTED = "MT5_NOT_CONNECTED"
    NO_DATA = "NO_DATA"
    AI_PROVIDER_NOT_CONFIGURED = "AI_PROVIDER_NOT_CONFIGURED"
    NEWS_NOT_INGESTED = "NEWS_NOT_INGESTED"
    NOT_APPROVED = "NOT_APPROVED"
    BLOCKED_BY_RISK = "BLOCKED_BY_RISK"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def envelope(
    data: Any,
    *,
    source: str,
    freshness_seconds: float | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "ok": True,
        "source": source,
        "generated_at": now_iso(),
        "freshness_seconds": freshness_seconds,
        "data": data,
    }
    if extra:
        out.update(extra)
    return out


def error_envelope(
    error: str,
    detail: str,
    *,
    source: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "ok": False,
        "error": error,
        "detail": detail,
        "source": source,
        "generated_at": now_iso(),
    }
    if extra:
        out.update(extra)
    return out


def age_seconds(iso_ts: str | None) -> float | None:
    """Age of an ISO8601 timestamp in seconds (None when unknown)."""
    if not iso_ts:
        return None
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        return max(0.0, time.time() - dt.timestamp())
    except ValueError:
        return None
