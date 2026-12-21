"""Deterministic strategy fingerprinting with order-policy canonicalization.

Fixes D6: v1.0.0 sorted ALL lists indiscriminately, so two strategies whose
ordered rule sequences differ (different behaviour) collapsed to one
fingerprint. Here only order-irrelevant collections are sorted; ordered
semantic sequences (entry/exit/breakeven rule lists) are preserved.
Dict keys are always sorted (JSON object order is not semantic).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Set

# Top-level fields whose list values are SETS (order-irrelevant).
ORDER_INSENSITIVE_FIELDS: Set[str] = {
    "market_universe",
    "indicators",
    "session_conditions",
    "regime_requirements",
    "required_data",
    "news_filter_days",
}

# Nested keys whose list values are logical condition groups (AND/OR sets).
ORDER_INSENSITIVE_NESTED_KEYS: Set[str] = {
    "all_of",
    "any_of",
    "conditions",
    "instruments",
    "sessions",
}

# Explicitly ordered semantic sequences (never sorted).
ORDER_SENSITIVE_FIELDS: Set[str] = {
    "entry_rules",
    "exit_rules",
    "breakeven_rules",
    "execution_constraints",
    "trailing_stop",
    "stop_loss",
    "take_profit",
    "max_holding_duration",
    "max_bars_held",
}

CORE_FIELDS = [
    "strategy_family",
    "strategy_type",
    "scalping_classification",
    "market_universe",
    "timeframes",
    "session_conditions",
    "regime_requirements",
    "indicators",
    "entry_rules",
    "exit_rules",
    "stop_loss",
    "take_profit",
    "trailing_stop",
    "breakeven_rules",
    "max_holding_duration",
    "max_bars_held",
    "spread_requirements",
    "slippage_assumptions",
    "news_filter",
    "execution_constraints",
    "strategy_risk_interface",
]


def _sort_key(item: Any) -> str:
    return json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


class StrategyFingerprinter:
    """Stable fingerprints over the logical core of a strategy package."""

    def __init__(self, algorithm: str = "sha256") -> None:
        self.algorithm = algorithm

    def _canonicalize(self, obj: Any, sort_lists: bool = False) -> Any:
        """Recursively canonicalize.

        - dicts: keys always sorted; children inherit `sort_lists` unless the
          key is in ORDER_INSENSITIVE_NESTED_KEYS (then True) or an ordered
          field (then False).
        - lists: sorted ONLY when `sort_lists` is True and every element is a
          dict/str/int/float/bool (homogeneous scalars or dicts). Mixed or
          empty lists are left in order.
        """
        if isinstance(obj, dict):
            out: Dict[str, Any] = {}
            for k in sorted(obj.keys()):
                if k in ORDER_SENSITIVE_FIELDS:
                    child_sort = False
                elif k in ORDER_INSENSITIVE_NESTED_KEYS or k in ORDER_INSENSITIVE_FIELDS:
                    child_sort = True
                else:
                    child_sort = sort_lists
                out[k] = self._canonicalize(obj[k], child_sort)
            return out
        if isinstance(obj, list):
            items = [self._canonicalize(x, sort_lists) for x in obj]
            if (
                sort_lists
                and items
                and all(isinstance(x, (dict, str, int, float, bool)) for x in items)
            ):
                return sorted(items, key=_sort_key)
            return items
        return obj

    def extract_core(self, package: Dict[str, Any]) -> Dict[str, Any]:
        core = {}
        for field in CORE_FIELDS:
            if field in package:
                sort_lists = field in ORDER_INSENSITIVE_FIELDS
                core[field] = self._canonicalize(package[field], sort_lists=sort_lists)
        return core

    def fingerprint(self, package: Dict[str, Any]) -> str:
        core = self.extract_core(package)
        payload = json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        h = hashlib.new(self.algorithm)
        h.update(payload.encode("utf-8"))
        return h.hexdigest()

    def short_fingerprint(self, package: Dict[str, Any], length: int = 16) -> str:
        return self.fingerprint(package)[:length]

    def logic_components(self, package: Dict[str, Any]) -> List[str]:
        return [f for f in CORE_FIELDS if package.get(f) is not None]
