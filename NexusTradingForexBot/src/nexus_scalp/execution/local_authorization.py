"""Fail-closed local authorization boundary for broker mutations.

The authorization state is process-local and is never restored as ARMED after
restart. A local account approval and a separate live-arm confirmation are
required. AI agents and strategy code receive no arm capability.
"""

from __future__ import annotations

import hashlib
import json
import threading
from collections.abc import Callable
from typing import Any

from nexus_scalp.observability.logging import get_logger

logger = get_logger("nexus_scalp.execution.local_authorization")

_MUTATING_METHODS: dict[str, Any] = {
    "send_order": False,
    "modify_position": False,
    "close_position": False,
    "execute_market_order": 0,
    "place_pending_order": 0,
    "modify_order": False,
    "cancel_pending_order": False,
    "cancel_all_pending_orders": 0,
    "cancel_pending_orders": 0,
    "write_market_order": "WRITE_RESULT",
    "write_pending_order": "WRITE_RESULT",
}


def account_fingerprint(*, account: Any, terminal: Any) -> str | None:
    """Return a stable hash only when all account identity fields are real.

    The raw login/server/path are not returned or logged. Missing identity is
    not replaced with a guessed value; it makes live authorization impossible.
    """
    if not isinstance(account, dict) or not isinstance(terminal, dict):
        return None
    login = account.get("login")
    server = account.get("server")
    trade_mode = account.get("trade_mode")
    currency = account.get("currency")
    terminal_path = terminal.get("path")
    company = account.get("company") or terminal.get("company")
    if not isinstance(login, int) or login <= 0:
        return None
    required = (server, trade_mode, currency, terminal_path, company)
    if any(not isinstance(value, str | int) or not str(value).strip() for value in required):
        return None
    canonical = {
        "login": login,
        "server": str(server).strip().casefold(),
        "trade_mode": int(trade_mode),
        "currency": str(currency).strip().upper(),
        "terminal_path": str(terminal_path).strip().replace("/", "\\").casefold(),
        "company": str(company).strip().casefold(),
    }
    return hashlib.sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


class AuthorizationUnavailableError(RuntimeError):
    """Local execution authorization is not enabled for this profile (-> 503)."""


class IllegalStateError(RuntimeError):
    """Operation illegal in current engine state, e.g. mode is not LIVE (-> 409)."""


class ConfirmationMismatchError(PermissionError):
    """Typed confirmation phrase did not match exactly (-> 422)."""


class LiveExecutionAuthorization:
    """Process-local two-step account approval + live arming state machine."""

    APPROVE_ACCOUNT_PHRASE = "APPROVE DAR QUANT ACCOUNT"
    # owner-specified exact phrase (2026-12-21 mode-switch task); the gate is
    # the exact typed match — the phrase is never accepted from JS silently.
    ARM_LIVE_PHRASE = "ARM LIVE"

    def __init__(self, *, mandate_digest: str) -> None:
        digest = str(mandate_digest or "").strip().lower()
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("a valid SHA-256 mandate digest is required")
        self.mandate_digest = digest
        self._lock = threading.RLock()
        self._observed_fingerprint: str | None = None
        self._approved_fingerprint: str | None = None
        self._armed_fingerprint: str | None = None
        self._armed = False
        self._disarm_reason = "process_start_disarmed"

    @property
    def is_armed(self) -> bool:
        with self._lock:
            return self._armed and self._armed_fingerprint is not None

    def is_account_approved(self, fingerprint: str) -> bool:
        """True only for the currently observed, locally approved identity."""
        with self._lock:
            return bool(
                fingerprint
                and fingerprint == self._observed_fingerprint
                and fingerprint == self._approved_fingerprint
            )

    @property
    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "state": "LIVE_ARMED" if self._armed else "READ_ONLY",
                "account_approved": self._approved_fingerprint is not None,
                "account_observed": self._observed_fingerprint is not None,
                "disarm_reason": self._disarm_reason,
                "armed_on_start": False,
            }

    def observe_account(self, fingerprint: str | None) -> None:
        """Observe account identity; unknown/change immediately disarms."""
        with self._lock:
            if not fingerprint:
                self._disarm_locked("account_identity_unavailable", clear_approval=True)
                self._observed_fingerprint = None
                return
            if self._observed_fingerprint is not None and fingerprint != self._observed_fingerprint:
                self._disarm_locked("account_identity_changed", clear_approval=True)
            self._observed_fingerprint = fingerprint
            if self._approved_fingerprint and fingerprint != self._approved_fingerprint:
                self._disarm_locked("account_does_not_match_approval", clear_approval=True)

    def approve_account(self, *, fingerprint: str, confirmation: str) -> None:
        """Approve only the currently observed account after local confirmation."""
        with self._lock:
            if not fingerprint or fingerprint != self._observed_fingerprint:
                raise PermissionError("account fingerprint is not the currently observed identity")
            if confirmation != self.APPROVE_ACCOUNT_PHRASE:
                raise ConfirmationMismatchError("local account approval confirmation did not match")
            self._approved_fingerprint = fingerprint
            self._disarm_locked("account_approved_live_still_disarmed")

    def arm_live(
        self,
        *,
        fingerprint: str,
        mandate_digest: str,
        confirmation: str,
    ) -> None:
        """Arm only the approved account and exact approved mandate in memory."""
        with self._lock:
            if fingerprint != self._observed_fingerprint:
                raise PermissionError("account identity is not current")
            if fingerprint != self._approved_fingerprint:
                raise PermissionError("account identity has not been locally approved")
            if str(mandate_digest).strip().lower() != self.mandate_digest:
                raise PermissionError("mandate digest does not match the configured mandate")
            if confirmation != self.ARM_LIVE_PHRASE:
                raise ConfirmationMismatchError("live-arm confirmation did not match")
            self._armed_fingerprint = fingerprint
            self._armed = True
            self._disarm_reason = ""

    def disarm(self, reason: str = "operator_disarmed") -> None:
        with self._lock:
            self._disarm_locked(reason)

    def allows_live_execution(self, *, fingerprint: str | None, mode: str) -> bool:
        """Return true only for explicitly armed LIVE mode on the approved account."""
        with self._lock:
            if not fingerprint or fingerprint != self._observed_fingerprint:
                self._disarm_locked("account_identity_unavailable_or_changed", clear_approval=True)
                return False
            allowed = (
                str(mode).strip().upper() == "LIVE"
                and self._armed
                and fingerprint == self._approved_fingerprint
                and fingerprint == self._armed_fingerprint
            )
            if self._armed and not allowed:
                self._disarm_locked("authorization_context_mismatch")
            return allowed

    def _disarm_locked(self, reason: str, *, clear_approval: bool = False) -> None:
        self._armed = False
        self._armed_fingerprint = None
        self._disarm_reason = reason
        if clear_approval:
            self._approved_fingerprint = None


def build_local_authorization_adapter(
    inner: Any,
    *,
    required: bool,
    mandate_digest: str,
    identity_provider: Callable[[], str | None],
    mode_provider: Callable[[], str],
) -> tuple[Any, LiveExecutionAuthorization | None]:
    """Compose the gate only for profiles that explicitly require it.

    PAPER adapters retain their existing identity/behavior; a real account
    adapter receives the disarmed authorization boundary.
    """
    if not required or str(getattr(inner, "current_account_source", "LIVE")).upper() == "PAPER":
        return inner, None
    authorization = LiveExecutionAuthorization(mandate_digest=mandate_digest)
    return (
        LocalAuthorizationAdapter(
            inner,
            authorization,
            identity_provider=identity_provider,
            mode_provider=mode_provider,
        ),
        authorization,
    )


class LocalAuthorizationAdapter:
    """Transparent read adapter that gates every broker mutation.

    Paper simulation mutations remain available only when both the wrapped
    adapter provenance is PAPER and runtime mode is PAPER/REPLAY/BACKTEST.
    Real-account writes require the explicit in-memory LIVE authorization.
    """

    def __init__(
        self,
        inner: Any,
        authorization: LiveExecutionAuthorization,
        *,
        identity_provider: Callable[[], str | None],
        mode_provider: Callable[[], str],
    ) -> None:
        self._inner = inner
        self._authorization = authorization
        self._identity_provider = identity_provider
        self._mode_provider = mode_provider

    def __getattr__(self, name: str) -> Any:
        value = getattr(self._inner, name)
        if name not in _MUTATING_METHODS or not callable(value):
            return value

        def guarded(*args: Any, **kwargs: Any) -> Any:
            mode = str(self._mode_provider() or "").strip().upper()
            provenance = str(
                getattr(self._inner, "current_account_source", "LIVE") or "LIVE"
            ).upper()
            if provenance == "PAPER" and mode in {"PAPER", "REPLAY", "BACKTEST"}:
                return value(*args, **kwargs)
            try:
                fingerprint = self._identity_provider()
            except Exception:
                fingerprint = None
            self._authorization.observe_account(fingerprint)
            if self._authorization.allows_live_execution(fingerprint=fingerprint, mode=mode):
                return value(*args, **kwargs)
            logger.warning(
                "[EXECUTION_AUTH] event=BROKER_MUTATION_BLOCKED method=%s mode=%s provenance=%s",
                name,
                mode or "UNKNOWN",
                provenance,
            )
            fallback = _MUTATING_METHODS[name]
            if fallback == "WRITE_RESULT":
                from nexus_scalp.execution.order_write import rejected

                return rejected(detail="local live execution authorization is not armed")
            return fallback

        return guarded


__all__ = [
    "LiveExecutionAuthorization",
    "LocalAuthorizationAdapter",
    "account_fingerprint",
    "build_local_authorization_adapter",
]
