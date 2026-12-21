"""Strategy package schema v2.0.0 — strict, versioned, deterministic semantics.

Fixes D11. v1.0.0 left entry/exit rule items completely untyped (undefined
semantics). v2 defines every rule field, whitelists operators and indicators
(unknown values are rejected), pins evaluation semantics (candle_close vs tick),
costs in explicit instrument units, tick/real-volume requirements, contract
specs, data provenance, and separates research vs governance status enums to
match the StatusManager tracks.

`migrate_v1_to_v2` converts v1 packages EXPLICITLY: every mapped field and
default is recorded in the returned migration record (never silent
reinterpretation).

The schema is built as a Python dict (single source of truth); tests validate
against build_schema().
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

from .rule_semantics import RULE_SEMANTICS, V1_OPERATOR_SYNONYMS

SCHEMA_VERSION_V1 = "1.0.0"
SCHEMA_VERSION_V2 = "2.0.0"

# ---- Whitelists (mandate: reject unknown operators/indicators) ----
OPERATOR_WHITELIST: Tuple[str, ...] = tuple(RULE_SEMANTICS.keys())

INDICATOR_WHITELIST: Tuple[str, ...] = (
    "EMA",
    "SMA",
    "WMA",
    "RSI",
    "ATR",
    "ADX",
    "MACD",
    "BBANDS",
    "VOLUME",  # defined market series: the timeframe's tick/real volume stream
)

EVALUATION_MODES: Tuple[str, ...] = ("candle_close", "tick")

_TIMEFRAMES = ["M1", "M5", "M15", "M30", "H1"]

# Semantic price/state references allowed on rule left/right sides.
_REF_PATTERN = r"^[A-Za-z_][A-Za-z0-9_.]*$"

_RULE = {
    "type": "object",
    "additionalProperties": False,
    "required": ["id", "operator", "left", "right", "evaluation"],
    "properties": {
        "id": {"type": "string", "pattern": r"^[a-z0-9_]{1,64}$"},
        "operator": {"type": "string", "enum": list(OPERATOR_WHITELIST)},
        "left": {
            "oneOf": [
                {"type": "string", "pattern": _REF_PATTERN},
                {"type": "number"},
            ]
        },
        "right": {
            "oneOf": [
                {"type": "string", "pattern": _REF_PATTERN},
                {"type": "number"},
                {"type": "null"},
            ]
        },
        "evaluation": {"type": "string", "enum": list(EVALUATION_MODES)},
        "timeframe": {"type": "string", "enum": _TIMEFRAMES},
        "params": {
            "type": "object",
            "additionalProperties": {"type": ["number", "string", "boolean"]},
        },
        "description": {"type": "string"},
    },
}

_INDICATOR_PARAMS_BY_NAME = {
    "EMA": {"period": "integer"},
    "SMA": {"period": "integer"},
    "WMA": {"period": "integer"},
    "RSI": {"period": "integer"},
    "ATR": {"period": "integer"},
    "ADX": {"period": "integer"},
    "MACD": {"fast_period": "integer", "slow_period": "integer", "signal_period": "integer"},
    "BBANDS": {"period": "integer", "stddev": "number"},
}


def _indicator_schema() -> Dict[str, Any]:
    base = {
        "type": "object",
        "additionalProperties": False,
        "required": ["name", "params", "timeframe"],
        "properties": {
            "name": {"type": "string", "enum": list(INDICATOR_WHITELIST)},
            "params": {"type": "object"},
            "timeframe": {"type": "string", "enum": _TIMEFRAMES},
            "source": {
                "type": "string",
                "enum": ["close", "open", "high", "low", "hlc3", "ohlc4", "volume"],
            },
        },
        "allOf": [],
    }
    for name, params in _INDICATOR_PARAMS_BY_NAME.items():
        base["allOf"].append(
            {
                "if": {"properties": {"name": {"const": name}}},
                "then": {
                    "properties": {
                        "params": {
                            "type": "object",
                            "required": list(params.keys()),
                            "additionalProperties": {"type": ["number", "integer"]},
                            "properties": {k: {"type": t} for k, t in params.items()},
                        }
                    }
                },
            }
        )
    return base


def build_schema() -> Dict[str, Any]:
    """Return the strict v2.0.0 JSON Schema (Draft 2020-12)."""
    sri_consts = {
        "risk_per_trade_pct": 0.25,
        "daily_loss_limit_pct": 1.0,
        "max_drawdown_pct": 5.0,
        "aggregate_open_risk_pct": 0.75,
        "max_effective_leverage": 2.0,
        "max_simultaneous_positions": 3,
        "max_new_entries_per_eat_day": 10000,
        "max_entries_per_instrument_per_eat_day": 30,
        "timezone": "Africa/Dar_es_Salaam",
    }
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://dar-quant-desk.local/schemas/strategy_package/v2.0.0",
        "title": "Dar Quant Desk Strategy Package v2.0.0",
        "type": "object",
        "additionalProperties": False,
        "required": [
            "schema_version",
            "strategy_id",
            "strategy_name",
            "strategy_version",
            "research_run_id",
            "created_at",
            "strategy_family",
            "strategy_type",
            "scalping_classification",
            "research_hypothesis",
            "novelty_assessment",
            "market_universe",
            "timeframes",
            "session_conditions",
            "regime_requirements",
            "indicators",
            "entry_rules",
            "exit_rules",
            "stop_loss",
            "take_profit",
            "max_holding_duration",
            "max_bars_held",
            "spread_requirements",
            "slippage_assumptions",
            "commission_requirements",
            "tick_data_requirements",
            "volume_data_requirements",
            "news_filter",
            "instrument_specification_requirements",
            "execution_constraints",
            "strategy_risk_interface",
            "implementation_readiness",
            "backtest_requirements",
            "authentic_data_requirements",
            "data_provenance",
            "research_sources",
            "known_limitations",
            "failure_conditions",
            "duplicate_detection_metadata",
            "parameter_ranges",
            "optimization_constraints",
            "version_history",
            "validation_status",
            "backtest_status",
            "out_of_sample_status",
            "robustness_status",
            "governance_status",
            "promotion_status",
            "labels",
        ],
        "properties": {
            "schema_version": {"const": SCHEMA_VERSION_V2},
            "strategy_id": {"type": "string", "pattern": r"^[A-Za-z0-9][A-Za-z0-9._\-]{2,63}$"},
            "strategy_name": {"type": "string", "minLength": 1, "maxLength": 120},
            "strategy_version": {
                "type": "string",
                "pattern": r"^[A-Za-z0-9][A-Za-z0-9._\-]{0,31}$",
            },
            "research_run_id": {"type": "string", "minLength": 1, "maxLength": 120},
            "created_at": {"type": "string", "format": "date-time"},
            "strategy_family": {
                "type": "string",
                "enum": [
                    "momentum_continuation",
                    "liquidity_sweep_reclaim",
                    "mean_reversion",
                    "volatility_adaptive",
                    "breakout_scalp",
                    "order_flow_imbalance",
                    "session_open_range",
                    "news_reaction",
                    "hybrid_ml_assisted",
                    "other",
                ],
            },
            "strategy_type": {
                "type": "string",
                "enum": ["rule_based", "indicator_based", "price_action", "hybrid", "statistical"],
            },
            "scalping_classification": {
                "type": "string",
                "enum": ["ultra_short", "short", "medium_scalp"],
            },
            "research_hypothesis": {"type": "string", "minLength": 1},
            "novelty_assessment": {
                "type": "object",
                "additionalProperties": False,
                "required": ["is_novel", "similarity_notes", "prior_related_strategies"],
                "properties": {
                    "is_novel": {"type": "boolean"},
                    "similarity_notes": {"type": "string"},
                    "prior_related_strategies": {"type": "array", "items": {"type": "string"}},
                },
            },
            "market_universe": {
                "type": "array",
                "minItems": 1,
                "uniqueItems": True,
                "items": {"type": "string", "pattern": r"^[A-Z]{3,10}$"},
            },
            "timeframes": {
                "type": "object",
                "additionalProperties": False,
                "required": ["entry", "context"],
                "properties": {
                    "entry": {
                        "type": "array",
                        "minItems": 1,
                        "items": {"type": "string", "enum": ["M1", "M5"]},
                    },
                    "context": {
                        "type": "array",
                        "minItems": 1,
                        "items": {"type": "string", "enum": ["M5", "M15", "M30", "H1"]},
                    },
                },
            },
            "session_conditions": {
                "type": "object",
                "additionalProperties": False,
                "required": ["allowed_sessions", "timezone"],
                "properties": {
                    "allowed_sessions": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "string",
                            "enum": [
                                "asian",
                                "london",
                                "new_york",
                                "london_ny_overlap",
                                "sydney",
                                "all",
                            ],
                        },
                    },
                    "timezone": {"const": "Africa/Dar_es_Salaam"},
                    "session_start_end_eat": {
                        "type": "object",
                        "additionalProperties": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["start", "end"],
                            "properties": {
                                "start": {
                                    "type": "string",
                                    "pattern": r"^([01]\d|2[0-3]):[0-5]\d$",
                                },
                                "end": {"type": "string", "pattern": r"^([01]\d|2[0-3]):[0-5]\d$"},
                            },
                        },
                    },
                },
            },
            "regime_requirements": {
                "type": "object",
                "additionalProperties": False,
                "required": ["required_regimes"],
                "properties": {
                    "required_regimes": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "string",
                            "enum": [
                                "trending",
                                "ranging",
                                "high_volatility",
                                "low_volatility",
                                "any",
                            ],
                        },
                    },
                    "adx_min": {"type": ["number", "null"], "minimum": 0, "maximum": 100},
                    "adx_max": {"type": ["number", "null"], "minimum": 0, "maximum": 100},
                    "atr_percentile_min": {
                        "type": ["number", "null"],
                        "minimum": 0,
                        "maximum": 100,
                    },
                    "atr_percentile_max": {
                        "type": ["number", "null"],
                        "minimum": 0,
                        "maximum": 100,
                    },
                },
            },
            "indicators": {"type": "array", "minItems": 1, "items": _indicator_schema()},
            "entry_rules": {"type": "array", "minItems": 1, "items": _RULE},
            "exit_rules": {"type": "array", "minItems": 1, "items": _RULE},
            "stop_loss": {
                "type": "object",
                "additionalProperties": False,
                "required": ["type", "value"],
                "properties": {
                    "type": {
                        "type": "string",
                        "enum": ["fixed_pips", "atr_multiple", "structure", "percentage", "none"],
                    },
                    "value": {"type": ["number", "null"]},
                    "atr_period": {"type": ["integer", "null"], "minimum": 1},
                    "structure_lookback": {"type": ["integer", "null"], "minimum": 1},
                    "notes": {"type": "string"},
                },
            },
            "take_profit": {
                "type": "object",
                "additionalProperties": False,
                "required": ["type", "value"],
                "properties": {
                    "type": {
                        "type": "string",
                        "enum": [
                            "fixed_pips",
                            "atr_multiple",
                            "risk_reward",
                            "structure",
                            "trailing",
                            "none",
                        ],
                    },
                    "value": {"type": ["number", "null"]},
                    "risk_reward_ratio": {"type": ["number", "null"], "minimum": 0.1},
                    "notes": {"type": "string"},
                },
            },
            "trailing_stop": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "enabled": {"type": "boolean"},
                    "activation_rr": {"type": ["number", "null"]},
                    "trail_type": {"type": "string", "enum": ["atr", "fixed_pips", "percentage"]},
                    "trail_value": {"type": ["number", "null"]},
                },
            },
            "breakeven_rules": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "enabled": {"type": "boolean"},
                    "activation_rr": {"type": ["number", "null"]},
                    "offset_pips": {"type": ["number", "null"]},
                },
            },
            "max_holding_duration": {
                "type": "object",
                "additionalProperties": False,
                "required": ["value", "unit"],
                "properties": {
                    "value": {"type": "integer", "minimum": 1},
                    "unit": {"type": "string", "enum": ["seconds", "minutes", "bars"]},
                },
            },
            "max_bars_held": {"type": "integer", "minimum": 1, "maximum": 500},
            "spread_requirements": {
                "type": "object",
                "additionalProperties": False,
                "required": ["max_spread_pips", "units"],
                "properties": {
                    "max_spread_pips": {"type": "number", "minimum": 0},
                    "units": {"type": "string", "enum": ["pips", "points", "absolute_price"]},
                    "notes": {"type": "string"},
                },
            },
            "slippage_assumptions": {
                "type": "object",
                "additionalProperties": False,
                "required": ["assumed_slippage_pips", "units"],
                "properties": {
                    "assumed_slippage_pips": {"type": "number", "minimum": 0},
                    "units": {"type": "string", "enum": ["pips", "points", "absolute_price"]},
                    "notes": {"type": "string"},
                },
            },
            "commission_requirements": {
                "type": "object",
                "additionalProperties": False,
                "required": ["basis", "currency"],
                "properties": {
                    "per_lot_round_turn": {"type": ["number", "null"], "minimum": 0},
                    "basis": {
                        "type": "string",
                        "enum": ["per_lot_round_turn", "per_unit", "percent_of_notional", "none"],
                    },
                    "currency": {"type": "string", "minLength": 1},
                    "notes": {"type": "string"},
                },
            },
            "tick_data_requirements": {
                "type": "object",
                "additionalProperties": False,
                "required": ["required"],
                "properties": {
                    "required": {"type": "boolean"},
                    "min_tick_quality": {"type": "string", "enum": ["any", "high", "broker_ticks"]},
                },
            },
            "volume_data_requirements": {
                "type": "object",
                "additionalProperties": False,
                "required": ["required", "type"],
                "properties": {
                    "required": {"type": "boolean"},
                    "type": {"type": "string", "enum": ["tick_volume", "real_volume", "any"]},
                },
            },
            "news_filter": {
                "type": "object",
                "additionalProperties": False,
                "required": ["enabled"],
                "properties": {
                    "enabled": {"type": "boolean"},
                    "blackout_minutes_before": {"type": "integer", "minimum": 0},
                    "blackout_minutes_after": {"type": "integer", "minimum": 0},
                    "impact_levels": {
                        "type": "array",
                        "items": {"type": "string", "enum": ["high", "medium", "low"]},
                    },
                },
            },
            "instrument_specification_requirements": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "min_lot_step": {"type": ["number", "null"]},
                    "contract_size_notes": {"type": "string"},
                    "contract_specs": {
                        "type": "object",
                        "additionalProperties": {
                            "type": "object",
                            "additionalProperties": False,
                            "properties": {
                                "contract_size": {"type": ["number", "null"]},
                                "tick_size": {"type": ["number", "null"]},
                                "tick_value": {"type": ["number", "null"]},
                                "pip_size": {"type": ["number", "null"]},
                                "profit_currency": {"type": ["string", "null"]},
                                "margin_currency": {"type": ["string", "null"]},
                            },
                        },
                    },
                },
            },
            "execution_constraints": {
                "type": "object",
                "additionalProperties": False,
                "required": ["max_positions_per_instrument", "allow_hedging"],
                "properties": {
                    "max_positions_per_instrument": {"type": "integer", "minimum": 1},
                    "allow_hedging": {"type": "boolean"},
                    "order_types": {
                        "type": "array",
                        "items": {
                            "type": "string",
                            "enum": ["market", "limit", "stop", "stop_limit"],
                        },
                    },
                },
            },
            "strategy_risk_interface": {
                "type": "object",
                "additionalProperties": False,
                "required": list(sri_consts.keys()) + ["max_total_exposure"],
                "properties": {
                    **{k: {"const": v} for k, v in sri_consts.items()},
                    # Mandate: keep stricter (1) until owner resolves the 1-vs-3
                    # MAX_TOTAL_EXPOSURE conflict (RGC-001 addendum).
                    "max_total_exposure": {"const": 1},
                    "exposure_conflict_note": {"type": "string"},
                },
            },
            "implementation_readiness": {
                "type": "object",
                "additionalProperties": False,
                "required": ["mql5_ready", "python_ready", "complexity"],
                "properties": {
                    "mql5_ready": {"type": "boolean"},
                    "python_ready": {"type": "boolean"},
                    "complexity": {"type": "string", "enum": ["low", "medium", "high"]},
                    "notes": {"type": "string"},
                },
            },
            "backtest_requirements": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "walk_forward",
                    "out_of_sample_locked",
                    "realistic_costs",
                    "min_trades",
                    "regime_analysis",
                    "monte_carlo",
                ],
                "properties": {
                    "walk_forward": {"const": True},
                    "out_of_sample_locked": {"const": True},
                    "realistic_costs": {"const": True},
                    "min_trades": {"type": "integer", "minimum": 30},
                    "regime_analysis": {"const": True},
                    "monte_carlo": {"const": True},
                    "parameter_sensitivity": {"type": "boolean"},
                    "notes": {"type": "string"},
                },
            },
            "authentic_data_requirements": {
                "type": "object",
                "additionalProperties": False,
                "required": ["require_authentic_mt5", "synthetic_forbidden_for_promotion"],
                "properties": {
                    "require_authentic_mt5": {"const": True},
                    "synthetic_forbidden_for_promotion": {"const": True},
                    "data_window_notes": {"type": "string"},
                },
            },
            "data_provenance": {
                "type": "object",
                "additionalProperties": False,
                "required": ["source", "collection_method", "authenticity"],
                "properties": {
                    "source": {"type": "string", "minLength": 1},
                    "collection_method": {"type": "string", "minLength": 1},
                    "broker": {"type": ["string", "null"]},
                    "collection_window": {"type": ["string", "null"]},
                    "authenticity": {
                        "type": "string",
                        "enum": ["authentic", "synthetic", "unknown"],
                    },
                    "notes": {"type": "string"},
                },
            },
            "research_sources": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["type", "citation"],
                    "properties": {
                        "type": {
                            "type": "string",
                            "enum": ["web", "paper", "internal", "observation", "other"],
                        },
                        "citation": {"type": "string"},
                        "url": {"type": ["string", "null"]},
                        "notes": {"type": "string"},
                    },
                },
            },
            "known_limitations": {"type": "array", "items": {"type": "string"}},
            "failure_conditions": {"type": "array", "items": {"type": "string"}},
            "duplicate_detection_metadata": {
                "type": "object",
                "additionalProperties": False,
                "required": ["logic_fingerprint_components"],
                "properties": {
                    "logic_fingerprint_components": {"type": "array", "items": {"type": "string"}},
                    "notes": {"type": "string"},
                },
            },
            "parameter_ranges": {
                "type": "object",
                "additionalProperties": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["min", "max"],
                    "properties": {
                        "min": {"type": "number"},
                        "max": {"type": "number"},
                        "step": {"type": ["number", "null"]},
                        "default": {"type": ["number", "string", "boolean", "null"]},
                        "optimize": {"type": "boolean"},
                    },
                },
            },
            "optimization_constraints": {
                "type": "object",
                "additionalProperties": False,
                "required": ["max_parameters_to_optimize"],
                "properties": {
                    "max_parameters_to_optimize": {"type": "integer", "minimum": 0},
                    "forbidden_overfitting_practices": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
            },
            "version_history": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["version", "changed_at", "change_summary"],
                    "properties": {
                        "version": {"type": "string"},
                        "changed_at": {"type": "string"},
                        "change_summary": {"type": "string"},
                        "previous_fingerprint": {"type": ["string", "null"]},
                    },
                },
            },
            # Status fields aligned to StatusManager tracks (D7).
            "validation_status": {
                "type": "string",
                "enum": [
                    "RESEARCH_CANDIDATE",
                    "SCHEMA_VALIDATION_FAILED",
                    "DUPLICATE_REJECTED",
                    "IMPLEMENTATION_PENDING",
                    "IMPLEMENTATION_READY",
                    "BLOCKED_IMPLEMENTATION",
                    "BACKTEST_PENDING",
                    "BACKTEST_PASS",
                    "BACKTEST_FAILED",
                    "BACKTEST_INCONCLUSIVE",
                    "BLOCKED_DATA_UNAVAILABLE",
                    "OUT_OF_SAMPLE_PENDING",
                    "OUT_OF_SAMPLE_PASS",
                    "OUT_OF_SAMPLE_FAILED",
                    "ROBUSTNESS_PENDING",
                    "ROBUSTNESS_PASS",
                    "ROBUSTNESS_FAILED",
                    "GOVERNANCE_REVIEW_PENDING",
                    "OWNER_APPROVAL_REQUIRED",
                    "REJECTED",
                ],
            },
            "backtest_status": {
                "type": "string",
                "enum": [
                    "UNTESTED",
                    "PENDING",
                    "RUNNING",
                    "PASSED",
                    "FAILED",
                    "INCONCLUSIVE",
                    "BLOCKED_DATA_UNAVAILABLE",
                    "NOT_APPLICABLE",
                ],
            },
            "out_of_sample_status": {
                "type": "string",
                "enum": [
                    "UNTESTED",
                    "PENDING",
                    "PASSED",
                    "FAILED",
                    "BLOCKED_DATA_UNAVAILABLE",
                    "NOT_APPLICABLE",
                ],
            },
            "robustness_status": {
                "type": "string",
                "enum": [
                    "UNTESTED",
                    "PENDING",
                    "PASSED",
                    "FAILED",
                    "BLOCKED_DATA_UNAVAILABLE",
                    "NOT_APPLICABLE",
                ],
            },
            "governance_status": {
                "type": "string",
                "enum": [
                    "NOT_STARTED",
                    "GOVERNANCE_REVIEW_PENDING",
                    "OWNER_APPROVAL_REQUIRED",
                    "REJECTED",
                ],
            },
            "promotion_status": {
                "type": "string",
                "enum": ["NOT_ELIGIBLE", "ELIGIBILITY_REVIEW", "ELIGIBLE_PENDING_OWNER"],
            },
            "labels": {
                "type": "array",
                "items": {
                    "type": "string",
                    "enum": [
                        "UNTESTED",
                        "RESEARCH_CANDIDATE",
                        "NOT_APPROVED_FOR_LIVE",
                        "NO_PERFORMANCE_CLAIMS",
                        "REQUIRES_AUTHENTIC_MT5",
                    ],
                },
            },
            "fingerprint": {"type": ["string", "null"]},
            "ingestion_metadata": {"type": ["object", "null"]},
        },
    }


# ---- Explicit v1 -> v2 migration (never silent reinterpretation) ----

_V1_GOVERNANCE_MAP = {
    "NOT_STARTED": "NOT_STARTED",
    "PENDING": "GOVERNANCE_REVIEW_PENDING",
    "APPROVED": "OWNER_APPROVAL_REQUIRED",  # v1 'APPROVED' never implies live approval
    "REJECTED": "REJECTED",
    "OWNER_REVIEW": "OWNER_APPROVAL_REQUIRED",
}

_V1_PROMOTION_MAP = {
    "NOT_ELIGIBLE": "NOT_ELIGIBLE",
    "CANDIDATE": "ELIGIBILITY_REVIEW",
    "BLOCKED": "NOT_ELIGIBLE",
    "OWNER_ONLY": "ELIGIBLE_PENDING_OWNER",
}


def migrate_v1_to_v2(package: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Migrate a v1.0.0 package to v2.0.0. Returns (migrated, migration_record).

    Every change is recorded in the migration record. The original package is
    never modified in place.
    """
    if package.get("schema_version") != SCHEMA_VERSION_V1:
        raise ValueError(
            f"migrate_v1_to_v2 expects schema_version={SCHEMA_VERSION_V1}, "
            f"got {package.get('schema_version')!r}"
        )
    out = dict(package)
    record: Dict[str, Any] = {
        "from_schema_version": SCHEMA_VERSION_V1,
        "to_schema_version": SCHEMA_VERSION_V2,
        "migrated_at": datetime.now(timezone.utc).isoformat(),
        "enum_mappings": {},
        "defaults_added": [],
        "fields_rewritten": [],
    }

    out["schema_version"] = SCHEMA_VERSION_V2

    # Rule determinism: add evaluation mode; map v1 operator synonyms
    # explicitly (never silent reinterpretation — every mapping is recorded).
    for kind in ("entry_rules", "exit_rules"):
        rules = out.get(kind) or []
        new_rules = []
        for r in rules:
            nr = dict(r)
            if "evaluation" not in nr:
                nr["evaluation"] = "candle_close"
                record["defaults_added"].append(
                    f"{kind}[{nr.get('id', '?')}].evaluation=candle_close"
                )
            op = nr.get("operator")
            if op in V1_OPERATOR_SYNONYMS:
                nr["operator"] = V1_OPERATOR_SYNONYMS[op]
                record["enum_mappings"][f"{kind}[{nr.get('id', '?')}].operator"] = {
                    op: nr["operator"]
                }
            new_rules.append(nr)
        out[kind] = new_rules
        record["fields_rewritten"].append(kind)

    # Indicator param renames (v1 samples used 'std' for BBANDS stdev).
    for i, ind in enumerate(out.get("indicators", [])):
        params = dict(ind.get("params", {}))
        if "std" in params and "stddev" not in params:
            params["stddev"] = params.pop("std")
            record["enum_mappings"][f"indicators[{i}].params"] = {"std": "stddev"}
            out["indicators"][i] = dict(ind, params=params)

    # Cost units made explicit (v1 had no units fields).
    if "spread_requirements" in out and "units" not in out["spread_requirements"]:
        out["spread_requirements"] = dict(out["spread_requirements"], units="pips")
        record["defaults_added"].append("spread_requirements.units=pips")
    if "slippage_assumptions" in out and "units" not in out["slippage_assumptions"]:
        out["slippage_assumptions"] = dict(out["slippage_assumptions"], units="pips")
        record["defaults_added"].append("slippage_assumptions.units=pips")
    if "commission_requirements" in out and "basis" not in out["commission_requirements"]:
        cr = dict(out["commission_requirements"])
        cr["basis"] = "per_lot_round_turn" if cr.get("per_lot_round_turn") is not None else "none"
        out["commission_requirements"] = cr
        record["defaults_added"].append(f"commission_requirements.basis={cr['basis']}")

    # Tick/real-volume requirements become required blocks.
    out.setdefault("tick_data_requirements", {"required": False, "min_tick_quality": "any"})
    out.setdefault("volume_data_requirements", {"required": False, "type": "any"})
    for k in ("tick_data_requirements", "volume_data_requirements"):
        if k not in package:
            record["defaults_added"].append(f"{k}={{required: false}}")

    # Data provenance gains authenticity (v1 packages are research samples).
    if "data_provenance" in out and "authenticity" not in out["data_provenance"]:
        out["data_provenance"] = dict(out["data_provenance"], authenticity="unknown")
        record["defaults_added"].append("data_provenance.authenticity=unknown")

    # Risk interface: add interim max_total_exposure (mandate stricter value).
    sri = dict(out.get("strategy_risk_interface", {}))
    if "max_total_exposure" not in sri:
        sri["max_total_exposure"] = 1
        record["defaults_added"].append(
            "strategy_risk_interface.max_total_exposure=1 (Mission-4 interim stricter value)"
        )
    out["strategy_risk_interface"] = sri

    # Status enum remaps (v1 -> StatusManager tracks).
    if "governance_status" in out:
        old = out["governance_status"]
        out["governance_status"] = _V1_GOVERNANCE_MAP.get(old, "NOT_STARTED")
        record["enum_mappings"]["governance_status"] = {old: out["governance_status"]}
    if "promotion_status" in out:
        old = out["promotion_status"]
        out["promotion_status"] = _V1_PROMOTION_MAP.get(old, "NOT_ELIGIBLE")
        record["enum_mappings"]["promotion_status"] = {old: out["promotion_status"]}
    if out.get("backtest_status") == "UNTESTED":
        pass  # same enum
    if out.get("out_of_sample_status") in (
        "UNTESTED",
        "PENDING",
        "PASSED",
        "FAILED",
        "NOT_APPLICABLE",
    ):
        pass

    # Labels: keep only v2-known labels, record drops.
    v2_labels = {
        "UNTESTED",
        "RESEARCH_CANDIDATE",
        "NOT_APPROVED_FOR_LIVE",
        "NO_PERFORMANCE_CLAIMS",
        "REQUIRES_AUTHENTIC_MT5",
    }
    labels = out.get("labels", [])
    kept = [l for l in labels if l in v2_labels]
    dropped = [l for l in labels if l not in v2_labels]
    if dropped:
        record["fields_rewritten"].append(f"labels dropped (unknown): {dropped}")
    out["labels"] = kept

    mig = out.get("ingestion_metadata") or {}
    mig = dict(mig)
    mig["migration"] = record
    out["ingestion_metadata"] = mig
    return out, record
