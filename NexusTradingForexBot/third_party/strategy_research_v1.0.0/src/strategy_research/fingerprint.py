"""Deterministic strategy fingerprinting for exact and near-duplicate detection."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional


class StrategyFingerprinter:
    """
    Creates stable fingerprints from the logical core of a strategy package.
    Fingerprints ignore cosmetic fields (names, timestamps, research notes)
    and focus on rules, parameters, instruments, timeframes, and risk interface.
    """

    # Fields that participate in the logical fingerprint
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

    def __init__(self, algorithm: str = "sha256"):
        self.algorithm = algorithm

    def _canonicalize(self, obj: Any) -> Any:
        """Recursively sort dict keys and list elements for stability."""
        if isinstance(obj, dict):
            return {k: self._canonicalize(obj[k]) for k in sorted(obj.keys())}
        if isinstance(obj, list):
            # Sort list of dicts by their canonical JSON representation
            if obj and isinstance(obj[0], dict):
                return sorted(
                    [self._canonicalize(item) for item in obj],
                    key=lambda x: json.dumps(x, sort_keys=True, separators=(",", ":")),
                )
            return [self._canonicalize(item) for item in obj]
        return obj

    def extract_core(self, package: Dict[str, Any]) -> Dict[str, Any]:
        """Extract only the fields that define strategy logic."""
        core = {}
        for field in self.CORE_FIELDS:
            if field in package:
                core[field] = package[field]
        return self._canonicalize(core)

    def fingerprint(self, package: Dict[str, Any]) -> str:
        """Return a deterministic hex digest of the strategy logic."""
        core = self.extract_core(package)
        payload = json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        h = hashlib.new(self.algorithm)
        h.update(payload.encode("utf-8"))
        return h.hexdigest()

    def short_fingerprint(self, package: Dict[str, Any], length: int = 16) -> str:
        return self.fingerprint(package)[:length]

    def logic_components(self, package: Dict[str, Any]) -> List[str]:
        """Return a human-readable list of components used in the fingerprint."""
        components = []
        for field in self.CORE_FIELDS:
            if field in package and package[field] is not None:
                components.append(field)
        return components
