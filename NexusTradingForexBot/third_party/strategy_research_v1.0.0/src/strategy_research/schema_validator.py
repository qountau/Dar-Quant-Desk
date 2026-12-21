"""Strict JSON Schema validation for strategy packages."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import jsonschema
    from jsonschema import Draft202012Validator
    from jsonschema.exceptions import ValidationError
except ImportError:  # pragma: no cover
    raise ImportError(
        "jsonschema is required. Install with: pip install jsonschema>=4.0.0"
    )


class SchemaValidator:
    """Validates strategy packages against the strict 1.0.0 schema."""

    def __init__(self, schema_path: Optional[Path | str] = None):
        if schema_path is None:
            # Default relative to package
            base = Path(__file__).resolve().parents[2]
            schema_path = base / "schemas" / "strategy_package.schema.json"
        self.schema_path = Path(schema_path)
        if not self.schema_path.exists():
            raise FileNotFoundError(f"Schema not found: {self.schema_path}")

        with open(self.schema_path, "r", encoding="utf-8") as f:
            self.schema = json.load(f)

        self.validator = Draft202012Validator(self.schema)

    def validate(self, package: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validate a strategy package.

        Returns:
            (is_valid, list_of_error_messages)
        """
        errors: List[str] = []
        for error in sorted(self.validator.iter_errors(package), key=lambda e: e.path):
            path = ".".join(str(p) for p in error.absolute_path) or "(root)"
            errors.append(f"{path}: {error.message}")
        return (len(errors) == 0, errors)

    def validate_file(self, file_path: Path | str) -> Tuple[bool, List[str], Optional[Dict]]:
        """Load JSON from file and validate. Returns (valid, errors, package_or_None)."""
        path = Path(file_path)
        try:
            with open(path, "r", encoding="utf-8") as f:
                package = json.load(f)
        except json.JSONDecodeError as e:
            return False, [f"Invalid JSON: {e}"], None
        except OSError as e:
            return False, [f"File error: {e}"], None

        is_valid, errors = self.validate(package)
        return is_valid, errors, package if is_valid else package

    def is_valid(self, package: Dict[str, Any]) -> bool:
        return self.validate(package)[0]
