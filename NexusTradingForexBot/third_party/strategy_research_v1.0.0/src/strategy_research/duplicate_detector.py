"""Exact and near-duplicate detection using fingerprints and structured logic comparison."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from .fingerprint import StrategyFingerprinter


@dataclass
class DuplicateResult:
    is_exact_duplicate: bool
    is_near_duplicate: bool
    matched_strategy_id: Optional[str]
    matched_version: Optional[str]
    matched_fingerprint: Optional[str]
    similarity_score: float
    reason: str


class DuplicateDetector:
    """
    Detects exact duplicates (identical fingerprint) and near-duplicates
    (high structural similarity of rules and parameters).
    """

    def __init__(
        self,
        fingerprinter: Optional[StrategyFingerprinter] = None,
        near_duplicate_threshold: float = 0.85,
    ):
        self.fingerprinter = fingerprinter or StrategyFingerprinter()
        self.near_duplicate_threshold = near_duplicate_threshold

    def _jaccard_similarity(self, a: set, b: set) -> float:
        if not a and not b:
            return 1.0
        if not a or not b:
            return 0.0
        return len(a & b) / len(a | b)

    def _rule_signature(self, rules: List[Dict]) -> set:
        """Create a set of simplified rule signatures for comparison."""
        sigs = set()
        for r in rules or []:
            op = r.get("operator", "")
            left = str(r.get("left", ""))[:40]
            right = str(r.get("right", ""))[:40]
            sigs.add(f"{op}|{left}|{right}")
        return sigs

    def structural_similarity(self, pkg_a: Dict[str, Any], pkg_b: Dict[str, Any]) -> float:
        """Compute a simple structural similarity score between 0 and 1."""
        scores = []

        # Family and type
        scores.append(1.0 if pkg_a.get("strategy_family") == pkg_b.get("strategy_family") else 0.0)
        scores.append(1.0 if pkg_a.get("strategy_type") == pkg_b.get("strategy_type") else 0.0)

        # Markets
        markets_a = set(pkg_a.get("market_universe", []))
        markets_b = set(pkg_b.get("market_universe", []))
        scores.append(self._jaccard_similarity(markets_a, markets_b))

        # Timeframes
        tf_a = set(pkg_a.get("timeframes", {}).get("entry", []))
        tf_b = set(pkg_b.get("timeframes", {}).get("entry", []))
        scores.append(self._jaccard_similarity(tf_a, tf_b))

        # Entry / Exit rules
        scores.append(
            self._jaccard_similarity(
                self._rule_signature(pkg_a.get("entry_rules", [])),
                self._rule_signature(pkg_b.get("entry_rules", [])),
            )
        )
        scores.append(
            self._jaccard_similarity(
                self._rule_signature(pkg_a.get("exit_rules", [])),
                self._rule_signature(pkg_b.get("exit_rules", [])),
            )
        )

        # Stop / TP type
        scores.append(
            1.0
            if (pkg_a.get("stop_loss") or {}).get("type") == (pkg_b.get("stop_loss") or {}).get("type")
            else 0.3
        )
        scores.append(
            1.0
            if (pkg_a.get("take_profit") or {}).get("type") == (pkg_b.get("take_profit") or {}).get("type")
            else 0.3
        )

        return sum(scores) / len(scores) if scores else 0.0

    def check(
        self,
        package: Dict[str, Any],
        existing_packages: List[Dict[str, Any]],
        existing_fingerprints: Optional[Dict[str, Tuple[str, str]]] = None,
    ) -> DuplicateResult:
        """
        Check a package against a list of existing packages.

        existing_fingerprints: optional dict of fingerprint -> (strategy_id, version)
        """
        fp = self.fingerprinter.fingerprint(package)

        # Exact match via fingerprint
        if existing_fingerprints and fp in existing_fingerprints:
            sid, ver = existing_fingerprints[fp]
            return DuplicateResult(
                is_exact_duplicate=True,
                is_near_duplicate=True,
                matched_strategy_id=sid,
                matched_version=ver,
                matched_fingerprint=fp,
                similarity_score=1.0,
                reason=f"Exact fingerprint match with {sid} v{ver}",
            )

        best_sim = 0.0
        best_match = None
        for other in existing_packages:
            other_fp = self.fingerprinter.fingerprint(other)
            if other_fp == fp:
                return DuplicateResult(
                    is_exact_duplicate=True,
                    is_near_duplicate=True,
                    matched_strategy_id=other.get("strategy_id"),
                    matched_version=other.get("strategy_version"),
                    matched_fingerprint=fp,
                    similarity_score=1.0,
                    reason=f"Exact fingerprint match with {other.get('strategy_id')}",
                )
            sim = self.structural_similarity(package, other)
            if sim > best_sim:
                best_sim = sim
                best_match = other

        if best_sim >= self.near_duplicate_threshold and best_match:
            return DuplicateResult(
                is_exact_duplicate=False,
                is_near_duplicate=True,
                matched_strategy_id=best_match.get("strategy_id"),
                matched_version=best_match.get("strategy_version"),
                matched_fingerprint=self.fingerprinter.fingerprint(best_match),
                similarity_score=best_sim,
                reason=f"Near-duplicate (similarity={best_sim:.3f}) of {best_match.get('strategy_id')}",
            )

        return DuplicateResult(
            is_exact_duplicate=False,
            is_near_duplicate=False,
            matched_strategy_id=None,
            matched_version=None,
            matched_fingerprint=None,
            similarity_score=best_sim,
            reason="No significant duplicate detected",
        )
