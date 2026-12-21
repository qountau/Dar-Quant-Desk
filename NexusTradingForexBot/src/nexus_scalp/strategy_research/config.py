"""Validated runtime configuration for the strategy-research pipeline.

Fixes D7 (example config never loaded) and D8 (hardcoded universe missing
NZDUSD): configuration is loaded from a strict JSON file, validated field by
field, and FAILS CLOSED on unknown/missing values. The instrument universe is
declared here (research universe; the live universe is owner-governed and is
never expanded automatically). XAUUSD stays execution-disabled (mandate).

Guard limits use the STRICTER of conflicting values per the Mission-4 mandate
("keep stricter until owner resolves"): see each field's source note.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


class ConfigError(Exception):
    pass


# Research universe: broker-discovered symbols eligible for RESEARCH/BACKTEST
# candidacy. Adding a symbol here never adds it to the LIVE universe.
DEFAULT_RESEARCH_UNIVERSE = [
    "EURUSD",
    "GBPUSD",
    "USDJPY",
    "AUDUSD",
    "USDCAD",
    "USDCHF",
    "NZDUSD",  # D8: was missing from the v1.0.0 hardcoded list
    "EURGBP",
    "EURJPY",
    "GBPJPY",
    "XAUUSD",
    "XAGUSD",
]

_XAUUSD_EXECUTION_DISABLED = True  # mandate: preserved


@dataclass
class RiskGuard:
    """Stricter-of-conflicts guard values (feature-side enforcement)."""

    risk_per_trade_pct: float = 0.25
    daily_loss_limit_pct: float = 1.0
    max_drawdown_pct: float = 5.0
    aggregate_open_risk_pct: float = 0.75
    max_effective_leverage: float = 2.0
    max_simultaneous_positions: int = 3  # Part-12 invariant "3 pos" (unchanged)
    max_total_exposure: int = 1  # stricter of {1 brief, 3 RGC-001} — owner pending
    max_new_entries_per_eat_day: int = 6  # stricter of {10000 brief, 6 mandate}
    max_entries_per_instrument_per_eat_day: int = 2  # stricter of {30 brief, 2 mandate}
    timezone: str = "Africa/Dar_es_Salaam"


@dataclass
class ResearchConfig:
    base_dir: Path
    data_dir: Path
    schema_mode: str = "v2_migrate_v1"
    near_duplicate_threshold: float = 0.85
    research_universe: List[str] = field(default_factory=lambda: list(DEFAULT_RESEARCH_UNIVERSE))
    entry_timeframes: List[str] = field(default_factory=lambda: ["M1", "M5"])
    context_timeframes: List[str] = field(default_factory=lambda: ["M5", "M15"])
    lease_seconds: int = 300
    max_attempts: int = 3
    risk_guard: RiskGuard = field(default_factory=RiskGuard)
    xauusd_execution_disabled: bool = _XAUUSD_EXECUTION_DISABLED

    @property
    def incoming_dir(self) -> Path:
        return self.data_dir / "incoming"

    @property
    def processed_dir(self) -> Path:
        return self.data_dir / "processed"

    @property
    def rejected_dir(self) -> Path:
        return self.data_dir / "rejected"

    @property
    def claims_dir(self) -> Path:
        return self.data_dir / "claims"

    @property
    def dead_letter_dir(self) -> Path:
        return self.data_dir / "dead_letter"

    @property
    def archive_dir(self) -> Path:
        return self.data_dir / "archive"

    @property
    def registry_db(self) -> Path:
        return self.data_dir / "registry" / "strategies.db"

    @property
    def report_dir(self) -> Path:
        return self.base_dir / "output" / "daily_reports"


_ALLOWED_KEYS = {
    "schema_mode",
    "near_duplicate_threshold",
    "research_universe",
    "entry_timeframes",
    "context_timeframes",
    "lease_seconds",
    "max_attempts",
    "risk_guard",
}

_ALLOWED_GUARD_KEYS = {f for f in RiskGuard.__dataclass_fields__}


def load_config(path: Path | str) -> ResearchConfig:
    """Load and strictly validate runtime config. Fails closed."""
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"strategy research config not found: {p}")
    try:
        raw: Dict[str, Any] = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ConfigError(f"config is not valid JSON: {e}") from e

    unknown = set(raw) - _ALLOWED_KEYS
    if unknown:
        raise ConfigError(f"unknown config keys: {sorted(unknown)}")

    base_dir = p.resolve().parent.parent  # configs/ -> repo root
    data_dir = base_dir / "data" / "strategy_research"

    cfg = ResearchConfig(base_dir=base_dir, data_dir=data_dir)

    if "research_universe" in raw:
        uni = raw["research_universe"]
        if not isinstance(uni, list) or not all(isinstance(s, str) and s.isupper() for s in uni):
            raise ConfigError("research_universe must be a list of uppercase symbol strings")
        cfg.research_universe = uni
    for tf_key, attr in (
        ("entry_timeframes", "entry_timeframes"),
        ("context_timeframes", "context_timeframes"),
    ):
        if tf_key in raw:
            vals = raw[tf_key]
            if not isinstance(vals, list) or not all(isinstance(v, str) for v in vals):
                raise ConfigError(f"{tf_key} must be a list of timeframe strings")
            setattr(cfg, attr, vals)
    if "near_duplicate_threshold" in raw:
        t = raw["near_duplicate_threshold"]
        if not isinstance(t, (int, float)) or not (0.0 < t <= 1.0):
            raise ConfigError("near_duplicate_threshold must be in (0, 1]")
        cfg.near_duplicate_threshold = float(t)
    for int_key in ("lease_seconds", "max_attempts"):
        if int_key in raw:
            v = raw[int_key]
            if not isinstance(v, int) or v < 1:
                raise ConfigError(f"{int_key} must be a positive integer")
            setattr(cfg, int_key, v)
    if "schema_mode" in raw:
        if raw["schema_mode"] not in ("v2_migrate_v1", "v2_strict"):
            raise ConfigError("schema_mode must be v2_migrate_v1 or v2_strict")
        cfg.schema_mode = raw["schema_mode"]

    if "risk_guard" in raw:
        rg = raw["risk_guard"]
        if not isinstance(rg, dict):
            raise ConfigError("risk_guard must be an object")
        unknown_rg = set(rg) - _ALLOWED_GUARD_KEYS
        if unknown_rg:
            raise ConfigError(f"unknown risk_guard keys: {sorted(unknown_rg)}")
        for k, v in rg.items():
            current = getattr(cfg.risk_guard, k)
            # Fail closed on any attempt to LOOSEN a guard limit.
            if isinstance(current, (int, float)) and not isinstance(current, bool):
                if isinstance(v, bool) or not isinstance(v, (int, float)):
                    raise ConfigError(f"risk_guard.{k} must be numeric")
                if v > current:
                    raise ConfigError(
                        f"risk_guard.{k}={v} would loosen the guard (current {current}) — "
                        "stricter-of-conflicts rule; owner resolution required"
                    )
            if k == "timezone" and v != "Africa/Dar_es_Salaam":
                raise ConfigError("risk_guard.timezone is fixed to Africa/Dar_es_Salaam")
            setattr(cfg.risk_guard, k, v)

    return cfg
