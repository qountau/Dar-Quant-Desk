# RISK-GOVERNANCE DECISION RECORD RGC-001

- Date: 2026-12-21 · Branch: `feature/live-scalping-runtime` · Status: IMPLEMENTED (pending owner live authorization)
- Subject: `MAX_TOTAL_EXPOSURE` engine-wide simultaneous-exposure invariant, 1 → 3

## Facts
- `execution/order_manager.py:95` defined `MAX_TOTAL_EXPOSURE: int = 1`
  (“at most one active position OR one pending order, engine-wide”).
- Enforced at two independent points, both reading the SAME constant:
  1. `OrderManager._is_exposure_available` (`order_manager.py:1210`) — last line
     of defence before broker dispatch.
  2. `SignalPolicy._evaluate_exposure_limits` (`signals/policy.py:1952`) —
     proposal-time gate.
- The owner's approved mandate (configs/dar_quant_desk_mandate.yaml) allows
  **maximum 3 simultaneous positions**. The `=1` invariant therefore vetoed
  every trade beyond the first and prevented the approved multi-pair behaviour.

## Decision
Raise `MAX_TOTAL_EXPOSURE` to **3** = the approved mandate ceiling.

## What does NOT change (all remain enforced, no bypass)
- 0.25% risk per trade · 1% daily loss · 5% max drawdown · 0.75% aggregate open
  risk · 2x effective leverage · 6 new entries per EAT day · 2 per instrument
  per EAT day · `Africa/Dar_es_Salaam` day boundary.
- HARD_MAX_LOTS=10 engine ceiling, broker volume_min/step/max clamps,
  SAFE_MODE, maintenance-window guard, kill switch, spread thresholds,
  execution-mode + local-authorization arming gates.
- Both exposure gates stay engine-wide and deterministic; only the ceiling
  number moves. Over-risking to satisfy broker minimum lots remains forbidden.

## Authority
Owner mission (2026-12-21), section 13: “If it prevents the approved multi-pair
behaviour, produce a specific risk-governance change with a formal decision
record, then implement and test the authorized three-position limit without
bypassing any other risk controls.” — this record is that authorization.

## Tests required
- gate allows up to 3 concurrent exposures, blocks the 4th (both policy and
  dispatch layers) · all other vetoes still fire with 3 positions open ·
  fixture-based, labeled as fixtures.

## Rollback
Restore `MAX_TOTAL_EXPOSURE = 1` in `execution/order_manager.py` (single line);
both gates revert together (shared constant).
