"""s01 -- MT5 terminal connectivity verifier (attach to running session)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from commissioning.common import StageResult, redact_path


def run(ctx: dict[str, Any]) -> StageResult:
    res = StageResult(
        stage="s01_connectivity",
        title="MT5 terminal connectivity (attach to the running, logged-in session)",
        provenance=str(ctx["provenance"]),
        started_utc=datetime.now(UTC).isoformat(),
    )
    adapter = ctx["adapter"]
    try:
        connected = adapter.connect()
        res.details["connect_returned"] = bool(connected)
        if not connected:
            res.status = "FAIL"
            res.errors.append(
                "mt5.initialize() failed -- is the MT5 terminal running and "
                "logged into your DEMO account? See TROUBLESHOOTING.md"
            )
            res.details["diagnostics"] = _safe(adapter.diagnostics_summary())
            return _finish(res)
        res.details["is_connected"] = bool(adapter.is_connected())
        term = adapter.get_terminal_state()
        # sanitize: path may contain the Windows user name; account number redacted
        safe_term = dict(term) if isinstance(term, dict) else {"raw": str(term)}
        if "path" in safe_term:
            safe_term["path"] = redact_path(safe_term["path"])
        if "data_path" in safe_term:
            safe_term["data_path"] = redact_path(safe_term["data_path"])
        if "account" in safe_term:
            from commissioning.common import redact_login

            safe_term["account"] = redact_login(safe_term["account"])
        res.details["terminal_state"] = safe_term
        res.details["diagnostics"] = _safe(adapter.diagnostics_summary())
        res.details["connection_state"] = _safe(adapter.connection_state())
        res.status = "PASS" if res.details["is_connected"] and safe_term.get("available") else "FAIL"
        if res.status == "FAIL":
            res.errors.append("terminal state unavailable after connect")
        if not safe_term.get("trade_allowed", False):
            res.warnings.append(
                "terminal reports trade_allowed=False (fine for READ-ONLY "
                "commissioning; note for later stages)"
            )
    except Exception as exc:
        res.errors.append(f"connectivity check crashed: {exc}")
        res.status = "FAIL"
    return _finish(res)


def _safe(obj: Any) -> Any:
    try:
        if hasattr(obj, "to_dict"):
            return obj.to_dict()
        return dict(obj) if not isinstance(obj, dict) else obj
    except Exception:
        return str(obj)


def _finish(res: StageResult) -> StageResult:
    res.finished_utc = datetime.now(UTC).isoformat()
    return res
