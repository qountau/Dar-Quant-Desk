# Dar Quant Desk — Architecture and Runtime Status

Last updated: 2026-12-13 (Africa/Dar_es_Salaam)

## Target composition

- Existing Nexus backend, React dashboard and local monitor remain the project foundation; this work extends the project rather than restarting it.
- LiveEngine is the composition root for authorization lifecycle, risk state, order lifecycle and broker adapters.
- `OrderLifecycleManager` composes the broker adapter and `DispatchEngine`; protective position lifecycle actions remain separate from entry authorization.
- The gateway is a broker-mutation boundary, not an authorization authority. Mutating methods require a trusted in-process callback which must bind local authorization and deterministic risk. No request-supplied flag can grant permission. Standalone gateway CLI installs no trusted callback and therefore denies writes.
- Dashboard authorization/approval/arming endpoints are loopback-only and remain behind control-plane authentication. The boot-only live release latch is false and LiveEngine refuses arming while it remains false.
- Preserve PAPER simulation, existing mandate/configuration, authorization and security controls, and the permanent autonomous-learning requirement. Autonomous research implementation is later milestone work, not a substitute for risk enforcement.

## Entry-risk service

The intended authority is one deterministic service immediately before broker mutation. Proposal/strategy/agent/LLM code may propose but cannot authorize, alter limits or bypass a denial. The service must work across gateway, primary market/pending dispatch, hedge routes and any recovery/reversal submit path. Revalidate account identity and all account-wide state immediately pre-submit. Serialize concurrent risk decisions and accepted-entry counters to prevent two independent intents from passing the same remaining capacity. Persist intent before submit; unknown outcome requires reconciliation before retry.

`src/nexus_scalp/risk/portfolio_guard.py` currently implements:

- Pure `evaluate_entry` evaluation over a typed evidence object for EAT entry counts, position count, aggregate stop-risk percentage, gross effective leverage, currency-exposure aggregation and fail-closed inputs.
- `DurableEntryCounter` using SQLite WAL, transaction-safe idempotent inserts, per-account/day/symbol counts, broker-history merge interface, and cross-process atomic reservations. Reservations remain counted while outcomes are unknown.
- EAT calendar-date conversion requiring an aware timestamp.

`src/nexus_scalp/execution/lifecycle/dispatch.py` has one optional `entry_risk_decider` hook called immediately before primary market, pending and hedge submission. If installed, exceptions and denials fail closed. `OrderLifecycleManager` exposes this provider seam but defaults it to `None` to preserve non-Dar compositions and existing test/PAPER behavior.

## Composition gaps — NOT LIVE-READY

The portfolio evidence provider is not active in Dar LiveEngine. Dispatch reservation plumbing now requires an authority-approved intent to obtain a durable reservation and retains unresolved outcomes, but the provider/callbacks are not composed by LiveEngine. When local mandate authorization is enabled, LiveEngine now installs a deny-all placeholder so dispatch cannot submit while the provider is absent. The following remain unfinished: account-wide successful-vs-failed broker snapshot handling; all positions/pending orders including manual exposure; verified broker symbol specs and account-currency conversions; broker-native stop-loss valuation; gross notional and signed currency-leg exposure from live positions; approved currency concentration threshold; LiveEngine composition of atomic reservations/outcome callbacks across routes; accepted-entry broker history extraction/reconciliation/completeness; definitive rejection release integration; and concurrent final revalidation.

Also unfinished are reliable persisted EAT day-start equity recovery from actual MT5 history, session/news/spread/volatility/rollover providers and approved thresholds. Missing risk inputs must fail closed. The mandate sets spread and volatility caps as intentionally deny-all/missing until real broker evidence and explicit approved numeric thresholds are provided; no threshold may be invented. Currency concentration has no approved numeric cap; exposure may be reported but new entries depending on this control remain blocked.

## Data and broker boundaries

The MT5 adapter exposes typed account, symbol, position, pending-order, history-deal and broker-calculation snapshots; distinguish a failed broker query from an empty account. Use `get_all_positions()`/equivalent all-account evidence for risk, not bot-filtered `get_positions()`. Account identity changes disarm execution and require local reapproval. Exact broker symbol aliases must be verified; ambiguous mappings fail closed. Never silently modify/close manual or unmanaged positions.

Use UTC persistence with Africa/Dar_es_Salaam rendering and EAT daily rollovers. Store mandate digest and approval provenance. Keep credentials out of source, logs and chat. Preserve gateway authentication, callback denial, authorization state machine and release-latch security.

## Safe operating states and release

Required states: READ_ONLY, LIVE_DISARMED, SHADOW, PAPER, KILL_SWITCHED, FAULTED. Dar profile remains SHADOW with `execution.live_arming_enabled: false`. No broker orders have been sent. No Windows host or user MT5 terminal was available for this verification. Do not claim Windows/real broker results. Milestone 1 remains incomplete; do not begin Milestone 2 until implementation, deterministic tests, integration, and Windows verification criteria are satisfied or formally environment-blocked under release criteria.

## Future sequence

After risk and authorization gates are verified, continue with Windows local MT5 READ_ONLY integration, then Demo lifecycle verification only with explicit user authorization and without bypassing safety controls. Multi-symbol scanning, multi-agent orchestration, autonomous research scheduling/backtesting, out-of-sample/holdout audit, independent challenge, and promotion controls remain sequenced future work. Retain the permanent autonomous learning requirement recorded in the mandate and `docs/AUTONOMOUS_QUANT_RESEARCH_REQUIREMENTS.md`.

## Continuation update — 2026-12-13 (supersedes composition-gap snapshot above)

The current Dar LiveEngine composition constructs `LivePortfolioRiskAuthority` behind `require_local_authorization` and wires `evaluate_entry`, `reserve_entry`, `record_result`, and `release_entry` to the shared order manager. The authority uses the read-only identity/evidence adapter and durable ledger; the dispatch boundary invokes the final decision/reservation before mutation and retains unresolved outcomes for reconciliation. `portfolio_guard.py` contains the ledger migration/history reconciliation work, and the deterministic harness exercises evidence/policy denials, reservation/restart, broker-history reconciliation, and the no-mutation-on-denial boundary. Thus the prior statement that LiveEngine callbacks “are not composed” is stale; the implementation is now composed, but operational correctness is not certified by code inspection or selected tests alone.

Still unproven/release-blocking: complete 25-case acceptance coverage against all real route/restart/reconciliation edge cases, full repository pytest (current full run timed out with failures; first `-x` failure is CLI help-surface mismatch), full database-backed verification with an available service, all required market and broker evidence on actual Windows/MT5, and final end-to-end evidence freshness/completeness under a real account. Any unknown/timeout outcome remains reserved until broker history proves its outcome. No live mutation is permitted; SHADOW/READ_ONLY, `live_arming_enabled: false`, mutation deny-all remain invariant.

## Latest verification/latency update — 2026-12-13

A lightweight `nexus_scalp.news_context_contract` now supplies the exact news feature field tuple to both `model_generation.models.NewsContextSchema` and `features.schema_contract`, avoiding a transitive training-package import for schema hashing. Release health now checks for an artifact before importing torch-backed contract evaluation; this preserves the prior `no model artifact` warning while reducing cold status/version overhead. The smoke paper fixture accepts the optional correlation comment used by the common dispatcher. These are startup/schema/test-boundary improvements only; they do not establish sub-millisecond/low-latency broker execution or guarantee fill speed. Broker/server/network and terminal round-trip latency must be measured on the intended Windows host using permitted read-only probes; no production latency claim is made.

Latest test state: focused authority/dispatch/schema, CLI status/version, phase2 contract modules, and smoke-chain tests pass. Full pytest remains **INCOMPLETE** (latest fail-fast run timed out after 15 minutes near 4%; previous full run timed out with failures). No post-fix complete suite, active PostgreSQL service verification, or Windows/MT5 read-only run exists. Therefore implementation remains not release-ready and all trading/write gates remain locked.

A constrained mypy pass on five touched files returned no issues with imported modules skipped; unrestricted mypy timed out after five minutes. This does not certify the whole type graph. User-requested live execution has not been enabled; see current release lock in the test report and risk policy.

## Continuation correction — live-readback source isolation (2026-12-13)

The phase-2 live-readback tests must not infer “live” from a database created by test fixtures. `tests/contracts/phase2/conftest.py` now selects only an explicit `NSE_PHASE2_LIVE_AUDIT_DB` path or the known external Windows checkout path; it never falls back to the test's temporary SQLite. The API readback contract uses the same explicit override. The complete phase-2 test module set then exited 0 with explicit skips for unavailable external live DB/data. Thus the former empty model registry, missing promotion table, and missing governance schema were test-source misclassification, **not verified production defects**; nor is production correctness proven because no real live DB was available. Isolated audit DB precedence is covered separately by seven passing seam tests. 

Whole-suite collection discovered 13,389 tests in 190.90 seconds. A parallel whole-suite run was interrupted at ~7 minutes without test progress or a result summary; prior serial runs timed out at 15/30 minutes. The full suite remains INCOMPLETE. Diagnose slow collection/worker startup without suppressing or skipping tests. The database source is not a runtime integration claim. External PostgreSQL/live records, Windows/MT5, broker outcomes and performance remain NOT VERIFIED. Maintain SHADOW/READ_ONLY, the false arming latch, and deny-all real mutations.

### Composition correction and verification boundary

The older “Composition gaps” section above is superseded for the software seam: current Dar LiveEngine conditionally composes `LivePortfolioRiskAuthority` when local authorization is required, including shared dispatch decision, durable reservation, submit-result/release callbacks and history reconciliation; deterministic integration tests use instrumented read-only/fake adapters. This establishes code composition and selected local behavior, not production evidence or readiness. Actual Windows terminal identity, native account/position/history snapshots, broker-native valuation and transaction semantics, and the completeness/freshness of broker history have not been verified on MT5. Any missing/stale/unknown evidence must deny entry or retain reservation. Keep the release latch false and all real mutations deny-all until complete regression and Windows read-only evidence are available.

## Filesystem/test-runner diagnosis — 2026-12-13

Collection completes (13,389 tests, 190.90 s on the mounted tree; 135.571 s from local SSD). The “no progress” symptom came from a combination of quiet output/large test denominator and JuiceFS cold-read stalls: test workers and static tools were observed in `folio_wait_bit_common`; `.venv` is ~5.9 GiB against a 2-GiB mount cache. Running on local SSD eliminated the broad-scan timeout for Ruff, compileall and git diff; local unrestricted mypy completed 778 source modules with an explicit local typeshed path. Full test execution is now being observed serially with `-vv` on an isolated local snapshot, not hidden behind quiet progress output. Snapshot is diagnostic only; authoritative source and fixes remain in the repository.

A fail-fast serial run exposed a genuine adapter contract-test drift: gateway client includes an optional broker comment while the test's exact-key set omitted it. Test now asserts the comment field and safe default values; the complete adapter parity module passes. Risk-authority selection passed 84 deterministic tests. Do not infer actual MT5 validation from fake adapters. Current full serial run is still INCOMPLETE until final report.

## Gate provenance / missing-model correction — 2026-12-13

The default runtime gate previously minted a synthetic model at the configured champion path during service-graph construction. That could contaminate a real artifact path and let a later run misidentify test weights as a champion. This was removed. Default L4 now blocks with `MISSING_ARTIFACT` and exit 3, and no model file is created. An explicit test-only CLI option creates a deterministic bundle only inside the gate's disposable temp directory; report scope/status says `TEST_FIXTURE_CERTIFIED`, never champion evidence, and teardown deletes it. `tests/integration/test_runtime_gate_e2e.py` opts in explicitly; no MT5/broker adapter is used and the execution tripwire is zero.

The runtime gate now reads the body of health HTTP 503 responses and reports the actual `DEGRADED` verdict instead of `?`, rejecting inconsistent/unrecognized states. Full software composition L0-L9 passed in the test-fixture suite, while the real 70D champion artifact is absent and NOT VERIFIED. The 70D contract probe now has an explicit missing-private-artifact skip; no production substitute is generated. Full pytest is being rerun with visible serial progress; no full verdict yet.

### Offline model-distribution test authorization scope — 2026-12-13

`test_official_model_publish_download_install_ready` now provides a local test-only authorization prerequisite because `FirstRunCoordinator.download_official` correctly denies an unlinked test environment. The test asserts the prerequisite is invoked once. This fixture is explicitly not evidence of a real GitHub entitlement, live provider, champion model, or trading readiness. Production authorization code was not relaxed.
