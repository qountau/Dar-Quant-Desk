# SECTION 09 — ORDER MANAGER AND BROKER EXECUTION
## Defects, repairs and evidence register

Mandate under audit: OrderManager is the single authority for broker
mutations; only risk-approved proposals reach the execution boundary;
instrument-specific volume/price/stops/filling/margin validation; idempotency
and uncertain-result reconciliation prevent duplicate orders; retcodes,
partial fills, rejections, timeouts, disconnects handled and persisted;
SHADOW/READ_ONLY during audit (`live_arming_enabled=false`, broker mutations
deny-all, no live orders). Authorized pipeline: MT5 → Broker Discovery →
Dynamic Scanner → Analysis → Strategy → Signal/Policy → Risk Engine →
OrderManager → MT5 Execution Adapter → Broker Response → Reconciliation.

---

## CIRCLE 1 — SOURCE AND DESIGN AUDIT (2026-12-23)

### Mutation-surface inventory (complete broker-write call graph)

`mt5.order_send` fires at exactly 7 sites, ALL in
`src/nexus_scalp/adapters/mt5/mt5_adapter.py` (:1448 cancel_pending,
:1592 send_order, :1645 execute_market_order, :1753 write_market_order,
:1853 write_pending_order, :2122 place_pending_order, :2314 modify_position,
:2391 close_position). `mt5.order_check` at :1582 (send_order pre-check).
Callers of adapter mutation methods (excluding the adapter itself):

| Caller | Methods | Gate |
|--------|---------|------|
| `execution/lifecycle/dispatch.py` :254/:637/:749 | `send_order` / `execute_market_order` / `place_pending_order` | `_final_entry_risk_check` (mandate authority) + dup-dispatch guard + volume clamp + SAFE_MODE breaker + reservation recording |
| `execution/order_manager.py` :508/:530/:1326/:1442/:1467/:1490 | `close_position` / `modify_position` / `modify_order` | `_OwnershipGatedAdapter` + `_position_is_ours` (magic/symbol) |
| `execution/lifecycle/protection.py` :522/:626/:922/:1024 | `modify_position` / `close_position` | OM-owned lifecycle (stop emitter / trailing / emergency exit) |
| `gateway/server.py` :431/:472/:503/:558 | `send_order` / `execute_market_order` / `place_pending_order` / `cancel_pending_order` | `_MUTATING_ACTIONS` deny-by-default via `set_mutation_authorizer` (HMAC alone explicitly insufficient; well-known default credentials demo-only per AUDIT-B2) |
| **`agents/executor_agent.py:147`** | **`execute_market_order`** | **fingerprint gate for LIVE only; MT5_DEMO branch ungated; NO Risk Engine / OrderManager** → **S9-2** |

### Verified-good (no defect found)

- **Dispatch entry paths** (`dispatch.py:407-826`): both market and pending
  branches enforce `_final_entry_risk_check` before ANY broker call; denied
  entries emit terminal `NOT_DISPATCHED` outcomes (experience ledger can't
  hang, BUG-140); exceptions during submit → `_record_entry_risk_result
  (outcome_status="UNKNOWN")` + `SAFE_MODE` + **reservation retained**
  (never blind-retry); ticket>0/0 maps to ACCEPTED/UNKNOWN; 3 consecutive
  refusals trip the SAFE_MODE breaker (BUG-241); `_processed_orders`
  duplicate-dispatch guard terminal per request_id.
- **Ownership gating**: `_OwnershipGatedAdapter` (`order_manager.py:485`)
  wraps close/modify with `ownership_gate()`; adapter-level
  `_position_is_ours` refuses modifying/closing another magic's tickets
  (`mt5_adapter.py:2253/2296/2354`).
- **Close idempotency**: `close_position` re-checks the position after an
  ambiguous retcode — if gone, reports success WITHOUT re-sending
  (`:2407-2418`), the classic duplicate-close bug is guarded.
- **Ambiguous-fill recovery (market)**: `execute_market_order` on non-DONE
  retcode verifies `positions_get` for an owned position and treats a found
  fill as success (`:1646-1672`) — never blind-retries.
- **Pending idempotency-reuse**: `place_pending_order` runs
  `_find_equivalent_pending` before RETRYING (after an ambiguous send) and
  returns the resting order's ticket (`_last_pending_reused`, :2210-2222);
  `write_pending_order` runs it pre-send (:1938).
- **Per-instrument request validation** (`_validate_pending_request` :2455):
  volume min/max/step, tick-size alignment, entry side vs market,
  `trade_stops_level` gaps in broker POINTS (`min_stop_distance_price`
  safety_points=10 — precision-correct across 2/3/5-digit instruments),
  `trade_freeze_level` distances, SL/TP geometry. One validated repair per
  request (BUG-226); retcodes classified TRANSIENT (10004/10012/10020/
  10021/10031) / REPAIRABLE (10013/10015/10016) / HARD_REJECT (incl. 10029
  FROZEN and unknown codes).
- **Filling modes** resolved from the broker's `filling_mode` bitmask
  (:2426), not assumed.
- **Gateway mutations** fail closed: `_mutation_authorized` returns False
  with no authorizer; `set_allow_live` grants read-only ("never grants write
  authority", :689); HMAC signature required; default credentials only on
  demo (`NSE_GATEWAY_ALLOW_DEFAULTS`).
- **Order-write uncertainty semantics** (`write_market_order`/
  `write_pending_order` :1699/:1799 + `reconcile_market_write`/
  `reconcile_pending_write` + `_write_unknown_evidence`): typed tri-state
  WriteResult (UNKNOWN ≠ FAILED), fingerprint evidence for post-incident
  reconciliation — correctly implemented and integration-tested
  (`tests/integration/test_mt5_adapter_parity.py`,
  `tests/unit/test_order_write_uncertainty.py`).

### Defects

## S9-1 (MED-HIGH) — write path bypassed broker-spelling resolution

- **Mechanism**: every READ path resolves canonical→broker spelling via
  `_resolved_symbol` (S02-D1 fixed `get_tick_history` + the calc snapshots),
  but every WRITE builder passed the raw caller symbol to MT5:
  `send_order` (`request["symbol"] = order.symbol`, :1566),
  `execute_market_order` (:1632 + ambiguous-fill `positions_get(symbol=…)`
  :1655), `place_pending_order` (:2011/2109 + `symbol_info_tick(symbol)`
  :2009 + `_resolve_filling_mode(symbol)` :1993), and
  `cancel_all_pending_orders(symbol)` (:1544/:1981).
- **Impact**: on suffix brokers (`EURUSDm`) a canonical-spelled request is
  rejected `INVALID_SYMBOL` (silent trading failure), and the ambiguous-fill
  recovery checked the WRONG name — a fill under the broker spelling is
  missed → false FAILED → caller retries → **duplicate order**, the exact
  class the mandate forbids. Contradicts §4 ("do not assume symbol names…
  identical between brokers") and §9 ("instrument-specific …validation").
- **Status**: **REPAIRED** (this section — see repair log).

## S9-2 (MEDIUM) — an agent could call a broker mutation around OrderManager

- **Mechanism**: `agents/executor_agent.py:147` called
  `adapter.execute_market_order(...)` directly in `MT5_DEMO`/`LIVE` modes.
  The LIVE branch checked only a local fingerprint flag (`mstate`); the
  `MT5_DEMO` branch checked only that an adapter is connected — neither the
  Risk Engine nor OrderManager was involved. `agents/orchestrator.py:34`
  constructs the agent (not imported by the live composition, but importable
  and reachable by scripts/tests).
- **Impact**: violated acceptance (a) "No strategy or agent can call broker
  mutation methods around OrderManager". Latent (orchestrator unwired in
  src), live the moment anything imports it.
- **Status**: **REPAIRED** (fail-closed authorizer seam — see repair log).

## S9-3 (MEDIUM) — `send_order` lacked uncertain-outcome recovery; tri-state write API unwired

- **Mechanism**: `send_order` (:1537) collapsed `order_send` None/non-DONE to
  `False` with no ambiguous-fill verification (unlike
  `execute_market_order`), so a lost-response fill was indistinguishable from
  a rejection at its callers (gateway SEND_ORDER; `execute_order` TradeOrder
  path) — blind retry risk. Meanwhile the mission-P0 tri-state API
  (`write_market_order`/`write_pending_order` + `reconcile_*`) has ZERO
  production callers (integration tests only).
- **Impact**: acceptance (d) "Idempotency and uncertain-result
  reconciliation prevent duplicate orders" was only partially held at this
  seam. (Higher layers already held: dup-dispatch guard, reservation
  retention on UNKNOWN, pending equivalent-reuse, close idempotency.)
- **Status**: **REPAIRED** (`send_order` gains symbol resolution + ambiguous-
  fill recovery); tri-state wiring RECORDED as deliberate-not-yet (P0 future).

## S9-4 (LOW) — gateway mutation authorizer is never installed

- **Mechanism**: no production caller of `set_mutation_authorizer` — every
  gateway mutation is refused in every composition.
- **Impact**: correct for SHADOW (deny-all) but the remote-execution
  architecture cannot function until a composition root installs the
  auth+risk callback. Installing it = enabling broker mutations = owner-
  authorized work, out of scope here.
- **Status**: RECORDED (no change).

## S9-5 (LOW) — `cancel_all_pending_orders(symbol)` runs before every pending placement

- **Mechanism**: `send_order` (:1544) and `place_pending_order` (:1981) cancel
  ALL of the bot's pending orders for the symbol first (one-pending-per-
  symbol policy; `cancel_all_pending_orders` filters by magic).
- **Impact**: deliberate-looking but undocumented and destructive to any
  multi-pending strategy; a second pending entry silently cancels the first.
- **Status**: RECORDED + PINNED as current semantics (`TestS95…`; change
  needs a design ruling).

---

## CIRCLE 2 — REPAIRS AND GATED-BOUNDARY PROOF (2026-12-23)

### Repair log (no limits, permissions or mandate values changed)

**S9-1 REPAIRED** — `mt5_adapter.py`: `send_order`, `execute_market_order`
and `place_pending_order` now resolve the broker spelling via
`_resolved_symbol()` at entry (identical to the read paths of S02-D1);
`_find_owned_position()` probes live positions under BOTH the broker
spelling and the caller's raw name before any ambiguous-fill decision.
New pins: `test_section9_order_manager.py::TestS91WritePathSymbolResolution`
(3 tests: resolved request symbol on all three write builders; dual-name
ambiguous-fill recovery).

**S9-3 REPAIRED** — `send_order` non-DONE/None responses now run the
owned-position ambiguous-fill probe before reporting failure; a found fill
returns success (never a blind-retry invitation). True rejections still
return False. New pins: `TestS93SendOrderUncertainRecovery` (2 tests).
The tri-state `write_market_order`/`write_pending_order` + `reconcile_*`
API remains WITHOUT production callers — RECORDED as deliberate-not-yet
(wiring is a P0 future task; the API and its integration tests stand).

**S9-2 REPAIRED** — `agents/executor_agent.py`: new module seam
`set_broker_mutation_authorizer` / `_broker_mutation_authorized`
(fail-closed default). The broker-mutation branch of `ExecutorAgent.execute`
now REJECTS before touching any adapter write method unless an installed
in-process authorizer returns True for the exact operation. Mirrors
`gateway/server.set_mutation_authorizer`; PLW0603 per-file ignore added to
`pyproject.toml` (same policy as the gateway's identical trusted setter).
Pins: `TestS92AgentCannotWriteAroundOrderManager` (fail-closed + authorizer
path).

**S9-6 (cross-cutting, discovered in broad sweep) REPAIRED** — legacy
fixture `tests/unit/test_bug125_70d_live_tensor.py::_mock_engine` planted
the liquidity governor at engine level only; the S4-2 per-symbol contract
(routing the liquidity block through `self._ctx_for(symbol)`) made the mock
surface a phantom per-symbol governor, so `test_125_12` failed with the
fail-loud "liquidity snapshot is not VALID" guard. FIXTURE updated to
surface the planted governor through the per-symbol ctx (contract-
compliant; S4-2 code preserved unchanged; no assertion weakened).
Verified: whole file passes (2 artifact skips as designed).

**S9-4 / S9-5** — recorded only (no code change).

### C2 — risk-approved proposal reaches the gated boundary (safe tests; NO order placed)

Verified chain (source + gate-passing pins; every fixture is a FAKE broker —
no live order was placed anywhere in this section):

1. `dispatch_order` (`execution/lifecycle/dispatch.py:407`) → market branch
   (:637) and pending branch (:749) both enforce
   `_final_entry_risk_check(dispatch_request_id, order_request, resume_ref,
   cv, entry_intent)` BEFORE any adapter call; exceptions during submit
   record `outcome_status="UNKNOWN"` + SAFE_MODE + reservation retained;
   denied entries emit terminal `NOT_DISPATCHED`.
2. `test_dispatch_risk_gate.py` + `test_lifecycle_bug140.py` +
   `test_order_lifecycle.py` pin the gate semantics (all in the 245-test
   gate, green ×3).
3. Acceptance (a) "no strategy or agent can call broker mutation methods
   around OrderManager": C1 mapped EVERY caller of adapter mutation methods
   (table above); the only violator (executor_agent) is now fail-closed
   (S9-2 pin); gateway mutations deny-by-default without the authorizer
   (`TestS94…`).

### C3 — attack battery (safe isolated units; labeled tests-only)

| Attack | Pin | Result |
|---|---|---|
| BYPASS via agent around OrderManager | `TestS92…fail_closed_without_authorizer` | BLOCKED (REJECTED, adapter untouched) |
| BYPASS via gateway without authorizer | `TestS94…` | BLOCKED (deny-all) |
| DUPLICATE pending after ambiguous send | `TestC3…duplicate_pending_reused_not_resent` | NO DUPLICATE (equivalent reused, exactly 1 send) |
| TIMEOUT / lost-response market fill | `TestS93…ambiguous_fill_not_false_failure` | RECOVERED (fill found → success) |
| Same, fill recorded under RAW spelling | `TestS91…ambiguous_fill_probes_both_names` | RECOVERED (dual-name probe) |
| INVALID volume | `TestC3…invalid_volume_rejected` | REJECTED pre-send |
| INVALID stop (inside stops_level) | `TestC3…invalid_stop_rejected` | REJECTED pre-send |
| DISCONNECT mid-send | `TestC3…disconnect_mid_send_fails_loud…` | FAILS LOUD (raises; no silent False) |
| PARTIAL FILL / unknown write outcome | `test_order_write_uncertainty.py` + `test_mt5_adapter_parity.py` (gate) | TRI-STATE held (UNKNOWN ≠ FAILED) |
| Symbol-name spoof (suffix broker) | `TestS91…uses_resolved_broker_spelling` ×3 | RESOLVED to broker spelling |

Pre-state honesty: the S9-1 and S9-3 pins were run against the PRISTINE
baseline copy (`/home/user/tmp/wt_pre/NexusTradingForexBot`, d683a78):
request symbol was the RAW `'EURUSD'` (pin expects `'EURUSDm'`) and
`send_order` returned `False` despite a server-side fill (pin expects
True) — both pins FAIL on unrepaired code (verified output captured).

### Gate results (clean circles)

| Gate | Result |
|---|---|
| Focused execution gate (13 files: new S9 suite, mt5 parity, tri-state uncertainty, pending recovery, OM exit bugs, lifecycle + BUG-140 + dispatch risk gate, execution architecture, gateway e2e + secrets contract, broker-symbol repair, trading-floor agents) | **245 tested / 0 failures × 3 consecutive runs** (57-60 s each) |
| Repo Tier-0 `tests/fast_suite.txt` (post-edit loop suite) | **313 tested / 0 failures**, rc=0 |
| `tests/unit/test_bug125_70d_live_tensor.py` (S9-6 fixture) | PASS (2 artifact skips by design) |
| Broad unit+integration sweep | PARTIAL — suite is ~13k tests; two bounded runs stopped clean at 1,584 and 1,872 tested / 0 failures (time caps); full sweep not completed in-session |
| `tests/critical_suite.txt` (CI wrapper suite) | NOT VERIFIED in sandbox — environment-gated (OSError on missing sandbox paths in CI-wrapper fixtures; pre-existing, unrelated to S09 changes) |
| Lint (ruff) on all touched files | All checks passed |

## SECTION 09 STATUS: CIRCLES COMPLETE 3/3 AFTER LATEST REPAIR (S9-6)

Evidence grade for the OrderManager/broker-execution acceptance (a)-(g):
**PARTIALLY VERIFIED**. VERIFIED in safe isolated tests: (a) no agent/strategy
path reaches adapter writes (fail-closed seams, pins green); (b) only
risk-approved proposals pass `_final_entry_risk_check` to the execution
boundary (dispatch chain + gates); (c) per-instrument request validation
(volume min/max/step, tick alignment, stops/freeze levels in broker points,
filling modes from broker mask) enforced pre-send; (d) idempotency (equivalent-
pending reuse, close idempotency, dup-dispatch guard) + uncertain-outcome
recovery (tri-state write API, ambiguous-fill probes) prevent duplicates in
every exercised scenario; (e) retcodes classified TRANSIENT/REPAIRABLE/
HARD_REJECT, disconnects fail loud, reservations retained on UNKNOWN;
(f) SHADOW held throughout (no live orders; gateway mutations deny-all;
every fixture a fake broker); (g) all tests clearly labeled tests-only
isolated units. BLOCKED (keeps the grade at PARTIALLY VERIFIED): real
MetaTrader5 terminal, live broker retcodes/partial-fill behaviors,
network-loss mid-session recovery, live symbol catalogues with suffixes, and
the unwired tri-state production caller (S9-3 recorded P0 future work).
D-O6-style external session evidence upgrades this grade.

No commits made (SHADOW/READ_ONLY). No risk limits, permissions or mandate
values changed. S9-4/S9-5 remain open as recorded owner-design decisions.
