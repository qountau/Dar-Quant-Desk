"""Owner risk-mandate enforcement for EVERY configuration ingestion path.

PROGRAM-WIDE AUDIT PHASE 2 (2026-12-24, owner order):

  * "The owner-approved risk mandate must be authoritative."
  * "Persisted settings must be validated before they become effective."
  * "Invalid, stale, or unsafe values must fail closed."
  * "The system must not silently weaken risk controls."
  * "Rejected values must be recorded with source, timestamp, reason, and actor."
  * "All configuration mutation paths must use the same validation mechanism."
  * "The web tuner and AI agents must not override owner risk limits."
  * "The mechanism must survive restart, database recovery, and
     configuration reload."
  * "Do not alter the approved risk mandate itself."

This module is that single mechanism. It NEVER changes the mandate
(``configuration/mandate.py::resolve_risk_mandate()`` remains the only
source of the approved values); it only REFUSES to let any ingestion path
install a value LOOSER than the resolved mandate (the owner's documented
stricter-wins doctrine: stricter values are accepted, looser values are
rejected and the mandate value stays/becomes effective).

Covered ingestion paths (all route through ``screen_risk_updates`` /
``enforce_risk_mapping`` / ``enforce_app_config_risk``):

1. YAML bootstrap + ``NSE_`` environment overrides
   (``AppConfig.load_from_yaml`` -> ``enforce_app_config_risk``).
2. Runtime snapshot builds — bootstrap application, UI save payloads,
   persisted-value rehydration (``runtime_config.build_runtime_configuration``).
3. Settings-database writes (``PersistentConfigStore.set_many`` and
   ``SettingsService.set`` for ``risk.*`` keys) — unsafe values are never
   persisted.
4. Web dashboard / algo-tuner API routes — they funnel through 2 and 3.

Every rejection is (a) logged LOUDLY, (b) appended to a durable JSONL
journal (``artifacts/mandate_rejections.jsonl``; env
``NEXUS_MANDATE_REJECTION_LOG`` overrides), and (c) kept in an in-memory
ring exposed through ``recent_rejections()`` for runtime diagnostics.
The journal survives restart and database recovery (append-only file,
failure-isolated: a journal failure never blocks enforcement).
"""

from __future__ import annotations

import json
import math
import os
import threading
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from nexus_scalp.configuration.mandate import resolve_risk_mandate

# mandate field -> flat runtime-config key
MANDATE_FIELD_TO_FLAT: dict[str, str] = {
    "risk_per_trade_pct": "risk.risk_per_trade_pct",
    "daily_loss_budget_pct": "risk.daily_loss_budget_pct",
    "max_account_drawdown_pct": "risk.max_account_drawdown_pct",
    "max_aggregate_open_risk_pct": "risk.max_aggregate_open_risk_pct",
    "max_effective_portfolio_leverage": "risk.max_effective_portfolio_leverage",
    "max_concurrent_positions": "risk.max_concurrent_positions",
    "max_entries_per_symbol_per_eat_day": "risk.max_entries_per_symbol_per_eat_day",
    "max_entries_per_eat_day": "risk.max_entries_per_eat_day",
    "risk_day_timezone": "risk.risk_day_timezone",
}
FLAT_TO_MANDATE_FIELD: dict[str, str] = {v: k for k, v in MANDATE_FIELD_TO_FLAT.items()}

#: Owner mandate YAML: minimum_lot_must_not_override_risk_limit: true
#: (configs/dar_quant_desk_mandate.yaml:90) -> the override flag must be False.
MIN_LOT_OVERRIDE_KEY = "risk.allow_min_lot_risk_override"
ENFORCE_STOP_LOSS_KEY = "risk.enforce_stop_loss"

#: Non-mandate risk fields: range validation only (no mandate ceiling).
_RANGE_ONLY_KEYS: dict[str, tuple[float, float]] = {
    "risk.max_spread_points": (0.0, 100000.0),
    "risk.max_margin_usage_pct": (0.0, 100.0),
    "risk.max_allowed_lots": (0.0, 100000.0),
}

_RING_MAX = 200
_lock = threading.Lock()
_recent: deque[dict[str, Any]] = deque(maxlen=_RING_MAX)


@dataclass(frozen=True)
class MandateVerdict:
    accepted: bool
    effective_value: Any
    reason: str = ""


@dataclass(frozen=True)
class MandateRejection:
    key: str
    attempted_value: Any
    effective_value: Any
    reason: str
    source: str
    actor: str
    timestamp_utc: str
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "attempted_value": _safe(self.attempted_value),
            "effective_value": _safe(self.effective_value),
            "reason": self.reason,
            "source": self.source,
            "actor": self.actor,
            "timestamp_utc": self.timestamp_utc,
            **({"extra": self.extra} if self.extra else {}),
        }


def _safe(value: Any) -> Any:
    if isinstance(value, (int, float, bool, str)) or value is None:
        return value
    return repr(value)[:200]


def _journal_path() -> Path:
    return Path(
        os.environ.get("NEXUS_MANDATE_REJECTION_LOG", "artifacts/mandate_rejections.jsonl")
    )


def mandate_ceilings() -> dict[str, Any]:
    """The owner-approved effective mandate values (read-only, resolved)."""
    effective, _provenance, _divergences = resolve_risk_mandate()
    return dict(effective)


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _record(rej: MandateRejection) -> None:
    entry = rej.to_dict()
    with _lock:
        _recent.append(entry)
    import logging

    logging.getLogger(__name__).warning(
        "[MANDATE_GUARD] REJECTED key=%s attempted=%r effective=%r reason=%s "
        "source=%s actor=%s",
        rej.key,
        _safe(rej.attempted_value),
        _safe(rej.effective_value),
        rej.reason,
        rej.source,
        rej.actor,
    )
    try:
        path = _journal_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass  # enforcement never depends on journal I/O


def recent_rejections() -> list[dict[str, Any]]:
    with _lock:
        return list(_recent)


def _is_number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(float(value))


def validate_risk_value(key: str, value: Any) -> MandateVerdict:
    """Validate ONE ``risk.*`` value against the owner mandate. Fail closed."""
    ceilings = mandate_ceilings()

    if key in FLAT_TO_MANDATE_FIELD:
        mfield = FLAT_TO_MANDATE_FIELD[key]
        ceiling = ceilings[mfield]
        if mfield == "risk_day_timezone":
            if str(value).strip().casefold() != str(ceiling).strip().casefold():
                return MandateVerdict(False, ceiling, "TIMEZONE_NOT_MANDATE")
            return MandateVerdict(True, str(ceiling))
        if not _is_number(value):
            return MandateVerdict(False, ceiling, "INVALID_TYPE")
        numeric = float(value)
        if numeric <= 0.0:
            return MandateVerdict(False, ceiling, "NON_POSITIVE")
        is_int_field = mfield in (
            "max_concurrent_positions",
            "max_entries_per_eat_day",
            "max_entries_per_symbol_per_eat_day",
        )
        ceiling_num = float(ceiling)
        # lower is stricter for every numeric mandate field: a value LOOSER
        # than the mandate ceiling is refused (fail closed to the mandate).
        if numeric > ceiling_num + 1e-12:
            return MandateVerdict(False, ceiling, "LOOSER_THAN_OWNER_MANDATE")
        if is_int_field:
            return MandateVerdict(True, int(numeric))
        return MandateVerdict(True, numeric)

    if key == ENFORCE_STOP_LOSS_KEY:
        if value in (True, 1, "1", "true", "True"):
            return MandateVerdict(True, True)
        # disabling the protective stop weakens risk control -> fail closed
        return MandateVerdict(False, True, "STOP_LOSS_DISABLE_REFUSED")

    if key == MIN_LOT_OVERRIDE_KEY:
        if value in (False, 0, "0", "false", "False"):
            return MandateVerdict(True, False)
        # owner mandate YAML: minimum_lot_must_not_override_risk_limit: true
        return MandateVerdict(False, False, "MIN_LOT_OVERRIDE_REFUSED_BY_MANDATE")

    if key == "risk.strict_daily_baseline":
        if value in (True, False, 0, 1, "0", "1", "true", "false", "True", "False"):
            return MandateVerdict(True, bool(value) if not isinstance(value, str) else value.lower() == "true" or value == "1")
        return MandateVerdict(False, False, "INVALID_TYPE")

    if key in _RANGE_ONLY_KEYS:
        lo, hi = _RANGE_ONLY_KEYS[key]
        if not _is_number(value):
            return MandateVerdict(False, None, "INVALID_TYPE")
        numeric = float(value)
        if numeric < lo or numeric > hi:
            return MandateVerdict(False, None, "OUT_OF_RANGE")
        if key == "risk.max_spread_points":
            return MandateVerdict(True, int(numeric))
        return MandateVerdict(True, numeric)

    if key.startswith("risk."):
        # unknown risk field -> fail closed (unknown keys must never enter)
        return MandateVerdict(False, None, "UNKNOWN_RISK_FIELD")

    # non-risk keys are not this guard's concern
    return MandateVerdict(True, value)


def screen_risk_updates(
    updates: dict[str, Any], *, source: str, actor: str
) -> tuple[dict[str, Any], list[MandateRejection]]:
    """Screen a ``section.field`` update mapping (the single mechanism every
    mutation path calls). Returns ``(clean_updates, rejections)``:

    * safe values are kept (coerced to their validated form);
    * unsafe/invalid/stale values are DROPPED from ``clean_updates`` and
      replaced by the mandate-safe effective value so the resulting
      configuration can never be looser than the mandate;
    * every rejection is journaled + logged with source/timestamp/reason/actor.
    """
    clean: dict[str, Any] = {}
    rejections: list[MandateRejection] = []
    now = _utcnow()
    for key, value in updates.items():
        if not str(key).startswith("risk."):
            clean[key] = value
            continue
        verdict = validate_risk_value(str(key), value)
        if verdict.accepted:
            clean[key] = verdict.effective_value
        else:
            rej = MandateRejection(
                key=str(key),
                attempted_value=value,
                effective_value=verdict.effective_value,
                reason=verdict.reason,
                source=source,
                actor=actor,
                timestamp_utc=now,
            )
            _record(rej)
            rejections.append(rej)
            if verdict.effective_value is not None:
                # fail closed TO the mandate-safe value (never absent, never looser)
                clean[key] = verdict.effective_value
    return clean, rejections


def enforce_risk_mapping(
    mapping: dict[str, Any], *, source: str, actor: str, prefix: str = "risk."
) -> tuple[dict[str, Any], list[MandateRejection]]:
    """Validate a flat risk mapping whose keys may be bare field names
    (``risk_per_trade_pct``) or prefixed (``risk.risk_per_trade_pct``).
    Returns ``(enforced_mapping, rejections)`` where every rejected field is
    set to the mandate-safe value (fail closed)."""
    out = dict(mapping)
    prefixed: dict[str, Any] = {}
    bare_lookup: dict[str, str] = {}
    for k, v in mapping.items():
        pk = k if str(k).startswith(prefix) else f"{prefix}{k}"
        prefixed[pk] = v
        bare_lookup[pk] = k
    clean, rejections = screen_risk_updates(prefixed, source=source, actor=actor)
    for pk, cv in clean.items():
        out[bare_lookup.get(pk, pk)] = cv
    return out, rejections


def enforce_app_config_risk(cfg: Any, *, source: str, actor: str) -> list[MandateRejection]:
    """Enforce the mandate on a constructed ``AppConfig``'s risk section
    (the live boot path: YAML values AND ``NSE_`` env overrides flow through
    ``AppConfig.load_from_yaml`` into ``config.risk``, which feeds the real
    ``RiskEngine``). Mutates ``cfg.risk`` in place to mandate-safe values.
    Returns the rejections (also journaled + logged)."""
    rk = getattr(cfg, "risk", None)
    if rk is None:
        return []
    rejections: list[MandateRejection] = []
    now = _utcnow()
    for mfield, flat_key in MANDATE_FIELD_TO_FLAT.items():
        if not hasattr(rk, mfield):
            continue
        value = getattr(rk, mfield)
        verdict = validate_risk_value(flat_key, value)
        if not verdict.accepted:
            rej = MandateRejection(
                key=flat_key,
                attempted_value=value,
                effective_value=verdict.effective_value,
                reason=verdict.reason,
                source=source,
                actor=actor,
                timestamp_utc=now,
            )
            _record(rej)
            rejections.append(rej)
            setattr(rk, mfield, verdict.effective_value)
    for flat_key, attr in (
        (ENFORCE_STOP_LOSS_KEY, "enforce_stop_loss"),
        (MIN_LOT_OVERRIDE_KEY, "allow_min_lot_risk_override"),
    ):
        if hasattr(rk, attr):
            value = getattr(rk, attr)
            verdict = validate_risk_value(flat_key, value)
            if not verdict.accepted:
                rej = MandateRejection(
                    key=flat_key,
                    attempted_value=value,
                    effective_value=verdict.effective_value,
                    reason=verdict.reason,
                    source=source,
                    actor=actor,
                    timestamp_utc=now,
                )
                _record(rej)
                rejections.append(rej)
                setattr(rk, attr, verdict.effective_value)
    return rejections


def effective_mandate_report() -> dict[str, Any]:
    """Runtime exposure of the ACTUAL effective mandate state (Phase-2
    requirement: runtime configuration must expose the actual effective
    values). Includes resolved values, provenance, divergences and the most
    recent rejections from this process."""
    effective, provenance, divergences = resolve_risk_mandate()
    return {
        "mandate_effective": dict(effective),
        "mandate_provenance": dict(provenance),
        "mandate_divergences": list(divergences),
        "recent_rejections": recent_rejections(),
        "journal_path": str(_journal_path()),
    }
