"""Exact and near-duplicate detection with params-aware rule signatures.

Fixes D5: v1.0.0 rule signatures dropped rule `params` and compared SL/TP by
type only. Here signatures include canonicalized params and structural
similarity weighs SL/TP/trailing/breakeven parameter VALUES.
"""

from __future__ import annotations

import json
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
    """Exact duplicates via fingerprint; near-duplicates via structural similarity."""

    def __init__(
        self,
        fingerprinter: Optional[StrategyFingerprinter] = None,
        near_duplicate_threshold: float = 0.85,
    ) -> None:
        self.fingerprinter = fingerprinter or StrategyFingerprinter()
        self.near_duplicate_threshold = near_duplicate_threshold

    def _jaccard(self, a: set, b: set) -> float:
        if not a and not b:
            return 1.0
        if not a or not b:
            return 0.0
        return len(a & b) / len(a | b)

    def _rule_signature(self, rules: List[Dict]) -> set:
        """Signature set including operator AND canonicalized params (D5)."""
        sigs = set()
        for r in rules or []:
            op = r.get("operator", "")
            left = str(r.get("left", ""))[:64]
            right = str(r.get("right", ""))[:64]
            params = json.dumps(r.get("params") or {}, sort_keys=True, separators=(",", ":"))
            sigs.add(f"{op}|{left}|{right}|{params}")
        return sigs

    @staticmethod
    def _level_block_signature(block: Any) -> Tuple:
        """Type + value signature of a SL/TP/trailing/breakeven block (D5)."""
        if not isinstance(block, dict):
            return (str(block),)
        return (
            block.get("type"),
            block.get("value"),
            block.get("risk_reward_ratio"),
            block.get("activation_rr"),
            block.get("trail_value"),
            block.get("trail_type"),
            block.get("offset_pips"),
            block.get("atr_period"),
            block.get("structure_lookback"),
            block.get("enabled"),
        )

    def structural_similarity(self, a: Dict[str, Any], b: Dict[str, Any]) -> float:
        scores: List[float] = []
        scores.append(1.0 if a.get("strategy_family") == b.get("strategy_family") else 0.0)
        scores.append(1.0 if a.get("strategy_type") == b.get("strategy_type") else 0.0)

        scores.append(
            self._jaccard(set(a.get("market_universe", [])), set(b.get("market_universe", [])))
        )
        scores.append(
            self._jaccard(
                set((a.get("timeframes") or {}).get("entry", [])),
                set((b.get("timeframes") or {}).get("entry", [])),
            )
        )
        scores.append(
            self._jaccard(
                self._rule_signature(a.get("entry_rules", [])),
                self._rule_signature(b.get("entry_rules", [])),
            )
        )
        scores.append(
            self._jaccard(
                self._rule_signature(a.get("exit_rules", [])),
                self._rule_signature(b.get("exit_rules", [])),
            )
        )

        for key in ("stop_loss", "take_profit", "trailing_stop", "breakeven_rules"):
            sa = self._level_block_signature(a.get(key))
            sb = self._level_block_signature(b.get(key))
            scores.append(1.0 if sa == sb else 0.3)

        return sum(scores) / len(scores) if scores else 0.0

    def check(
        self,
        package: Dict[str, Any],
        existing_packages: List[Dict[str, Any]],
        existing_fingerprints: Optional[Dict[str, Tuple[str, str]]] = None,
    ) -> DuplicateResult:
        fp = self.fingerprinter.fingerprint(package)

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
                reason=(
                    f"Near-duplicate (similarity={best_sim:.3f}) of "
                    f"{best_match.get('strategy_id')}"
                ),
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
