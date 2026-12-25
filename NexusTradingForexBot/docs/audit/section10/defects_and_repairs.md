# SECTION 10 — POSITION MANAGEMENT AND TRADE LIFECYCLE
## Defects, repairs and evidence register

Mandate: position discovery, identity/ticket/magic handling, broker state
polling, initial stop/target, break-even, trailing stops, partial close,
stop/target modification, remaining volume, manual intervention, stop-out,
closure detection, restart recovery, reconciliation — for every supported
instrument type. SHADOW/READ_ONLY throughout; no live broker mutation.

---

## CIRCLE 1 — SOURCE AND DESIGN AUDIT (2026-12-23)

### Surface inspected (complete reads unless noted)

`execution/order_manager.py` (4,633 lines — def map + :1-226 constants,
:552-700 init, :1407-1800 router/manual/cache/verify, :2184-2240 bootstrap,
:2307-2400 scenario table, :2855-3353 manage loop + sweep, :3664-3905
dispatch stage, :4364-4633 external-sync/siblings/cleanup);
`execution/lifecycle/protection.py` (1,057, full); `lifecycle/reconciliation.py`
(873, full); `lifecycle/exit_policy.py` (461, :1-380); `lifecycle/ticket_state.py`,
`position_state_machine.py`, `position_states.py`, `tickets_cache.py`,
`protection_ledger.py`, `position_tracker.py` (382, full);
`mt5_adapter.py` modify_position/close_position/get_positions/
get_all_positions/get_pending_orders/get_pending_orders_snapshot/
get_closed_deals_history (current post-S09 text); wiring: `live_engine.py`
:1633 (ONE OM for all symbols), :2982 `_ctx_for` (per-symbol
aggregator/features only), `tick_pipeline.py` :690-760 (per-tick,
per-symbol manage call).

### Verified-good (no defect found)

- Ownership gate symmetric: `self.adapter = _ownership_gated_adapter(...)`
  and `self.mt5_adapter = self.adapter` are the SAME gated object (:616-618);
  `_raw_adapter` is a documented ML-owner direct path. Adapter-level
  `_position_is_ours` refuses foreign-magics on modify/close (S09 verified).
- 11-state lifecycle machine with count+time hysteresis and zero-latency
  emergency bypass incl. first-observation hard-exit honoring (restart case)
  (`position_state_machine.py`).
- Canonical per-ticket record (`TicketStateStore`) with atomic teardown
  (`_cleanup_ticket_state`), BUG-045 entry-SL freeze, BUG-085 fused
  SL-modification advance.
- Broker-verified full close (`_broker_close_verified`, adapter-side
  position-gone idempotency), disconnect-tolerant close (try/except, stays
  tracked), sibling-leg split-order sync-close, close-requested + cooldown
  duplicate guards (BUG-085/086), failed modifications never advance
  `_last_modify_sl` (reported as failed, retried).
- Manual intervention: `close_position_manual`/`modify_position_manual`
  routed through the manager with audit rows + forced-exit attribution
  (BUG-242, INV-004); external broker-side SL/TP/volume changes detected
  (`_sync_external_modifications`) with correct entry-SL freeze.
- Restart-safe breakeven: `refresh_protection_state` reconstructs protected
  state from the broker's real SL (more-protected only); exit-policy v2
  (default) is R/ATR/cost-anchored, instrument-aware, dwell-gated, with
  R-recovery from the position's own broker SL after restart.
- Close reconciliation: BUG-045 close-loop (60s-gated, ledger-gated),
  BUG-262 broker-evidenced close instant, BUG-046 UNKNOWN-not-zero PnL,
  durable-deal fallback (BUG-088/089), vanished-pending terminal emission,
  `get_pending_orders` None-fail-closed on transport errors.
- Instrument-correct pieces: min_stop_gap from broker stops_level/points
  (FORENSIC-LANE-BROKER), stop prices aligned to symbol digits,
  breakeven offset via point-derived pip, NORMAL_TRAIL distance from ATR
  aligned to digits, partial volume floored to volume_step.

### Defects

## S10-1 (CRITICAL) — dead-ticket sweep is cross-symbol: one shared OM, per-symbol position query

- **Mechanism**: `LiveEngine` builds ONE `OrderLifecycleManager`
  (`live_engine.py:1633`) shared by ALL symbols; `tick_pipeline.py:714`
  calls `manage_active_positions(symbol=tick.symbol, ...)` per symbol tick.
  Inside, `positions = adapter.get_positions(symbol=symbol)` returns only
  THIS symbol's positions, but `_sweep_dead_tickets` computes
  `dead_tickets = set(self._entry_timestamps.keys()) - active_tickets`
  (:3259-3261) with **no symbol filter** — `_entry_timestamps` is global.
- **Impact**: with open positions on two instruments (mandated §4
  full-universe operation), every manage pass for instrument B declares
  instrument A's live tickets DEAD: phantom autopsy row (FALLBACK_ESTIMATE
  PnL computed from B's tick — wrong instrument's price!), phantom Telegram
  close, bogus experience outcome feeding the circuit breaker, live tracking
  torn down (`_cleanup_ticket_state`); A's next tick re-bootstraps the same
  ticket → duplicate OPENED ledger rows. Single-instrument operation masked
  the defect. Violates "Stable identities prevent cross-instrument ticket
  confusion" and "Position records reconcile to broker-side state".
- **Status**: REPAIRED (see repair log).

## S10-2 (HIGH) — lifecycle read layer bypasses `_resolved_symbol`

- **Mechanism**: `get_positions` (:1365), `get_all_positions` (:846),
  `get_pending_orders` (:1401), `get_pending_orders_snapshot` (:870) pass
  the RAW caller symbol to MT5; `get_closed_deals_history` (:1502) passes
  raw `group=symbol`. S02-D1 resolved only ticks/calc/snapshots.
- **Impact**: on suffix brokers (`EURUSDm`) the entire position lifecycle
  reads EMPTY: open positions are never bootstrapped, never protected, never
  managed; `orders_get` returns `()` (not None) → `reconcile_pending_state`
  "repairs" live broker pendings OUT of the internal view; deal history is
  empty → close reconciliation/autopsy evidence starves. Violates "Position
  records reconcile to broker-side state when available".
- **Status**: REPAIRED.

## S10-3 (HIGH) — partial-close retry can duplicate volume (existence-only idempotency)

- **Mechanism**: `close_position(ticket, volume=X)` (:2391+) on an ambiguous
  (non-DONE/None) retcode re-checks only `positions_get(ticket)` EXISTENCE.
  A partial close accepted server-side leaves the position OPEN (reduced) →
  the guard sees "still open" → loop re-sends the SAME partial close.
- **Impact**: duplicate partial closes (position halved twice) after one
  ambiguous response. Violates "avoid duplicate modifications" /
  "Failed/uncertain modifications are not reported as successful".
- **Status**: REPAIRED (volume-aware confirmation).

## S10-4 (HIGH) — partial-close state is memory-only: restart duplicates the scale-out

- **Mechanism**: `_partial_closed_tickets` is in-memory only; the restart
  bootstrap (:2968+) records the CURRENT (already reduced) volume as
  `last_known_volume` and never consults the ledger OPENED volume; nothing
  reconstructs "this ticket was already partially closed". The scenario
  table fires `PARTIAL_CLOSE` again at `net_atr >= 1.50` (`S32…`, :2381) on
  the reduced volume.
- **Impact**: every restart while a winner runs can close another
  `partial_tp_ratio` of the remainder (position repeatedly quartered).
  Violates "Restart/reconnect does not duplicate or lose lifecycle actions".
- **Status**: REPAIRED (ledger-volume reconstruction + manual volume-drop
  marks the flag).

## S10-5 (MEDIUM) — gold-scaled PRICE-unit constants in live protection paths

- **Mechanism**: `min_step = 0.20` (price units, :653) gates EVERY SL
  modification (`protection.py:124`) — on 5-digit EURUSD an improvement must
  move ≥ 0.20 = 2,000 pips, so trailing/tighten are effectively INERT;
  router `BREAK_EVEN` uses `max(self.be_lock=0.25, spread)` (:3800) — on
  EURUSD the candidate SL lands +2,500 pips above entry → `valid_stop` False
  → the action silently never executes (fails closed, but dead);
  `S47` trigger `net_delta >= be_trigger(1.00)*0.4` (:2384) — dead on FX;
  `apply_atr_trailing_stop` `round(atr*mult, 2)` (:1010 area) — EURUSD ATR
  ~0.001×1.15 → rounds to 0.0 → distance collapses to min_stop_gap or 0 →
  trailing disabled or stop-hugging; `max(atr, 0.50)` floors in the manage
  loop/reconciliation — desync & dd_pct metrics inert on FX; reconciliation
  status tolerances `abs(exit−tp) < 0.10/0.15` — scale-blind (mislabels
  CLOSED_TP/SL vs MANUAL across instruments).
- **Impact**: violates "Break-even/trailing/partial-close calculations
  respect contract specifications and broker limits" and §5's
  per-instrument law (gold assumptions applied universally). XAUUSD behavior
  was correct, masking the class.
- **Status**: REPAIRED (instrument-scaled, gold behavior preserved).

## S10-6 (MEDIUM) — partial-close volume rounding breaks step/min limits

- **Mechanism**: `partial_volume = round(round((vol*ratio)/vol_step)*vol_step, 2)`
  (:3790-3792) — the final round-to-2-decimals breaks broker volume_step
  alignment (steps < 0.01, e.g. 0.001 crypto) and can produce **0.0**;
  `close_position(volume=0.0)` sends an invalid 0-volume request (3 broker
  rejects per pass, scale-out never executes). No volume_min floor.
- **Status**: REPAIRED.

## S10-7 (MED-LOW) — contract-size fallback 100.0 (gold) on unknown specs

- **Mechanism**: four sites fall back to `100.0` when `symbol_info` is
  missing (bootstrap initial risk :2999-3003; `_resolve_contract_size`
  protection.py:664-668; BREAK_EVEN notify :3835-3839; reconciliation
  `sl_distance` risk :361). On FX majors (100,000) USD risk is understated
  ~1000× → R-anchored protections (exit policy r_unit, giveback tiers,
  experience R) mis-arm. Mandate: unknown broker risk inputs must fail
  closed, not assume gold.
- **Status**: REPAIRED (broker-spec lookup before fallback; loud fail-closed
  skip where the value gates protection math; documented residual).

## S10-8 (LOW-MED) — per-ticket state retention gaps (leak + ticket-reuse contamination)

- **Mechanism**: `_cleanup_ticket_state` does not release
  `_order_message_ids` (no pop site anywhere), `_entry_setup_snapshots`;
  `PositionProtectionLedger.drop()` has ZERO callers ("deliberately NOT part
  of the per-ticket cleanup bundle"); `PositionTrackingLedger.drop_ticket`
  deliberately skips `_last_tick_for_ticket`. Growth is unbounded per closed
  ticket, and on MT5 ticket-id reuse a new position inherits stale
  protection state (`close_requested=True`, `was_sl_modified=True`, old
  `peak_win_usd`) → `_is_closed_ticket` can suppress ALL protection for the
  new ticket (the cleanup comment at :4620 acknowledges ticket-reuse risk
  for the adviser, but misses these).
- **Status**: REPAIRED (all four released in the cleanup bundle).

### C1 decision

CONTINUE → repair S10-1…S10-8 (all in the safe class: no risk limits,
permissions or mandate values touched).

---

## CIRCLE 2 — REPAIRS AND SAFE INTEGRATION PROOF (2026-12-23)

### Repair log (no limits, permissions or mandate values changed)

**S10-1 REPAIRED (CRITICAL)** — `TicketState.entry_symbol` frozen at
bootstrap (`ticket_state.py`, `order_manager.py` `_entry_symbols` view +
bootstrap); `_sweep_dead_tickets` scopes dead-candidates to the sweeping
symbol (unknown "" stays conservative-legacy). Pins: `TestS101SweepSymbolScope`.

**S10-2 REPAIRED (HIGH)** — `mt5_adapter.py`: `get_positions`,
`get_all_positions`, `get_pending_orders`, `get_pending_orders_snapshot`
resolve via `_resolved_symbol`; `get_closed_deals_history` queries the
exact resolved spelling as `group` (raw canonical "EURUSD" never matched
"EURUSDm"). Pins: `TestS102LifecycleReadResolution`.

**S10-3 REPAIRED (HIGH)** — `close_position` idempotency guard is now
volume-aware for partial closes: broker volume gone -> success; volume
dropped by >= requested -> partial EXECUTED server-side -> success (no
duplicate); unchanged -> genuine retry. Pins: `TestS103PartialCloseIdempotency`.

**S10-4 REPAIRED (HIGH)** — restart reconstruction: bootstrap compares the
broker's live volume to the ledger OPENED volume (`get_ledger_opened`) and
restores `_partial_closed_tickets` when reduced; `_sync_external_modifications`
marks the flag on any broker-side/manual volume drop. Pins: `TestS104RestartPartialClose`.

**S10-5 REPAIRED (MEDIUM)** — instrument-scaled protection (gold behavior
preserved EXACTLY via point-derived laws): `_effective_min_step` =
min(0.20, 100·point); `_effective_be_lock` = min(0.25, 100·point);
ATR-trailing distance rounded to the instrument's digits (was fixed 2);
manage-loop/scenario/reconciliation ATR floors = 50·point (0.50 on gold);
S47 trigger = min(0.40, 400·point); desync-metric floor reduced to a
numeric epsilon; reconciliation status tolerances = 10/15·point (0.10/0.15
on gold). Pins: `TestS105InstrumentScaledProtection`.

**S10-6 REPAIRED (MEDIUM)** — PARTIAL_CLOSE volume floored to the broker's
volume_step (no round-2), never below volume_min, never 0-volume —
inexpressible partials are SKIPPED with a log, never sent. Pins:
`TestS106PartialVolumeRules`.

**S10-7 REPAIRED (MED-LOW)** — `_resolve_contract_size` tries the adapter's
own symbol snapshot before the gold 100.0 fallback and WARNs loudly when
the spec is genuinely unknown. Residual (documented): when NO spec source
exists, the 100.0 fallback remains in non-gating paths; exit-policy R math
already fails closed (HOLD) without risk provenance.

**S10-8 REPAIRED (LOW-MED)** — cleanup bundle now releases
`_order_message_ids`, `_entry_setup_snapshots`, the protection-ledger entry
(`_protection_ledger.drop`) and `_last_tick_for_ticket` (comment updated).
Pins: `TestS108StateRetention`.

### Pre-state honesty (pristine d683a78 baseline, actual run)

Driving the pristine manager with one live EURUSD ticket (111) and one
XAUUSD ticket (222), a SINGLE XAUUSD manage pass on unrepaired code
produced, verbatim from the captured run:

    [BROKER_OUTCOME] event=RECONSTRUCTION_FALLBACK entry=1.1
        estimated_profit=25989.00 exit=2600.0 source=FALLBACK_ESTIMATE ticket=111
    [LEDGER AUTOPSY] Closed trade recorded ... net_pnl=$+25989.00 ticket=111

i.e. the live EURUSD position was autopsied as CLOSED during XAUUSD's pass,
with a phantom +$25,989 profit computed from the WRONG instrument's price —
the exact S10-1 failure mode. On repaired code the same scenario is pinned
(`test_foreign_symbol_ticket_is_not_swept_as_dead`, passing).

### C2 — safe integration proof (fixtures clearly labelled tests-only)

All Circle-2 evidence below runs on FAKE adapters + in-memory SQLite —
no MT5 terminal exists in this environment, no live or demo order was
placed (mandate (g)). Proven through the production interfaces:
position discovery and bootstrap per symbol; broker-state polling
(`get_positions`/`orders_get`/deal history with broker-spelling resolution);
breakeven/trailing/partial-close geometry on BOTH XAUUSD (behavior
byte-preserved where scaled) and 5-digit EURUSD (previously inert paths now
live); manual intervention routed through the manager with audit rows;
stop-out/closure detection through the vanished-ticket sweep with
broker-evidenced close time; restart recovery (partial-close flag from
ledger volume; breakeven from broker SL; R from position's own SL);
reconciliation to broker state (pending mismatch repair, missed-close
loop). Real broker-derived verification: **BLOCKED** (no MT5 terminal /
broker account available or authorized in this environment).

## CIRCLE 3 — ADVERSARIAL AND REGRESSION AUDIT (2026-12-23)

Attack battery (`TestC3LifecycleAttacks` + repair pins, all green):

| Attack | Pin | Result |
|---|---|---|
| Cross-instrument ticket confusion | `TestS101…foreign_symbol_ticket_is_not_swept_as_dead` | ISOLATED (foreign ticket survives) |
| Suffix-broker catalogue (EURUSD vs EURUSDm) | `TestS102…` ×3 | RESOLVED everywhere |
| Duplicate/ambiguous partial close | `TestS103…confirmed_by_volume_drop` | ONE send; false-fail path preserved |
| Restart duplicating the scale-out | `TestS104…reconstructed_from_ledger` | RECONSTRUCTED (no second 50%) |
| Manual edit mid-run (broker-side SL move) | `TestC3…manual_sl_edit_detected…` | DETECTED; entry SL frozen; broker SL wins |
| Duplicate lifecycle events | `TestC3…duplicate_manage_pass_single_partial_close` | ONE scale-out across 3 passes |
| Disconnect mid-close | `TestC3…disconnect_mid_close_keeps_ticket_tracked` | FAILS LOUD; ticket stays tracked |
| Stop/freeze restriction (invalid BE inside gap) | `TestC3…stop_freeze_restriction_blocks_invalid_be` | NOT SENT |
| Below-min/zero partial volume | `TestS106…inexpressible_partial_is_skipped…` | SKIPPED, never sent |
| Ticket-id reuse after close | `TestS108…` | Starts clean (no inherited flags) |

### Gate results (clean circles after the latest repair S10-8)

| Gate | Result |
|---|---|
| Section-10 gate (24 files: new S10 suite + OM exit bugs, paper close race, adaptive management, S2/S3/S4/S6 goldens, lifecycle + BUG-140 + task3, broker identity, BUG-262, exit separation, winner-protection geometry, hold-time G3, experience intelligence, tri-state uncertainty, pending recovery, mt5 parity, dispatch risk gate, execution architecture) | **377 tested / 0 failures × 3 consecutive runs** |
| Cross-section sweep (fast_suite + S9 pins + bug125 + bug274 + adviser + magic-unlock + broker-symbol + execution-quality) | 445 tested; 1 PRE-EXISTING failure `test_production_checkpoint_is_12d` (production adviser .pt artifact is gitignored and absent in BOTH current and pristine d683a78 trees — fails identically on pristine; NOT a regression, recorded) |
| Lint (ruff) all touched files | All checks passed |

## SECTION 10 STATUS: CIRCLES COMPLETE 3/3 AFTER LATEST REPAIR (S10-8)

Evidence grade vs acceptance: **PARTIALLY VERIFIED**. VERIFIED in safe
isolated fixture tests: stable per-symbol ticket identity (S10-1 fixed,
pinned); lifecycle reads resolve broker spellings so records reconcile to
broker state when available (S10-2); breakeven/trailing/partial-close math
now respects per-instrument point/digits/step/min/stops specs (S10-5/6);
partial fills/closes and manual changes detected and handled (S10-3/4 +
sync); restart/reconnect does not duplicate lifecycle actions (S10-3/4
pins); failed/uncertain modifications are never reported successful
(BUG-085 guards + volume-aware verification); no live broker mutation was
performed during the audit (every adapter a fixture). BLOCKED (external):
real MT5 terminal, broker-derived position/deal evidence, live suffix
catalogues, genuine disconnect/reconnect against a trade server — a
D-O6-class external session upgrades this grade. S10-7 residual documented.

No commits made (SHADOW/READ_ONLY). No risk limits, permissions or mandate
values changed.
