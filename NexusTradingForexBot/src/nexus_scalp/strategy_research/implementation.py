"""Implementation preparation: compile a validated v2 package into an
executable artifact, or return an explicit blocker.

This is the "research prepares the candidate" step. Undefined semantics never
compile: any rule the schema accepted but whose operand cannot be resolved to
a declared indicator/reserved series/declared level ref yields
BLOCKED_IMPLEMENTATION with the exact unresolved refs — never a guess.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .rule_semantics import INDICATOR_LINE_NAMES, RESERVED_REFS, RULE_SEMANTICS


@dataclass
class ImplementationArtifact:
    strategy_id: str
    strategy_version: str
    artifact_id: str
    compiled_logic: Dict[str, Any]
    level_refs_required: List[str] = field(default_factory=list)
    artifact_sha256: str = ""


@dataclass
class ImplementationBlocker:
    strategy_id: str
    strategy_version: str
    code: str = "BLOCKED_IMPLEMENTATION"
    reasons: List[str] = field(default_factory=list)


def _level_ref(name: str) -> bool:
    return name.islower() and name.replace("_", "").replace(".", "").isalnum()


def compile_implementation(
    package: Dict[str, Any],
) -> ImplementationArtifact | ImplementationBlocker:
    sid = package["strategy_id"]
    ver = package["strategy_version"]
    reasons: List[str] = []
    level_refs: List[str] = []

    declared = {
        (ind.get("name"), ind.get("timeframe")): ind for ind in package.get("indicators", [])
    }

    def check_operand(kind: str, rule: Dict[str, Any], side: str, val: Any) -> None:
        if not isinstance(val, str):
            return
        root = val.split(".")[0]
        head = root.split("_")[0]
        if head in INDICATOR_LINE_NAMES:
            tf = root.split("_")[-1]
            if (head, tf) not in declared:
                reasons.append(
                    f"{kind}[{rule.get('id', '?')}].{side}: indicator ref '{val}' has no declared indicator"
                )
        elif root in RESERVED_REFS:
            pass
        elif _level_ref(root):
            level_refs.append(root)
        else:
            reasons.append(
                f"{kind}[{rule.get('id', '?')}].{side}: operand '{val}' cannot be resolved"
            )

    for kind in ("entry_rules", "exit_rules"):
        for rule in package.get(kind, []):
            op = rule.get("operator")
            if op not in RULE_SEMANTICS:
                reasons.append(
                    f"{kind}[{rule.get('id', '?')}]: operator '{op}' has no defined semantics"
                )
                continue
            check_operand(kind, rule, "left", rule.get("left"))
            check_operand(kind, rule, "right", rule.get("right"))

    if reasons:
        return ImplementationBlocker(strategy_id=sid, strategy_version=ver, reasons=reasons)

    compiled = {
        "indicators": package.get("indicators", []),
        "entry_rules": package.get("entry_rules", []),
        "exit_rules": package.get("exit_rules", []),
        "stop_loss": package.get("stop_loss"),
        "take_profit": package.get("take_profit"),
        "trailing_stop": package.get("trailing_stop"),
        "breakeven_rules": package.get("breakeven_rules"),
        "execution_constraints": package.get("execution_constraints"),
        "risk_interface": package.get("strategy_risk_interface"),
        "evaluation_defaults": {"mode": "candle_close"},
    }
    payload = json.dumps(compiled, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return ImplementationArtifact(
        strategy_id=sid,
        strategy_version=ver,
        artifact_id=f"IMP-{digest[:12].upper()}",
        compiled_logic=compiled,
        level_refs_required=sorted(set(level_refs)),
        artifact_sha256=digest,
    )
