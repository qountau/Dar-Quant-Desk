"""Grok proposal -> valid v2 strategy package converter (SECTION 12, S12-7).

A Grok proposal is an UNVERIFIED HYPOTHESIS. This module converts a VIABLE
proposal into a schema-valid v2 package so it can enter the EXISTING
ingestion -> registry -> implementation -> backtest lifecycle. Anything
not convertible is REJECTED WITH EXPLICIT REASONS (mandate §12 acceptance)
— durable, never silently dropped, never silently defaulted on core logic.

Hard rules:
  * Core logic is NEVER invented: entry/exit rules, indicators, stop and
    target definitions and a non-empty in-universe asset set must come from
    the proposal in machine form (RULE_SEMANTICS vocabulary). Free-text
    logic is rejected as not implementable.
  * Supporting fields the schema requires (status enums, cost-requirement
    contracts, provenance, honest UNVERIFIED labels) are filled explicitly
    and recorded in known_limitations — nothing silent.
  * The converted package is validated with the REAL SchemaValidator and
    the REAL compile_implementation before it is offered to the queue.
  * No execution/risk authority anywhere in this module.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from .implementation import ImplementationBlocker, compile_implementation
from .rule_semantics import RULE_SEMANTICS
from .schema_v2 import SCHEMA_VERSION_V2
from .schema_validator import SchemaValidator

_ALLOWED_TF = ("M1", "M5")
_ALLOWED_CTX_TF = ("M5", "M15", "M30", "H1")
_SESSIONS = ("asian", "london", "new_york", "london_ny_overlap", "sydney", "all")
_REGIMES = ("trending", "ranging", "high_volatility", "low_volatility", "any")
_FAMILIES = (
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
)
_INDICATOR_NAMES = ("EMA", "SMA", "WMA", "RSI", "ATR", "ADX", "MACD", "BBANDS", "VOLUME")
_ID_RE = re.compile(r"[^A-Za-z0-9._\-]")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _san_strategy_id(raw: str) -> str:
    s = _ID_RE.sub("_", str(raw or "")).strip("_")
    if not s or not s[0].isalnum():
        s = "GROK_" + s
    if len(s) < 3:
        s = (s + "_HYP")[:3]
    return s[:64]


def _map_family(proposal: dict[str, Any]) -> str:
    fam = str(proposal.get("strategy_family", "")).lower().replace(" ", "_")
    if fam in _FAMILIES:
        return fam
    text = " ".join(
        str(proposal.get(k, "")) for k in ("title", "intended_regimes", "entry_logic")
    ).lower()
    for key, fam_name in (
        ("momentum", "momentum_continuation"),
        ("sweep", "liquidity_sweep_reclaim"),
        ("mean_reversion", "mean_reversion"),
        ("mean reversion", "mean_reversion"),
        ("breakout", "breakout_scalp"),
        ("range", "mean_reversion"),
        ("session", "session_open_range"),
        ("news", "news_reaction"),
        ("volatility", "volatility_adaptive"),
    ):
        if key in text:
            return fam_name
    return "other"


def _clean_rules(raw: Any, kind: str, reasons: list[str]) -> list[dict[str, Any]]:
    """Accept ONLY machine rules in the RULE_SEMANTICS vocabulary."""
    if not isinstance(raw, list) or not raw:
        reasons.append(
            f"{kind}: proposal provides no machine-implementable rules "
            "(list of {id, operator, left, right, evaluation} required; "
            "free-text logic is not implementable)"
        )
        return []
    out: list[dict[str, Any]] = []
    for i, r in enumerate(raw):
        if not isinstance(r, dict):
            reasons.append(f"{kind}[{i}]: not an object")
            continue
        rid = _ID_RE.sub("_", str(r.get("id") or f"{kind[:3]}_{i}")).lower()[:64]
        rid = re.sub(r"[^a-z0-9_]", "_", rid)
        op = r.get("operator")
        if op not in RULE_SEMANTICS:
            reasons.append(f"{kind}[{rid}]: operator '{op}' not in formal RULE_SEMANTICS registry")
            continue
        left = r.get("left")
        if not isinstance(left, (str, int, float)) or isinstance(left, bool):
            reasons.append(f"{kind}[{rid}]: left operand missing/invalid")
            continue
        right = r.get("right")
        if isinstance(right, bool) or not isinstance(right, (str, int, float, type(None))):
            reasons.append(f"{kind}[{rid}]: right operand invalid")
            continue
        ev = r.get("evaluation") or "candle_close"
        if ev not in ("candle_close", "tick"):
            reasons.append(f"{kind}[{rid}]: evaluation '{ev}' invalid")
            continue
        rule: dict[str, Any] = {
            "id": rid or f"rule_{i}",
            "operator": op,
            "left": left,
            "right": right,
            "evaluation": ev,
        }
        params = r.get("params")
        if isinstance(params, dict):
            clean_params = {
                k: v for k, v in params.items() if isinstance(v, (int, float, str, bool))
            }
            if clean_params:
                rule["params"] = clean_params
        if isinstance(r.get("description"), str):
            rule["description"] = r["description"][:500]
        out.append(rule)
    return out


def _clean_indicators(raw: Any, reasons: list[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for i, ind in enumerate(raw if isinstance(raw, list) else []):
        if not isinstance(ind, dict):
            reasons.append(f"indicators[{i}]: not an object")
            continue
        name = str(ind.get("name", "")).upper()
        if name not in _INDICATOR_NAMES:
            reasons.append(f"indicators[{i}]: '{name}' not in indicator whitelist")
            continue
        tf = str(ind.get("timeframe", "")).upper()
        if tf not in _ALLOWED_CTX_TF and tf not in _ALLOWED_TF:
            reasons.append(f"indicators[{i}]: timeframe '{tf}' unsupported")
            continue
        params = ind.get("params") if isinstance(ind.get("params"), dict) else {}
        clean_params = {k: v for k, v in params.items() if isinstance(v, (int, float))}
        out.append({"name": name, "params": clean_params, "timeframe": tf})
    if not out:
        reasons.append("indicators: no whitelist-valid indicator provided")
    return out


def _clean_level_block(raw: Any, kind: str, reasons: list[str]) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        reasons.append(f"{kind}: missing structured stop/target definition")
        return None
    t = str(raw.get("type", ""))
    allowed = (
        ("fixed_pips", "atr_multiple", "structure", "percentage", "none")
        if kind == "stop_loss"
        else ("fixed_pips", "atr_multiple", "risk_reward", "structure", "trailing", "none")
    )
    if t not in allowed:
        reasons.append(f"{kind}: type '{t}' not in {allowed}")
        return None
    val = raw.get("value")
    if val is not None and (isinstance(val, bool) or not isinstance(val, (int, float))):
        reasons.append(f"{kind}: value must be numeric or null")
        return None
    block: dict[str, Any] = {"type": t, "value": val}
    if kind == "stop_loss" and isinstance(raw.get("atr_period"), int):
        block["atr_period"] = raw["atr_period"]
    if kind == "take_profit" and isinstance(raw.get("risk_reward_ratio"), (int, float)):
        block["risk_reward_ratio"] = float(raw["risk_reward_ratio"])
    if isinstance(raw.get("notes"), str):
        block["notes"] = raw["notes"][:300]
    return block


def convert_proposal_to_package(
    proposal: dict[str, Any],
    *,
    provider_metadata: dict[str, Any],
    research_universe: list[str],
    research_run_id: str,
    context_version: str = "ctx-v1",
    prompt_version: str = "prompt-v2",
) -> tuple[dict[str, Any] | None, list[str]]:
    """Return (valid_v2_package, []) or (None, rejection_reasons)."""
    reasons: list[str] = []
    if not isinstance(proposal, dict):
        return None, ["proposal is not an object"]

    sid = _san_strategy_id(proposal.get("strategy_id") or proposal.get("title") or "")
    name = str(proposal.get("title") or proposal.get("strategy_name") or sid)[:120] or sid
    version = str(proposal.get("strategy_version") or "1.0.0")[:32]

    hypothesis_parts = [
        str(proposal.get(k) or "")
        for k in ("research_hypothesis", "entry_logic", "assumptions", "title")
    ]
    hypothesis = " | ".join(p for p in hypothesis_parts if p).strip()
    if not hypothesis:
        reasons.append("proposal carries no hypothesis/entry description")

    uni_upper = {s.upper() for s in research_universe}
    raw_assets = proposal.get("intended_assets") or proposal.get("market_universe") or []
    assets = [
        str(a).upper()
        for a in (raw_assets if isinstance(raw_assets, list) else [])
        if str(a).upper() in uni_upper
    ]
    assets = sorted(dict.fromkeys(assets))
    if not assets:
        reasons.append(
            "intended_assets: none of the proposal's instruments are inside the "
            f"approved research universe {sorted(uni_upper)}"
        )

    raw_tf = proposal.get("timeframes") or {}
    entry_tf = [
        str(t).upper()
        for t in (
            raw_tf.get("entry", raw_tf) if isinstance(raw_tf, dict) else raw_tf if isinstance(raw_tf, list) else []
        )
        if str(t).upper() in _ALLOWED_TF
    ]
    ctx_tf = [
        str(t).upper()
        for t in (raw_tf.get("context", []) if isinstance(raw_tf, dict) else [])
        if str(t).upper() in _ALLOWED_CTX_TF
    ]

    entry_rules = _clean_rules(proposal.get("entry_rules"), "entry_rules", reasons)
    exit_rules = _clean_rules(proposal.get("exit_rules"), "exit_rules", reasons)
    indicators = _clean_indicators(proposal.get("indicators"), reasons)
    stop_loss = _clean_level_block(proposal.get("stop_loss"), "stop_loss", reasons)
    take_profit = _clean_level_block(proposal.get("take_profit"), "take_profit", reasons)

    sess_raw = (proposal.get("session_conditions") or {}).get("allowed_sessions") or []
    sessions = [str(s).lower() for s in sess_raw if str(s).lower() in _SESSIONS] or ["all"]
    reg_raw = proposal.get("intended_regimes") or proposal.get("regime_requirements") or []
    if isinstance(reg_raw, dict):
        reg_raw = reg_raw.get("required_regimes", [])
    regimes = [str(r).lower() for r in (reg_raw if isinstance(reg_raw, list) else []) if str(r).lower() in _REGIMES] or ["any"]

    if reasons:
        return None, reasons

    limitations = [
        "GROK_UNVERIFIED_HYPOTHESIS: this package was machine-converted from an "
        "xAI Grok proposal and carries NO performance evidence.",
        "Converter-filled schema defaults (explicit, never silent): "
        "timeframes/sessions/regimes defaulted where the proposal was silent; "
        "max_bars_held defaulted to 12; cost-requirement contracts set to the "
        "project's fail-closed research defaults; data_provenance.authenticity=unknown.",
    ]
    pkg: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION_V2,
        "strategy_id": sid,
        "strategy_name": name,
        "strategy_version": version,
        "research_run_id": research_run_id[:120],
        "created_at": _now(),
        "strategy_family": _map_family(proposal),
        "strategy_type": "rule_based",
        "scalping_classification": "short",
        "research_hypothesis": hypothesis[:4000],
        "novelty_assessment": {
            "is_novel": True,
            "similarity_notes": "Grok proposal — novelty unverified until dedup fingerprinting runs at ingestion.",
            "prior_related_strategies": [],
        },
        "market_universe": assets,
        "timeframes": {"entry": entry_tf or ["M5"], "context": ctx_tf or ["M5", "M15"]},
        "session_conditions": {"allowed_sessions": sessions, "timezone": "Africa/Dar_es_Salaam"},
        "regime_requirements": {"required_regimes": regimes},
        "indicators": indicators,
        "entry_rules": entry_rules,
        "exit_rules": exit_rules,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "max_holding_duration": {"value": 12, "unit": "bars"},
        "max_bars_held": 12,
        "spread_requirements": {"max_spread_pips": 25.0, "units": "pips", "notes": "converter default; XAUUSD-scale ceiling — validated against real spreads at backtest"},
        "slippage_assumptions": {"assumed_slippage_pips": 2.5, "units": "pips", "notes": "converter default from evidence ledger p95 worst observed"},
        "commission_requirements": {"basis": "per_lot_round_turn", "currency": "USD", "per_lot_round_turn": 0.0, "notes": "evidence-probed broker commission 0.0"},
        "tick_data_requirements": {"required": False, "min_tick_quality": "any"},
        "volume_data_requirements": {"required": False, "type": "tick_volume"},
        "news_filter": {"enabled": False},
        "instrument_specification_requirements": {},
        "execution_constraints": {"max_positions_per_instrument": 1, "allow_hedging": False, "order_types": ["market"]},
        "strategy_risk_interface": {
            # Owner mandate constants (schema-pinned; informational contract —
            # this module has no risk authority and changes no limits).
            "risk_per_trade_pct": 0.25,
            "daily_loss_limit_pct": 1.0,
            "max_drawdown_pct": 5.0,
            "aggregate_open_risk_pct": 0.75,
            "max_effective_leverage": 2.0,
            "max_simultaneous_positions": 3,
            "max_new_entries_per_eat_day": 10000,
            "max_entries_per_instrument_per_eat_day": 30,
            "timezone": "Africa/Dar_es_Salaam",
            "max_total_exposure": 1,
            "exposure_conflict_note": "owner mandate 3 simultaneous; stricter-of-conflicts 1 pending owner resolution (D-O5)",
        },
        "implementation_readiness": {"mql5_ready": False, "python_ready": True, "complexity": "medium", "notes": "machine-converted hypothesis; not yet implemented as a live strategy"},
        "backtest_requirements": {
            "walk_forward": True,
            "out_of_sample_locked": True,
            "realistic_costs": True,
            "min_trades": 30,
            "regime_analysis": True,
            "monte_carlo": True,
        },
        "authentic_data_requirements": {
            "require_authentic_mt5": True,
            "synthetic_forbidden_for_promotion": True,
            "data_window_notes": "promotion evidence requires authentic MT5 history",
        },
        "data_provenance": {
            "source": "xai_grok_responses_api",
            "collection_method": "authenticated_api_request",
            "broker": None,
            "collection_window": None,
            "authenticity": "unknown",
            "notes": "proposal text is an authentic Grok response; its trading claims are unverified",
        },
        "research_sources": [
            {
                "type": "other",
                "citation": f"xAI Grok response {provider_metadata.get('response_id') or 'unknown'}",
                "url": None,
                "notes": (
                    f"provider={provider_metadata.get('provider')} "
                    f"model_requested={provider_metadata.get('model_requested')} "
                    f"model_responded={provider_metadata.get('model_responded')} "
                    f"created_at={provider_metadata.get('created_at')} "
                    f"context_version={context_version} prompt_version={prompt_version} "
                    f"proposal_version={proposal.get('proposal_version') or 'v1'}"
                )[:1000],
            }
        ],
        "known_limitations": limitations,
        "failure_conditions": [
            "hypothesis fails if authentic-data backtest/OOS gates fail (see registry status history)"
        ],
        "duplicate_detection_metadata": {
            "logic_fingerprint_components": ["entry_rules", "exit_rules", "stop_loss", "take_profit"]
        },
        "parameter_ranges": {},
        "optimization_constraints": {
            "max_parameters_to_optimize": 0,
            "forbidden_overfitting_practices": ["no tuning on OOS", "no selection on validation data"],
        },
        "version_history": [
            {
                "version": version,
                "changed_at": _now(),
                "change_summary": "machine-converted from xAI Grok proposal; UNVERIFIED_HYPOTHESIS",
                "previous_fingerprint": None,
            }
        ],
        "validation_status": "RESEARCH_CANDIDATE",
        "backtest_status": "UNTESTED",
        "out_of_sample_status": "UNTESTED",
        "robustness_status": "UNTESTED",
        "governance_status": "NOT_STARTED",
        "promotion_status": "NOT_ELIGIBLE",
        "labels": ["UNTESTED", "RESEARCH_CANDIDATE", "NOT_APPROVED_FOR_LIVE", "NO_PERFORMANCE_CLAIMS", "REQUIRES_AUTHENTIC_MT5"],
        "fingerprint": None,
        "ingestion_metadata": None,
    }

    # Real gates: schema + implementation semantics. Never offered to the
    # queue unless BOTH pass.
    validator = SchemaValidator(allowed_universe=research_universe)
    _out, _mig, ok, errors = validator.validate_and_migrate(dict(pkg))
    if not ok:
        return None, [f"schema: {e}" for e in errors[:12]]
    compiled = compile_implementation(pkg)
    if isinstance(compiled, ImplementationBlocker):
        return None, [f"implementation: {r}" for r in compiled.reasons[:12]]
    return pkg, []
