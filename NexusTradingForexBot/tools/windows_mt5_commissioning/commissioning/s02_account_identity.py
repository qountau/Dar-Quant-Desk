"""s02 -- read-only account and broker identity verifier (redacted).

Owner order: "Before reading account details, verify the terminal and account
identity. Redact sensitive identifiers from exported reports."

Order of operations (as ordered):
1. Verify the TERMINAL identity first (terminal_state + connection).
2. Compute the production 64-hex account fingerprint
   (execution/local_authorization.account_fingerprint -- the exact production
   seam) from the observed identity, then export ONLY redacted fields plus the
   fingerprint hash. The raw login/server are never written to evidence.
3. trade_mode is reported in the clear (0=DEMO, 1=CONTEST, 2=REAL) so the
   owner can confirm the DEMO session is in use. If trade_mode reports REAL,
   the stage FAILS loudly: commissioning must run on the DEMO account.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from commissioning.common import (
    StageResult,
    ensure_import_path,
    redact_login,
    redact_server,
)

_TRADE_MODES = {0: "DEMO", 1: "CONTEST", 2: "REAL"}


def run(ctx: dict[str, Any]) -> StageResult:
    res = StageResult(
        stage="s02_account_identity",
        title="Read-only account and broker identity (redacted export)",
        provenance=str(ctx["provenance"]),
        started_utc=datetime.now(UTC).isoformat(),
    )
    adapter = ctx["adapter"]
    try:
        ensure_import_path()
        from nexus_scalp.execution.local_authorization import account_fingerprint

        # 1. terminal identity FIRST
        term = adapter.get_terminal_state()
        if not isinstance(term, dict) or not term.get("available"):
            res.status = "FAIL"
            res.errors.append("terminal identity unavailable -- run s01 first")
            res.details["terminal_state"] = term if isinstance(term, dict) else str(term)
            res.finished_utc = datetime.now(UTC).isoformat()
            return res
        res.details["terminal_identity_verified"] = True
        res.details["terminal_name"] = term.get("name")
        res.details["terminal_company"] = term.get("company")

        # 2. observed account snapshot -> production fingerprint -> redacted export
        snap = adapter.get_account_snapshot()
        snap_d = {
            f: getattr(snap, f, None)
            for f in (
                "available", "login", "server", "company", "currency",
                "trade_mode", "leverage", "balance", "equity", "margin",
                "margin_free", "trade_allowed",
            )
        }
        if not snap_d.get("available"):
            res.status = "FAIL"
            res.errors.append(
                "account snapshot unavailable: "
                f"{getattr(snap, 'error_state', 'unknown')}"
            )
            res.finished_utc = datetime.now(UTC).isoformat()
            return res

        fingerprint = account_fingerprint(
            account={
                "login": snap_d.get("login"),
                "server": snap_d.get("server"),
                "trade_mode": snap_d.get("trade_mode"),
                "currency": snap_d.get("currency"),
                "company": snap_d.get("company"),
            },
            terminal={"path": term.get("path"), "company": term.get("company")},
        )
        res.details["account_fingerprint_sha256_64hex"] = fingerprint
        res.details["fingerprint_note"] = (
            "production seam execution.local_authorization.account_fingerprint; "
            "raw login/server are NEVER exported"
        )
        res.details["account_redacted"] = {
            "login": redact_login(snap_d.get("login")),
            "server": redact_server(snap_d.get("server")),
            "company": snap_d.get("company"),
            "currency": snap_d.get("currency"),
            "trade_mode": _TRADE_MODES.get(snap_d.get("trade_mode"), snap_d.get("trade_mode")),
            "leverage": snap_d.get("leverage"),
            "balance": snap_d.get("balance"),
            "equity": snap_d.get("equity"),
            "trade_allowed": snap_d.get("trade_allowed"),
        }

        # 3. DEMO-account requirement
        if snap_d.get("trade_mode") == 2:
            res.status = "FAIL"
            res.errors.append(
                "CONNECTED ACCOUNT IS A REAL-MONEY ACCOUNT (trade_mode=2). "
                "Commissioning MUST run on the DEMO account. Disconnect and "
                "log the terminal into the DEMO account, then re-run."
            )
        elif snap_d.get("trade_mode") == 0:
            res.status = "PASS"
            res.details["demo_account_confirmed"] = True
        else:
            res.status = "PASS"
            res.warnings.append(
                f"account trade_mode={_TRADE_MODES.get(snap_d.get('trade_mode'))} "
                f"(not DEMO, not REAL) -- verify this is intended"
            )
        if fingerprint is None:
            res.warnings.append(
                "production account fingerprint could not be formed (missing "
                "identity fields) -- live authorization would be impossible, "
                "which is the fail-closed production behavior"
            )
    except Exception as exc:
        res.errors.append(f"account identity check crashed: {exc}")
        res.status = "FAIL"
    res.finished_utc = datetime.now(UTC).isoformat()
    return res
