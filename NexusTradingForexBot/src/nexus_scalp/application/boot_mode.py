"""Safe-default boot execution-mode resolution (D-O4, owner order 2026-12-25).

Owner order: "The shipped or generated runtime configuration must never
default to LIVE... A persisted LIVE setting must not silently activate
execution. Restart and recovery must preserve safe defaults."

ONE pure decision function used by BOTH boot paths (the primary launcher
``NexusTradingForexBot.py`` and ``LiveEngine.__init__``):

* An EXPLICIT operator mode (CLI ``--mode`` / dashboard set for THIS boot)
  is the highest authority — unchanged BUG-148 contract. LIVE reached this
  way still passes through the existing confirmation ceremonies in
  ``cli/engine_boot.py`` (typer.confirm / ``--yes`` for ``--json``).
* A PERSISTED ``execution.mode`` row (settings DB) is honored for the safe
  modes (PAPER / SHADOW) — the dashboard "UI is source of control" contract.
* A PERSISTED ``LIVE`` row is NEVER honored at boot: restarting the
  process must not silently re-arm real-money execution (the launcher's old
  "the UI save IS the confirmation" shortcut is REVOKED by this order).
  The boot fails closed to the configuration default (PAPER on every
  shipped/generated profile) and the refusal is recorded loudly. To trade
  LIVE the operator must explicitly request it for THIS boot.
* With no explicit mode and no persisted row, the configuration default
  applies — and every shipped/generated default is PAPER (D-O4 template
  repair), so a clean installation, a missing settings database, a
  corrupted settings database and configuration recovery all boot PAPER.
"""

from __future__ import annotations

from dataclasses import dataclass

from nexus_scalp.domain.enums import ExecutionMode


@dataclass(frozen=True)
class BootModeDecision:
    mode: ExecutionMode
    origin: str
    persisted_live_refused: bool = False
    detail: str = ""


def resolve_boot_execution_mode(
    *,
    explicit_override: ExecutionMode | None,
    config_mode: ExecutionMode,
    persisted_value: str | None,
) -> BootModeDecision:
    """Pure boot-mode decision (see module docstring for the contract)."""
    if explicit_override is not None:
        return BootModeDecision(explicit_override, "explicit operator override")

    persisted = str(persisted_value or "").strip().upper()
    valid = {m.value for m in ExecutionMode}
    if persisted in valid:
        if persisted == ExecutionMode.LIVE.value:
            return BootModeDecision(
                config_mode,
                "persisted LIVE refused (fail closed to configuration default)",
                persisted_live_refused=True,
                detail=(
                    "settings DB held execution.mode=LIVE; a persisted LIVE "
                    "setting never silently activates execution (D-O4). "
                    "Restarted in "
                    f"{config_mode.value}; request LIVE explicitly for this "
                    "boot to trade live."
                ),
            )
        return BootModeDecision(ExecutionMode(persisted), "persisted settings DB")

    return BootModeDecision(config_mode, "configuration default")
