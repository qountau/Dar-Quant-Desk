"""Approved risk-mandate resolution — ONE source of truth for risk limits.

SECTION 1 (2026-12-22): "record the source of effective values" and
"propagate consistent settings across runtime components".

Sources, per field, resolved with the OWNER'S stricter-wins rule (risk §8):

1. ``APPROVED_TABLE``      — the owner's 2026-12-22 approved mandate table
                             (master prompt §E). These are CEILINGS
                             ("The 10,000-entry figure is a maximum ceiling,
                             not a trading target").
2. ``configs/dar_quant_desk_mandate.yaml`` — the owner's recorded mandate
                             file (``risk:`` block). ``require_user_approval_
                             before_change: true`` — we NEVER write it.
3. installation settings (app_settings.db risk rows) — owner installation.

Effective value = STRICTEST of the available sources (stricter-wins, the
owner's documented conflict rule), with the source of every value recorded.
Where sources agree the provenance says so; where they diverge the divergence
is recorded and logged — never silent.

The two known divergences (2026-12-22):
* entries/EAT day:            table 10,000 vs YAML 6   -> effective 6
* entries/instrument/EAT day: table 30     vs YAML 2   -> effective 2
Everything else matches exactly.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# 1. The owner's approved mandate table (master prompt §E, 2026-12-22)
# ---------------------------------------------------------------------------
APPROVED_TABLE: dict[str, Any] = {
    "risk_per_trade_pct": 0.25,
    "daily_loss_budget_pct": 1.0,
    "max_account_drawdown_pct": 5.0,
    "max_aggregate_open_risk_pct": 0.75,
    "max_effective_portfolio_leverage": 2.0,
    "max_concurrent_positions": 3,
    "max_entries_per_symbol_per_eat_day": 30,
    "max_entries_per_eat_day": 10_000,
    "risk_day_timezone": "Africa/Dar_es_Salaam",
}
TABLE_LABEL = "approved_mandate_table_2026-12-22"

#: Mandate-YAML keys -> canonical field names (configs/dar_quant_desk_mandate.yaml)
YAML_KEY_MAP: dict[str, str] = {
    "risk_per_trade_equity_pct": "risk_per_trade_pct",
    "maximum_daily_loss_equity_pct": "daily_loss_budget_pct",
    "maximum_overall_drawdown_equity_pct": "max_account_drawdown_pct",
    "maximum_aggregate_open_risk_equity_pct": "max_aggregate_open_risk_pct",
    "maximum_effective_portfolio_leverage": "max_effective_portfolio_leverage",
    "maximum_simultaneous_positions": "max_concurrent_positions",
    "maximum_new_trades_per_eat_day": "max_entries_per_eat_day",
    "maximum_entries_per_instrument_per_eat_day": "max_entries_per_symbol_per_eat_day",
    "daily_reset_timezone": "risk_day_timezone",
}

#: For these fields a SMALLER number is stricter.
_LOWER_IS_STRICTER = {
    "risk_per_trade_pct",
    "daily_loss_budget_pct",
    "max_account_drawdown_pct",
    "max_aggregate_open_risk_pct",
    "max_effective_portfolio_leverage",
    "max_concurrent_positions",
    "max_entries_per_symbol_per_eat_day",
    "max_entries_per_eat_day",
}


def _stricter(field: str, a: float, b: float) -> float:
    if field in _LOWER_IS_STRICTER:
        return min(a, b)
    return max(a, b)


def load_mandate_yaml_risk(path: Path | str | None = None) -> dict[str, Any]:
    """Read the owner's mandate YAML ``risk:`` block (read-only; never written)."""
    p = Path(
        path
        or os.environ.get("NEXUS_MANDATE_YAML", "configs/dar_quant_desk_mandate.yaml")
    )
    if not p.exists():
        return {}
    try:
        import yaml

        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        block = raw.get("risk") or {}
        out: dict[str, Any] = {}
        for ykey, ckey in YAML_KEY_MAP.items():
            if ykey in block and block[ykey] is not None:
                out[ckey] = block[ykey]
        return out
    except Exception:
        return {}


def resolve_risk_mandate(
    *,
    yaml_values: dict[str, Any] | None = None,
    settings_values: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, str], list[str]]:
    """Resolve effective risk values.

    Returns ``(effective, provenance, divergences)``:
    * ``effective``    — field -> value (strictest of available sources)
    * ``provenance``   — field -> source label (or ``"stricter_wins(<a>,<b>)"``)
    * ``divergences``  — human-readable lines for every conflicting field
    """
    if yaml_values is None:
        yaml_values = load_mandate_yaml_risk()
    settings_values = settings_values or {}

    effective: dict[str, Any] = {}
    provenance: dict[str, str] = {}
    divergences: list[str] = []

    for field, table_val in APPROVED_TABLE.items():
        candidates: list[tuple[str, Any]] = [(TABLE_LABEL, table_val)]
        if field in yaml_values:
            candidates.append(("mandate_yaml", yaml_values[field]))
        if field in settings_values:
            candidates.append(("app_settings.db", settings_values[field]))

        if field == "risk_day_timezone":
            # Non-numeric: precedence settings > YAML > table (no
            # strictness ordering for a timezone name).
            for label in ("app_settings.db", "mandate_yaml", TABLE_LABEL):
                hit = [v for lb, v in candidates if lb == label]
                if hit:
                    effective[field] = str(hit[0])
                    provenance[field] = label if len(candidates) == 1 else f"{label}(precedence)"
                    break
        else:
            best = float(table_val)
            best_label = TABLE_LABEL
            conflicting = False
            for label, val in candidates[1:]:
                v = float(val)
                if abs(v - best) > 1e-12:
                    conflicting = True
                    s = _stricter(field, best, v)
                    if s != best:
                        best, best_label = s, f"stricter_wins({best_label},{label})"
                    else:
                        best_label = f"stricter_wins({best_label},{label})"
                else:
                    best_label = f"{best_label}+{label}(agree)"
            effective[field] = int(best) if field in {
                "max_concurrent_positions",
                "max_entries_per_eat_day",
                "max_entries_per_symbol_per_eat_day",
            } else best
            provenance[field] = best_label
            if conflicting:
                vals = ", ".join(f"{lb}={v}" for lb, v in candidates)
                divergences.append(f"{field}: {vals} -> effective={effective[field]}")

    return effective, provenance, divergences
