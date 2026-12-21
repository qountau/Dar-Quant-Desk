"""Execution mode & LIVE arming — the owner-controlled switch (mandate-gated).

Modes: PAPER -> MT5_DEMO -> LIVE. The switch is real but safety-structured
exactly as configs/dar_quant_desk_mandate.yaml requires:

  * local dashboard approval (the authenticated POST IS the approval record)
  * account fingerprint approval + auto-disarm on account change
  * typed confirmation phrase for LIVE ("ARM LIVE")
  * runtime flag `live_arming_enabled` (configs/dar_quant_desk_runtime.yaml)
    or explicit env NEXUS_ALLOW_LIVE=1 must be owner-set BEFORE LIVE arms
  * every transition writes an immutable audit event

Default is always PAPER. Nothing here arms itself.
"""

from __future__ import annotations

import hashlib
import os
from typing import Any

from nexus_scalp.agents.contracts import ErrorCodes, now_iso

MODES = ("PAPER", "MT5_DEMO", "LIVE")
CONFIRM_PHRASE = "ARM LIVE"
_STATE_KEY = "execution_mode"


def account_fingerprint(account: dict[str, Any]) -> str | None:
    login = account.get("login") or account.get("account_id")
    server = account.get("server") or account.get("trade_server") or ""
    if login is None:
        return None
    return hashlib.sha256(f"{login}:{server}".encode()).hexdigest()[:12]


def _runtime_live_flag() -> bool:
    if os.environ.get("NEXUS_ALLOW_LIVE", "").strip() in ("1", "true", "yes"):
        return True
    try:
        from pathlib import Path

        import yaml

        p = Path("configs/dar_quant_desk_runtime.yaml")
        if p.exists():
            doc = yaml.safe_load(p.read_text(encoding="utf-8")) or {}

            def walk(d):
                if isinstance(d, dict):
                    for k, v in d.items():
                        if k == "live_arming_enabled" and isinstance(v, bool):
                            return v
                        r = walk(v)
                        if r is not None:
                            return r
                return None

            return bool(walk(doc))
    except Exception:
        pass
    return False


def get_state(store) -> dict[str, Any]:
    return store.get_state(
        "system",
        _STATE_KEY,
        {
            "mode": "PAPER",
            "armed_by": None,
            "armed_at": None,
            "fingerprint": None,
            "fingerprint_approved": False,
        },
    )


def describe(store, gateway) -> dict[str, Any]:
    """Mode + the full gate checklist the dashboard renders."""
    st = get_state(store)
    gw = gateway.status
    acct = gateway.account_snapshot() or {}
    fp = account_fingerprint(acct)
    fp_ok = bool(st.get("fingerprint_approved")) and fp == st.get("fingerprint")
    account_type = (
        "demo"
        if str(acct.get("trade_mode", "")).lower() in ("demo", "0")
        else str(acct.get("trade_mode", "unknown"))
    )
    checks = {
        "gateway_connected": gw.connected,
        "gateway_source": gw.source,
        "account_type": account_type,
        "account_fingerprint": fp,
        "fingerprint_approved": fp_ok,
        "runtime_live_flag": _runtime_live_flag(),
        "confirm_phrase_required": CONFIRM_PHRASE,
    }
    return {
        "mode": st.get("mode", "PAPER"),
        "armed_at": st.get("armed_at"),
        "checks": checks,
        "available_modes": list(MODES),
        "live_arming_enabled": st.get("mode") == "LIVE" and fp_ok,
    }


def set_mode(
    store,
    gateway,
    monitor,
    mode: str,
    confirm_phrase: str | None = None,
    approve_fingerprint: bool = False,
    actor: str = "owner",
) -> dict[str, Any]:
    from nexus_scalp.agents.contracts import envelope, error_envelope

    if mode not in MODES:
        return error_envelope(ErrorCodes.VALIDATION_ERROR, f"mode must be one of {MODES}")
    st = get_state(store)
    gw = gateway.status
    acct = gateway.account_snapshot() or {}
    fp = account_fingerprint(acct)

    def save(new_mode: str, extra: dict | None = None):
        st.update({"mode": new_mode, "armed_by": actor, "armed_at": now_iso()})
        if extra:
            st.update(extra)
        store.set_state("system", _STATE_KEY, st)
        store.event(
            "execution_mode", "set_mode", "PASS", f"mode={new_mode} actor={actor}", {"state": st}
        )
        monitor.alert("INFO", f"execution mode -> {new_mode} (by {actor})")
        return envelope(describe(store, gateway), source="DB_RECORDED")

    if mode == "PAPER":
        return save("PAPER")

    # MT5_DEMO / LIVE need a live terminal
    if not gw.connected or gw.mode != "MT5":
        return error_envelope(
            ErrorCodes.MT5_NOT_CONNECTED,
            f"{mode} requires a connected MT5 terminal (not paper): {gw.detail}",
        )

    # account fingerprint approval (disarm-on-change happens implicitly)
    if approve_fingerprint and fp:
        st["fingerprint"] = fp
        st["fingerprint_approved"] = True
    fp_ok = bool(st.get("fingerprint_approved")) and fp == st.get("fingerprint")
    if not fp_ok:
        return envelope(
            {
                **describe(store, gateway),
                "action_required": {
                    "approve_fingerprint": True,
                    "fingerprint": fp,
                    "note": "re-send with approve_fingerprint=true to bind "
                    "this account fingerprint",
                },
            },
            source="DB_RECORDED",
            extra={
                "ok": False,
                "error": "FINGERPRINT_NOT_APPROVED",
                "detail": "account fingerprint not yet approved",
            },
        )

    if mode == "MT5_DEMO":
        return save("MT5_DEMO")

    # LIVE: typed confirmation + runtime flag (owner-set)
    if (confirm_phrase or "").strip() != CONFIRM_PHRASE:
        return error_envelope(
            ErrorCodes.VALIDATION_ERROR, f"LIVE requires confirm_phrase exactly '{CONFIRM_PHRASE}'"
        )
    if not _runtime_live_flag():
        return error_envelope(
            "LIVE_NOT_AUTHORIZED",
            "runtime flag live_arming_enabled is false — the OWNER must set "
            "live_arming_enabled: true in configs/dar_quant_desk_runtime.yaml "
            "(or NEXUS_ALLOW_LIVE=1) on their machine before LIVE can arm",
        )
    return save("LIVE", {"fingerprint": fp, "fingerprint_approved": True})
