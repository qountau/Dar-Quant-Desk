"""Authoritative, fail-closed portfolio entry gate for mandate-controlled profiles.

This module deliberately consumes broker-normalized evidence rather than guessing
spread/news/volatility limits or FX conversions. Callers must supply complete,
current evidence; absent evidence is a denial. Protective position management is
outside this entry-only service.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

from nexus_scalp.database.fabric.durable_entry_counter import DurableEntryCounter
from nexus_scalp.risk.time_policy import eat_day

__all__ = [
    "DurableEntryCounter",
    "EntryEvidence",
    "PositionRisk",
    "RiskDecision",
    "eat_day",
    "evaluate_entry",
]


@dataclass(frozen=True)
class PositionRisk:
    symbol: str
    risk_account_currency: float | None
    gross_notional_account_currency: float | None
    currency_exposure: dict[str, float] = field(default_factory=dict)
    protected: bool = True


@dataclass(frozen=True)
class EntryEvidence:
    account_id: str
    eat_day: date
    equity: float
    new_symbol: str
    proposed_risk_account_currency: float | None
    proposed_gross_notional_account_currency: float | None
    proposed_currency_exposure: dict[str, float]
    positions: tuple[PositionRisk, ...]
    pending_entry_count: int
    freshness_ok: bool
    broker_session_ok: bool
    news_clear: bool
    spread_clear: bool
    volatility_clear: bool
    baseline_equity: float | None
    daily_loss_pct: float | None = None
    overall_drawdown_pct: float | None = None
    proposed_risk_pct: float | None = None
    limit_risk_per_trade_pct: float = 0.25
    limit_daily_loss_pct: float = 1.0
    limit_overall_drawdown_pct: float = 5.0
    limit_daily_entries: int = 6
    limit_symbol_entries: int = 2
    limit_positions: int = 3
    limit_aggregate_risk_pct: float = 0.75
    limit_gross_leverage: float = 2.0
    # Correlated currency concentration cannot be evaluated without an approved
    # cap. None means report exposure but deny entry under the stated mandate.
    currency_concentration_limit: float | None = None


@dataclass(frozen=True)
class RiskDecision:
    allowed: bool
    reasons: tuple[str, ...]
    gross_leverage: float | None = None
    currency_exposure: dict[str, float] = field(default_factory=dict)


def evaluate_entry(
    e: EntryEvidence, *, accepted_today: int, accepted_symbol_today: int
) -> RiskDecision:
    """Pure deterministic risk arbitration; any unknown required input denies."""
    reasons: list[str] = []
    if not e.account_id or not e.new_symbol:
        reasons.append("account_or_symbol_unknown")
    if (
        not isinstance(e.equity, (int, float))
        or not math.isfinite(e.equity)
        or e.equity <= 0
    ):
        reasons.append("invalid_equity")
    if e.baseline_equity is None or not math.isfinite(e.baseline_equity) or e.baseline_equity <= 0:
        reasons.append("daily_equity_baseline_unavailable")
    if (
        e.proposed_risk_account_currency is None
        or not math.isfinite(e.proposed_risk_account_currency)
        or e.proposed_risk_account_currency < 0
    ):
        reasons.append("proposed_stop_risk_unavailable")
    if (
        e.proposed_gross_notional_account_currency is None
        or not math.isfinite(e.proposed_gross_notional_account_currency)
        or e.proposed_gross_notional_account_currency < 0
    ):
        reasons.append("proposed_notional_unavailable")
    if e.pending_entry_count < 0:
        reasons.append("pending_entry_count_invalid")
    numeric_limits = (
        e.limit_risk_per_trade_pct,
        e.limit_daily_loss_pct,
        e.limit_overall_drawdown_pct,
        e.limit_daily_entries,
        e.limit_symbol_entries,
        e.limit_positions,
        e.limit_aggregate_risk_pct,
        e.limit_gross_leverage,
    )
    if any(not math.isfinite(float(value)) or value <= 0 for value in numeric_limits):
        reasons.append("risk_limit_invalid")
    if e.daily_loss_pct is None or not math.isfinite(e.daily_loss_pct):
        reasons.append("daily_loss_evidence_unavailable")
    elif e.daily_loss_pct >= e.limit_daily_loss_pct:
        reasons.append("daily_loss_limit_reached")
    if e.overall_drawdown_pct is None or not math.isfinite(e.overall_drawdown_pct):
        reasons.append("overall_drawdown_evidence_unavailable")
    elif e.overall_drawdown_pct >= e.limit_overall_drawdown_pct:
        reasons.append("overall_drawdown_limit_reached")
    if e.proposed_risk_pct is None or not math.isfinite(e.proposed_risk_pct):
        reasons.append("individual_trade_risk_unavailable")
    elif e.proposed_risk_pct > e.limit_risk_per_trade_pct:
        reasons.append("individual_trade_risk_limit_exceeded")
    if not e.freshness_ok:
        reasons.append("stale_or_unknown_market_data")
    if not e.broker_session_ok:
        reasons.append("broker_session_closed_or_unknown")
    if not e.news_clear:
        reasons.append("news_calendar_blocked_or_unavailable")
    if not e.spread_clear:
        reasons.append("spread_limit_missing_or_exceeded")
    if not e.volatility_clear:
        reasons.append("volatility_limit_missing_or_exceeded")
    if e.currency_concentration_limit is None:
        reasons.append("currency_concentration_limit_unapproved")
    if any(not p.protected for p in e.positions):
        reasons.append("unprotected_or_unmanaged_position")

    open_count = len(e.positions) + max(0, e.pending_entry_count)
    if open_count >= e.limit_positions:
        reasons.append("maximum_positions_reached")
    if accepted_today >= e.limit_daily_entries:
        reasons.append("daily_accepted_entry_limit_reached")
    if accepted_symbol_today >= e.limit_symbol_entries:
        reasons.append("symbol_daily_accepted_entry_limit_reached")

    risks = [p.risk_account_currency for p in e.positions]
    if (
        any(v is None or not math.isfinite(v) or v < 0 for v in risks)
        or e.proposed_risk_account_currency is None
        or not math.isfinite(e.proposed_risk_account_currency)
    ):
        reasons.append("open_position_stop_risk_unknown")
        aggregate_risk_pct = None
    else:
        aggregate_risk = sum(float(v) for v in risks) + e.proposed_risk_account_currency
        aggregate_risk_pct = (
            aggregate_risk / e.equity * 100
            if isinstance(e.equity, (int, float)) and e.equity > 0
            else None
        )
        if aggregate_risk_pct is not None and aggregate_risk_pct > e.limit_aggregate_risk_pct:
            reasons.append("aggregate_open_risk_limit_exceeded")

    notionals = [p.gross_notional_account_currency for p in e.positions]
    if (
        any(v is None or not math.isfinite(v) or v < 0 for v in notionals)
        or e.proposed_gross_notional_account_currency is None
        or not math.isfinite(e.proposed_gross_notional_account_currency)
    ):
        reasons.append("gross_notional_unknown")
        leverage = None
    else:
        gross = sum(float(v) for v in notionals) + e.proposed_gross_notional_account_currency
        leverage = (
            gross / e.equity
            if isinstance(e.equity, (int, float)) and e.equity > 0
            else None
        )
        if leverage is not None and leverage > e.limit_gross_leverage:
            reasons.append("gross_effective_leverage_limit_exceeded")

    currency_exposure: dict[str, float] = {}
    exposure_invalid = False
    # SECTION 08 (S08-6): malformed evidence containers (None / non-mapping)
    # must DENY via the existing `currency_exposure_unknown` reason, never
    # crash the gate (mandate: unknown risk inputs -> fail closed).
    exposure_rows: list[tuple[object, object]] = []
    for p in e.positions:
        rows = getattr(p, "currency_exposure", None)
        if not isinstance(rows, dict):
            exposure_invalid = True
            continue
        exposure_rows.extend(rows.items())
    proposed_rows = e.proposed_currency_exposure
    if not isinstance(proposed_rows, dict):
        exposure_invalid = True
    else:
        exposure_rows.extend(proposed_rows.items())
    for currency, raw_amount in exposure_rows:
        try:
            amount = float(raw_amount)
        except (TypeError, ValueError):
            exposure_invalid = True
            continue
        if not currency or not math.isfinite(amount):
            exposure_invalid = True
            continue
        total = currency_exposure.get(currency, 0.0) + amount
        if not math.isfinite(total):
            exposure_invalid = True
            continue
        currency_exposure[currency] = total
    if exposure_invalid:
        reasons.append("currency_exposure_unknown")
    concentration_cap = e.currency_concentration_limit
    if concentration_cap is not None and (
        not math.isfinite(concentration_cap) or concentration_cap < 0
    ):
        reasons.append("currency_concentration_limit_invalid")
    elif (
        concentration_cap is not None
        and isinstance(e.equity, (int, float))
        and math.isfinite(e.equity)
        and e.equity > 0
        and any(abs(amount) / e.equity > concentration_cap for amount in currency_exposure.values())
    ):
        reasons.append("currency_concentration_limit_exceeded")
    return RiskDecision(not reasons, tuple(dict.fromkeys(reasons)), leverage, currency_exposure)
