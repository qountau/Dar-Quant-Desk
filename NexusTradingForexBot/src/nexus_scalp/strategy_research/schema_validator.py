"""Strict schema + semantic validation for strategy packages (v2 aware).

Fixes D11/D8: rejects unknown operators/indicators (schema enums), undefined
rule semantics (required rule fields), off-universe instruments (runtime
config universe), and any performance metrics inside research packages (data
integrity rule). v1 packages are migrated EXPLICITLY first; the migration
record travels with the package.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from jsonschema import Draft202012Validator

from .rule_semantics import (
    INDICATOR_LINE_NAMES,
    REQUIRED_PARAMS,
    RESERVED_REFS,
    UNARY_OPS,
)
from .schema_v2 import (
    SCHEMA_VERSION_V1,
    SCHEMA_VERSION_V2,
    build_schema,
    migrate_v1_to_v2,
)

# Data-integrity rule: research packages must never carry performance claims.
_FORBIDDEN_METRIC_KEYS = {
    "profit",
    "profit_factor",
    "sharpe",
    "sortino",
    "win_rate",
    "expectancy",
    "returns",
    "equity_curve",
    "drawdown_pct",
    "backtest_results",
    "performance",
    "cagr",
}


class SchemaValidator:
    """Validates packages against schema v2 + semantic rules."""

    def __init__(
        self,
        schema_path: Optional[Path | str] = None,
        allowed_universe: Optional[List[str]] = None,
    ) -> None:
        if schema_path is not None:
            with open(schema_path, "r", encoding="utf-8") as f:
                self.schema = json.load(f)
        else:
            self.schema = build_schema()
        self.validator = Draft202012Validator(self.schema)
        self.allowed_universe = set(allowed_universe) if allowed_universe else None

    # ---- semantic checks beyond JSON Schema ----

    def _semantic_errors(self, package: Dict[str, Any]) -> List[str]:
        errors: List[str] = []

        # No performance metrics in research packages (data integrity).
        for key in _FORBIDDEN_METRIC_KEYS:
            if key in package:
                errors.append(
                    f"(root): performance metric field '{key}' is forbidden in research packages"
                )

        # Universe gate (D8): instruments must be in the approved universe.
        if self.allowed_universe is not None:
            for sym in package.get("market_universe", []):
                if sym not in self.allowed_universe:
                    errors.append(
                        f"market_universe: instrument '{sym}' is not in the approved universe"
                    )

        # Rule semantics: operators must carry their required params, unary
        # ops must not carry a right operand, and every indicator-line ref
        # (e.g. EMA_8_M5, BBANDS_lower_M5) must reference a DECLARED indicator
        # (name + timeframe present in `indicators`). Lowercase snake_case refs
        # are strategy-defined level refs (resolved at implementation time).
        declared = {
            (ind.get("name"), ind.get("timeframe"))
            for ind in package.get("indicators", [])
        }
        for kind in ("entry_rules", "exit_rules"):
            for rule in package.get(kind, []):
                rid = rule.get("id", "?")
                op = rule.get("operator")
                params = rule.get("params") or {}
                for need in REQUIRED_PARAMS.get(op, ()):
                    if need not in params:
                        errors.append(
                            f"{kind}[{rid}]: operator '{op}' requires params.{need} "
                            f"(undefined semantics otherwise)"
                        )
                if op in UNARY_OPS and rule.get("right") is not None:
                    errors.append(
                        f"{kind}[{rid}]: unary operator '{op}' must not carry a right operand"
                    )
                for side in ("left", "right"):
                    val = rule.get(side)
                    if not isinstance(val, str):
                        continue
                    root = val.split(".")[0]
                    indicator_line = root.split("_")[0] if "_" in root else ""
                    if indicator_line in INDICATOR_LINE_NAMES:
                        # e.g. EMA_8_M5 -> (EMA, M5); BBANDS_lower_M5 -> (BBANDS, M5)
                        parts = root.split("_")
                        tf = parts[-1]
                        if (indicator_line, tf) not in declared:
                            errors.append(
                                f"{kind}[{rid}].{side}: indicator ref '{val}' does not "
                                f"match any declared indicator (name+timeframe)"
                            )
                    elif root in RESERVED_REFS:
                        pass
                    elif root.replace(".", "_").replace("-", "_").islower():
                        pass  # strategy-defined level ref (identifier, deterministic)
                    else:
                        errors.append(
                            f"{kind}[{rid}].{side}: reference '{val}' does not resolve "
                            f"to a declared indicator or known semantic source"
                        )
        return errors

    def validate(self, package: Dict[str, Any]) -> Tuple[bool, List[str]]:
        errors: List[str] = []
        for error in sorted(self.validator.iter_errors(package), key=lambda e: e.path):
            path = ".".join(str(p) for p in error.absolute_path) or "(root)"
            errors.append(f"{path}: {error.message}")
        errors.extend(self._semantic_errors(package))
        return (len(errors) == 0, errors)

    def validate_and_migrate(
        self, package: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]], bool, List[str]]:
        """Migrate v1 packages explicitly, then validate as v2.

        Returns (package_v2, migration_record_or_None, is_valid, errors).
        """
        if package.get("schema_version") == SCHEMA_VERSION_V1:
            migrated, record = migrate_v1_to_v2(package)
            ok, errors = self.validate(migrated)
            return migrated, record, ok, errors
        ok, errors = self.validate(package)
        return package, None, ok, errors

    def validate_file(
        self, file_path: Path | str
    ) -> Tuple[bool, List[str], Optional[Dict[str, Any]]]:
        path = Path(file_path)
        try:
            with open(path, "r", encoding="utf-8") as f:
                package = json.load(f)
        except json.JSONDecodeError as e:
            return False, [f"Invalid JSON: {e}"], None
        except OSError as e:
            return False, [f"File error: {e}"], None
        ok, errors = self.validate(package)
        return ok, errors, package

    def is_valid(self, package: Dict[str, Any]) -> bool:
        return self.validate(package)[0]
