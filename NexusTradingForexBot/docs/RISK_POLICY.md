# Dar Quant Desk — Risk Policy

Last updated: 2026-12-13 (Africa/Dar_es_Salaam)

## Status and scope

This document records the approved mandate and the implementation state. It does not activate trading. Dar runtime remains SHADOW; `execution.live_arming_enabled: false`. No broker orders have been sent. Milestone 1 is incomplete, and Milestone 2 must not begin until release criteria pass or are explicitly environment-blocked under those criteria.

Approved policy values currently reflected in the mandate/runtime configuration:

- Risk per trade: 0.25% of equity.
- Maximum daily loss: 1.0% of EAT day-start equity, including realized and floating PnL and trading costs.
- Maximum overall drawdown: 5.0%.
- Maximum aggregate open stop-risk: 0.75% of current equity.
- Maximum gross effective portfolio leverage: 2.0×.
- Maximum simultaneous positions: 3.
- Accepted new entries: 6 per EAT day total and 2 per instrument per EAT day.
- EAT calendar: `Africa/Dar_es_Salaam` (UTC+03:00); store timestamps in UTC.
- Minimum lot must never override a risk limit.

## Entry vetoes

Deny a new entry if account identity is not approved, execution is not authorized/armed, daily or overall loss limit is breached, any accepted-entry cap is reached, position count would exceed three, aggregate open risk would exceed 0.75%, or gross effective leverage would exceed 2×. Also deny when required account equity/currency, broker specifications, conversion, current quote, stop-risk calculation, margin input, or market-state input is absent, stale, invalid, or inconsistent.

Include all account positions and pending entry exposure in the portfolio assessment, regardless of magic number. Include manually opened positions in aggregate exposure. Never modify or close another system's positions without separate authorization. Any unprotected or unvalued position blocks new entries. A new order requires a server-side protective stop and verified stop-risk calculation. Stop widening requires risk recalculation; reject if it would breach a limit. An unresolved/unknown prior order intent must be reconciled before retry.

## Market controls

- Use actual broker sessions and server-time mapping; unknown/closed session blocks.
- Use verified event-calendar data with approved before/after blackout intervals; missing or stale calendar blocks.
- Use an approved symbol/session-specific spread cap; missing cap or quote blocks. Do not infer a numeric value.
- Use an approved abnormal-volatility method/threshold; missing rule/data blocks. Do not infer a numeric value.
- Rollover/maintenance windows must be based on broker evidence; unknown required window blocks.
- Stale quote/tick or unavailable feed blocks new risk.
- No intentional overnight scalping positions.

## Currency exposure

Report gross notional and signed currency exposure for every currency leg using verified broker contract specifications and account-currency conversions. Aggregate correlated exposure across all positions and the proposed entry. A numeric currency-concentration threshold has not been approved; no threshold may be invented. Until a user-approved cap and reliable normalized exposures exist, affected entries must remain disabled.

## Sizing and execution

Use broker-provided tick size/value, contract size, account-currency conversion, current bid/ask, minimum stop distance, volume minimum/maximum/step, actual margin calculations, and transaction-cost model. Use broker-native `order_calc_profit()` where available after validating semantics. Round volume down to broker step. If permitted size is below broker minimum, reject; never round up over risk. Include commission, spread, swap and measured slippage assumptions. Unknown cost data blocks promotion/new exposure.

## Equity baseline and daily counters

The daily loss baseline is account equity at EAT day start. Persist it with account identity, EAT date, source/provenance and recovery status. If the process misses midnight, reconstruct from trustworthy MT5 account/deal history; if history is incomplete or unreliable, block new entries until a reliable baseline is available. Accepted-entry counts are durable by account, EAT day, symbol and idempotent request identity; reconcile with broker-confirmed entry history before allowing new entries after restart. A failed query is not an empty result.

## Kill switch and states

Supported required operating states: READ_ONLY, LIVE_DISARMED, SHADOW, PAPER, KILL_SWITCHED, and FAULTED. READ_ONLY/SHADOW/PAPER cannot be treated as live authority. On loss-limit breach, disconnection, stale feed, account change, risk persistence failure or critical security fault: stop new entries immediately, preserve broker-side protective stops where possible, cancel bot-owned pending entry orders when safe, never auto-resume, and require local reauthorization after account/security/critical failures. Protective exits/management must remain reachable; this entry policy must not suppress them.

## Implemented components and limits (2026-12-13)

`src/nexus_scalp/risk/portfolio_guard.py` adds a deterministic evaluator for caller-normalized evidence, SQLite persistence for idempotent accepted-entry rows, atomic `BEGIN IMMEDIATE` reservations that count accepted and unresolved intents, unknown-outcome retention, definitive-rejection release primitives, a broker-history merge method, EAT date conversion, and reporting of currency exposures/gross leverage. It fails closed for missing baseline, stale/unknown market controls, missing risk/notional, unprotected position, or unapproved concentration cap. `execution/lifecycle/dispatch.py` now calls a single optional final pre-submit `entry_risk_decider` hook on primary market, pending and hedge submission paths; exceptions/denials fail closed.

These parts are not yet end-to-end portfolio enforcement. LiveEngine installs an explicit deny-all placeholder when local mandate authorization is enabled; broker history completeness/reconciliation is not integrated with LiveEngine; reservation/result callbacks are not composed into an end-to-end verified runtime flow; snapshots, conversions, stop-risk valuation, manual-position policy, event/session/spread/volatility sources and reliable EAT baseline recovery are not composed. Existing strict daily-baseline logic is narrow and recovery remains unverified. Gateway writes still require an explicitly injected trusted authorization-and-risk callback; standalone CLI installs none and denies writes. Do not remove these gates or enable the live release latch.

## Approval control

Any change to approved limits requires explicit user approval and a versioned mandate change. Local READ_ONLY is mandatory at install/start. Live execution requires separate local approval and explicit dashboard arming. This document does not make the controls operational; see `docs/BUILD_LEDGER.md`, `docs/TEST_REPORT.md`, and `docs/ARCHITECTURE.md`.

## Verification update — 2026-12-13

Implementation status has advanced from the earlier snapshot: Dar LiveEngine now composes the `LivePortfolioRiskAuthority` final decision and durable reserve/result/release callbacks into the common dispatch boundary, with read-only account evidence and history reconciliation. Focused integration/risk/dispatch tests pass. This does not relax any veto or establish live-account correctness. The full pytest run currently has observed failures and timed out before completion; Windows/real MT5 data remains NOT VERIFIED. Maintain deny-on-missing/stale/inconsistent evidence, and retain every unresolved reservation until broker reconciliation proves an outcome. No broker mutation has been attempted. Runtime must remain SHADOW/READ_ONLY, `execution.live_arming_enabled: false`, and mutation deny-all until all release gates pass.

## Latest release gate — 2026-12-13

The current code has a composed LiveEngine portfolio authority, durable reservations/reconciliation callbacks, and selected passing integration tests; this is still not a release authorization. Latest full-suite execution timed out without a complete result, external live evidence and PostgreSQL service are unavailable, and Windows/MT5 verification was not performed. No broker mutation has occurred. Maintain SHADOW/READ_ONLY, `execution.live_arming_enabled: false`, and deny-all mutation protection. A request for eventual execution or speed does not substitute for those gates or authorize a real order; no execution speed/fill guarantee is made without actual broker-side latency measurements.

The operator's request for eventual real execution/fast scalping is noted, but it does not authorize bypassing acceptance gates: live execution is **not enabled**, no order was sent, and sub-second execution/fill performance has not been demonstrated. Maintain deny-all until end-to-end release evidence exists.

## Current verification boundary — 2026-12-13

The phase-2 “live” readback tests now require the explicit external live-audit path (`NSE_PHASE2_LIVE_AUDIT_DB`) or the fixed external Windows checkout path, and do not inspect temporary per-test SQLite. The phase-2 suite completed with explicit skips because the external DB/data is absent; this is **NOT VERIFIED**, not evidence that governance/promotion rows are present. Database config isolation regression: 7 tests passed; duplicate idempotency reproduction: 1 passed with no repository audit artifact. Do not infer broker-wide risk data from these tests. Full pytest remains INCOMPLETE (13,389 collected; run interrupted without test totals); Windows/MT5 and genuine PostgreSQL/live-store verification remain NOT VERIFIED. Keep LIVE arming disabled and real broker mutation deny-all until the complete pipeline and external checks are evidenced.

## Current local verification and remaining boundary — 2026-12-13

The first full-suite failure after collection was a gateway payload contract mismatch, not a risk-control bypass: the remote adapter includes a broker comment and the exact-key contract omitted it. The contract test now requires the field and its `NSE_MARKET`/`NSE_PENDING` defaults; parity module passes. The Dar portfolio authority, durable ledger, dispatch gate, authorization, mandate and MT5 read-only/bridge deterministic selection completed 84 passing tests on fake/read-only adapters. This verifies local software seams only; actual account-wide positions/history, MT5 valuations and broker identity remain unverified. Do not treat a test adapter as broker evidence. Full pytest remains running/incomplete; static Ruff/compile/diff and unrestricted 778-file mypy have passed from local SSD due JuiceFS cold-read stalls in the mounted workspace. Preserve SHADOW/READ_ONLY and deny-all mutations.

## Model-provenance risk and current runtime evidence — 2026-12-13

A previous runtime-gate fallback could train a synthetic 70D network directly at the configured champion path. That is not acceptable risk evidence. It has been removed: default runtime certification fails closed with `MISSING_ARTIFACT`/exit 3 if the actual configured artifact is absent. Explicit `--test-fixture-model` creates only a deterministic test bundle in a disposable tempdir, emits `TEST_FIXTURE_CERTIFIED`/`test_only_deterministic_fixture`, uses PAPER, and proves zero execution-seam calls. This checks code wiring only and is not champion validation. The private configured artifact is absent and remains release-blocking/NOT VERIFIED.

Local evidence: runtime gate E2E module 10 passed using this explicit test-only fixture; 70D contract probe 5 passed and 1 explicitly skipped as NOT VERIFIED for the absent artifact; 84 risk/authority/MT5 read-only deterministic tests passed. Full pytest remains running/incomplete. Live remains disabled and all real mutations deny-all.

### Test authorization is not entitlement evidence — 2026-12-13

The offline bundle-install integration test now supplies an explicit test-only verified-platform prerequisite and asserts that the gate was called. This isolates artifact-transfer/install behavior; it does not establish a real linked account or entitlement. Production download authorization remains fail-closed. The configured champion artifact remains absent/NOT VERIFIED; no orders sent.
