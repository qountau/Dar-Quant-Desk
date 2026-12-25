"""s00 -- Python environment and dependency preflight checker."""

from __future__ import annotations

import importlib
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from commissioning.common import (
    Provenance,
    StageResult,
    assert_environment_safe,
    ensure_import_path,
    redact_path,
    repo_root,
)


def run(ctx: dict[str, Any]) -> StageResult:
    res = StageResult(
        stage="s00_preflight",
        title="Python environment and dependency preflight",
        provenance=str(ctx["provenance"]),
        started_utc=datetime.now(UTC).isoformat(),
    )
    details: dict[str, Any] = {}
    try:
        details["environment"] = assert_environment_safe()
        details["python_version"] = sys.version
        details["platform"] = sys.platform
        details["repo_root"] = redact_path(str(repo_root()))

        ensure_import_path()
        checks: dict[str, Any] = {}
        for mod in ("pydantic", "yaml", "numpy", "polars"):
            try:
                m = importlib.import_module(mod)
                checks[mod] = {"available": True, "version": getattr(m, "__version__", "?")}
            except Exception as exc:
                checks[mod] = {"available": False, "error": str(exc)}
                res.errors.append(f"required dependency missing: {mod}: {exc}")

        # torch is required for model inference (optional for read-only stages)
        try:
            t = importlib.import_module("torch")
            checks["torch"] = {"available": True, "version": getattr(t, "__version__", "?")}
        except Exception as exc:
            checks["torch"] = {"available": False, "error": str(exc)}
            res.warnings.append(
                "torch not importable -- model inference stages will report "
                "MODEL_UNAVAILABLE honestly (install with: pip install torch)"
            )

        if sys.platform == "win32":
            try:
                m = importlib.import_module("MetaTrader5")
                checks["MetaTrader5"] = {"available": True, "version": getattr(m, "__version__", "?")}
            except Exception as exc:
                checks["MetaTrader5"] = {"available": False, "error": str(exc)}
                res.errors.append(
                    "MetaTrader5 package missing on Windows -- install with: "
                    "pip install MetaTrader5"
                )
        else:
            checks["MetaTrader5"] = {
                "available": False,
                "note": "not applicable on this platform (Windows-only package)",
            }
            res.warnings.append(
                "Non-Windows platform: authentic MT5 stages are unavailable here; "
                "selftest uses FIXTURE data and is never broker evidence."
            )
        details["dependencies"] = checks

        # production package importable
        try:
            import nexus_scalp  # noqa: F401

            details["nexus_scalp_importable"] = True
        except Exception as exc:
            details["nexus_scalp_importable"] = False
            res.errors.append(
                f"production package not importable: {exc} -- run from the repo "
                f"root or set PYTHONPATH to the repo src directory"
            )

        # config loadable + safe defaults forced
        try:
            cfg = ctx["cfg"]
            details["forced_runtime_config"] = {
                "mode": str(cfg.execution.mode),
                "live_arming_enabled": bool(cfg.execution.live_arming_enabled),
                "authorization_mandate_digest": cfg.execution.authorization_mandate_digest,
                "auto_arm": bool(cfg.execution.live.auto_arm),
                "enabled_symbols": list(cfg.execution.enabled_symbols),
                "note": "in-memory only; no configuration file was modified",
            }
        except Exception as exc:
            res.errors.append(f"production config load failed: {exc}")

        # evidence directory writable
        ev: Path = ctx["writer"].root
        probe = ev / "logs" / "write_probe.tmp"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        details["evidence_dir_writable"] = True
        details["evidence_dir"] = redact_path(str(ev))

        res.details = details
        res.status = "PASS" if not res.errors else "FAIL"
    except Exception as exc:
        res.errors.append(f"preflight crashed: {exc}")
        res.status = "FAIL"
    res.finished_utc = datetime.now(UTC).isoformat()
    return res
