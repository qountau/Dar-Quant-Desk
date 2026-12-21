"""Formal rule semantics registry (mandate: define or reject undefined semantics).

Every operator the schema whitelists has a precise evaluation definition here.
Candidates carrying operators NOT in this registry are rejected at semantic
validation and can never reach the Backtesting Agent as executable. This
module is the single vocabulary reference for implementation/backtest agents.
"""

from __future__ import annotations

from typing import Dict, FrozenSet, Tuple

# Operator -> formal evaluation semantics (candle_close or tick evaluation per
# the rule's `evaluation` field; comparisons use the evaluation bar's value).
RULE_SEMANTICS: Dict[str, str] = {
    "greater_than": "left > right at evaluation bar close",
    "less_than": "left < right at evaluation bar close",
    "greater_or_equal": "left >= right at evaluation bar close",
    "less_or_equal": "left <= right at evaluation bar close",
    "equals": "left == right at evaluation bar close",
    "not_equals": "left != right at evaluation bar close",
    "crosses_above": "left crosses above right: prev_bar(left) <= prev_bar(right) AND bar(left) > bar(right)",
    "crosses_below": "left crosses below right: prev_bar(left) >= prev_bar(right) AND bar(left) < bar(right)",
    "in_range": "params.lo <= left <= params.hi (right unused or level ref)",
    "outside_range": "left < params.lo OR left > params.hi",
    "new_high": (
        "left series makes a rolling high: bar(left) >= max(left over params.lookback bars); "
        "right may name the level ref if provided"
    ),
    "rising": "left increased over params.lookback bars: bar(left) > bar_lookback(left, params.lookback)",
    "falling": "left decreased over params.lookback bars: bar(left) < bar_lookback(left, params.lookback)",
    "volume_spike": "left(volume) > right(multiplier) * SMA(volume, params.avg_period)",
    "spread_ok": "current_spread <= right, in instrument pip units (cost gate)",
}

# Operators with a single operand (right side must be null/omitted).
UNARY_OPS: FrozenSet[str] = frozenset({"rising", "falling"})

# Operators that MUST carry specific params (undefined semantics otherwise).
REQUIRED_PARAMS: Dict[str, Tuple[str, ...]] = {
    "new_high": ("lookback",),
    "rising": ("lookback",),
    "falling": ("lookback",),
    "volume_spike": ("avg_period",),
    "in_range": ("lo", "hi"),
    "outside_range": ("lo", "hi"),
}

# v1 synonyms mapped to canonical operators during explicit migration only.
V1_OPERATOR_SYNONYMS: Dict[str, str] = {
    "price_above": "greater_than",
    "price_below": "less_than",
    "greater_equal": "greater_or_equal",
    "less_equal": "less_or_equal",
    "cross_above": "crosses_above",
    "cross_below": "crosses_below",
}

# Reserved semantic operands (price/state series provided by the runtime).
RESERVED_REFS: FrozenSet[str] = frozenset(
    {
        "open",
        "high",
        "low",
        "close",
        "bid",
        "ask",
        "volume",
        "tick_volume",
        "real_volume",
        "current_spread",
        "bars_held",
        "equity",
    }
)

INDICATOR_LINE_NAMES: FrozenSet[str] = frozenset(
    {"EMA", "SMA", "WMA", "RSI", "ATR", "ADX", "MACD", "BBANDS", "VOLUME"}
)
