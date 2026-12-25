# SECTION 17 — End-to-End System Validation and Release Readiness
## Defects, Repairs, Evidence and Release Decision (2026-12-24)

Repository: `/home/user/Dar-Quant-Desk/NexusTradingForexBot`
Revision: `c214c77cfc0c41da0b984fa1927036c1e6e285f5` (working tree, 115 uncommitted
files from audit repairs S02–S17; NO commit, push, deploy, LIVE activation or
order submission was made at any point).

**SECTION 17 STATUS: COMPLETE (3/3 clean circles after latest changes) —
overall verdict PARTIALLY VERIFIED; RELEASE READINESS: BLOCKED (external).**

---

## 1. Defects found and repaired this section

### S17-1 (MEDIUM, test isolation) — hotswitch E2E polluted the real user settings DB
- **Evidence:** `tests/e2e/test_download_ready_hotswitch_hotreload.py` built a real
  `LiveEngine` + web app whose route calls (actor `WEB_ALGO_TUNER`/`WEB_CONFIG`)
  persisted rows into `/home/user/.nexusscalpengine/databases/app_settings.db`:
  `execution.mode=SHADOW`, `model.model_artifact_path` pointing into a DELETED
  pytest tmpdir, plus algo/risk rows (~1700 settings_audit entries, timestamps
  matching pytest runs). Later `LiveEngine` boots re-bind `config.execution.mode`
  from that DB (`live_engine.py:1014-1030`, BUG-148), so the suite's own
  baseline `PAPER` assertion failed order-dependently (`test_mode_switch_paper_
  to_live_and_back:365`, observed in the first C2 run: 44 passed / 1 failed).
- **Repair:** settings DB isolated into the module's tmp dir for the whole
  fixture scope (`patch.object` on `nexus_scalp.settings.paths.settings_db_path`
  and `nexus_scalp.settings.service.settings_db_path`). File: the test itself.
- **Regression pins:** `tests/integration/test_section17_e2e_readiness.py::`
  `TestS17SettingsIsolation` (source pins on both repaired suites + fresh-DB pin).

### S17-2 (HIGH, safety-adjacent) — mandate-violating risk rows persisted in user settings DB and silently rehydrated
- **Evidence:** the same sandbox DB contained test-actor rows VIOLATING the
  owner risk mandate: `risk.max_aggregate_open_risk_pct=100.0` (mandate 0.75%),
  `risk.max_effective_portfolio_leverage=100.0` (mandate 2x),
  `risk.risk_per_trade_pct=1.0` (mandate 0.25%), `risk.daily_loss_budget_pct=2.0`
  (mandate 1%), `risk.max_entries_per_eat_day=2147483647`, `risk.risk_day_timezone=UTC`
  (mandate Africa/Dar_es_Salaam). Provenance proven via `settings_audit`
  (actor=`web`, source=`WEB_ALGO_TUNER`, timestamps = pytest runs).
  `LiveEngine` rehydrates runtime config from this DB at boot
  (`runtime_config.rehydrate(PersistentConfigStore(...))`, `live_engine.py:954`)
  — an engine boot on this machine would have inherited weakened risk limits
  sourced from TEST pollution (§5 "inspect effective runtime settings, not just
  YAML defaults").
- **Repair (no limit change; restoration of defaults):** (a) all 52 rows removed
  from the sandbox `app_settings.db` after provenance verification (52→0; the
  mandate-resolved defaults in `configuration/config.py:127-155` are thereby
  effective again); (b) the second proven writer,
  `tests/integration/test_runtime_config_api.py`, now isolates the settings DB
  per test (same patch seam); (c) regression pins added
  (`TestS17MandateAndBootSafety`): mandate effective table
  (0.25 / 1.0 / 5.0 / 0.75 / 2.0 / 3 / Africa/Dar_es_Salaam), fresh
  `RiskConfig()` defaults == mandate values, boot defaults `PAPER` +
  `live_arming_enabled=False` + `require_local_authorization=False`.
  **Structural observation queued for owner (D-O6, report-only):** persisted
  WEB_ALGO_TUNER/WEB_CONFIG risk values are rehydrated WITHOUT a mandate-floor
  validation; 13 further LiveEngine-constructing test files were identified as
  unisolated (they were not observed writing; only the two proven writers were
  patched). Recommend: mandate-floor guard at rehydrate time + a global
  conftest guard against writing the real user settings DB. NOT implemented —
  runtime limit enforcement is an owner decision (standing rule).

### S17-3 (MEDIUM, time-of-day test defect) — BUG-140 E2E closed-loop demo failed deterministically 19:30–22:30 UTC nightly
- **Evidence:** clean circle 3 failed in
  `tests/integration/test_end_to_end_closed_loop_bug140.py::`
  `test_complete_evidence_loop_0_to_100` (passed in circles 1–2 at ~19:0x UTC;
  deterministic failure standalone at 19:38 UTC, 3/3). Root cause chain:
  the proposal pins `generated_at=outside_maintenance_utc(now)`
  (BUG-264 follow-up) which ADVANCES +180 min whenever real now is inside the
  buffered nightly maintenance window (19:30–22:30 UTC); the decision therefore
  carries `decision_timestamp = now+3h`, while Stage 12 passed
  `outcome_timestamp = now+5min` — the ledger correctly enforced causality
  (`outcome_timestamp >= decision_timestamp`) and emitted
  `CAUSALITY_REJECTED outcome precedes decision`, so the outcome never merged.
  NOT a production defect — a test that fails every night inside the window.
- **Repair:** Stage 12 outcome anchored to its own decision
  (`proposal.generated_at + 5min`) + bounded deterministic read-after-write wait
  (10 s, `ledger.flush_pending()` + poll) instead of a single `queue.join()`.
  3/3 green inside the previously failing window. **Note:** this very likely
  explains the two unidentified cold-run `tests/integration` flakes disclosed in
  the S16 register (that run executed inside the same nightly window) — recorded
  as probable root cause, not retro-verified.

## 2. C1 — integrated pipeline handoff map (evidence pointers)

Operational pipeline `MT5 → Complete Broker Catalogue → Dynamic Instrument
Scheduler → Per-Instrument Market Context → Features → Compatible Strategies →
Model/Inference → Signal Policy → Central Risk Engine → OrderManager →
Authorised Execution Boundary → Broker Reconciliation → Position Management →
Monitoring`:

| Leg | Production seam (file) | Evidence |
|---|---|---|
| boot/mode/config | `cli/engine_boot.py` (paper default; LIVE confirm + `--yes`+json) | `test_bug232_launcher_mode_persistence`, `test_launcher_paper_boundary_bug212` (gate, green) |
| broker catalogue | `application/live/multi_scanner.py::discover` / `FixtureCatalog` seam | S17 chain tests 1–2 + S13 suites (gate, green) |
| dynamic scheduler/universe governance | `application/live/scanner_integration.py::govern_universe/scan_and_feed` | S17 chain tests 2–3 + `test_universe_scanner_scheduling` (E1–E11, green) |
| per-instrument contexts | `scan_and_feed` → `_process_tick_pipeline` | S17 chain test 3 (11 independent contexts, green) |
| features/strategies/model/policy | 70D contract + warmup + signal pipeline | `test_runtime_gate_e2e` subprocess chain (10 tests, green, ×3) |
| central risk | `risk/risk_engine.py::evaluate_proposal` | S17 chain test 4 + kill-switch/deny injection test 8 (green) |
| OrderManager boundary, NO live submission | `execution/local_authorization.py` deny-all adapter | S17 chain test 5 + `test_section14_security_boundaries` (green) + runtime gate `execution_seam_calls == 0` |
| broker reconciliation / position mgmt | recon/lifecycle suites | in S16 gate ×3 (green) + S17 gate recovery/persistence files (green) |
| monitoring/dashboard/persistence/restart | health truth + incidents + DB portability + restart recovery | `test_health_runtime_truth`, `test_incidents`, `test_database_portability`, `test_learning_restart_recovery`, `test_acid_worker_survival` (green ×3) |

Research pipeline `Research Agent → Grok API → Proposal → Review → Candidate →
MT5 data → Backtest → OOS → Walk-Forward → Decision → Registry`: pipeline
machinery exists and is integration-tested offline
(`test_end_to_end_closed_loop_bug140` stages 1–15 incl. discovery/backtest/OOS/
walk-forward/registry; `test_research_api`; `test_section12_grok_research`),
but its two EXTERNAL legs are unavailable here: authenticated Grok API
(no `XAI_API_KEY`; verified 0 XAI/Grok env vars) and authentic MT5 historical
data (no terminal). → **Grok integration: BLOCKED (external).**

## 3. C2 — consolidated executed evidence (all OFFLINE-labelled)

- `tests/integration/test_section17_e2e_chain.py` (NEW, 8 tests): labelled
  fixture catalogue of 12 symbols across FX (EURUSD, GBPUSD, USDJPY, AUDUSD,
  USDZAR), metals (XAUUSD, XAGUSD), indices (US30, NAS100), crypto
  (BTCUSD, ETHUSD) + 1 structurally bad symbol (trade_mode 0) → discovery sees
  the FULL catalogue (12/12 registry rows), bad symbol rejected WITH explicit
  reason, never stalls or vanishes; `govern_universe` admits multi-asset
  universe (no nine-pair/XAU-only limit), writes back `execution.enabled_symbols`
  and injects the policy symbol gate; `scan_and_feed` builds 11 independent
  per-instrument tick contexts; real `RiskEngine(RiskConfig())` mandate-config
  approves a sound proposal (volume>0, SL+TP set) and denies under kill switch
  and under micro-account margin stress; gated `LocalAuthorizationAdapter`
  denies EVERY broker mutation in SHADOW and unarmed LIVE with the inner broker
  object never touched (reads pass) — **no live order anywhere**.
- `tests/integration/test_runtime_gate_e2e.py` (10 tests): canonical
  `scripts/ci/runtime_gate.py` executed as real subprocess — full chain
  runtime→DB→model→features→synthetic→70D→inference→regime→policy→risk→
  SIMULATED execution proposal→health→shutdown with `execution_seam_calls == 0`
  (no-order guarantee) — green in every circle.
- E2E batch (6 files, initial C2 run): 45 passed, 1 skipped after S17-1 repair
  (runtime gate e2e, smoke chain 15, hotswitch/hotreload, closed loop bug140,
  experience boundary, system integration boundaries).
- User settings DB pollution check after every circle: **0 rows** (isolation
  proven over 3 full gate runs + 3 fast-suite runs).

**Broker catalogue count (authentic): NOT AVAILABLE — no MT5 terminal/account on
this sandbox → BLOCKED.** The 12-symbol fixture catalogue above is labelled
OFFLINE evidence of the machinery, never broker data. Per-instrument states
(DISCOVERED…REJECTED_WITH_REASON) were exercised offline (see above).

## 4. C3 — independent failure injection

Executed (all green, in gate ×3 unless noted): catalogue mutation mid-flight
(add SOLUSD / retire NAS100 followed dynamically without restart — S17 chain);
one bad symbol in catalogue (explicit rejection reason, universe intact);
market-data outage on 3 of 12 symbols (healthy symbols keep flowing, registry
intact); AI provider DB failure (`test_ai_providers_db_failure`); risk denial +
kill switch + margin stress (S17 chain test 8); persistence/DB
(`test_database_portability`, PG arm skipped env); dashboard/health truth
(`test_health_runtime_truth`); restart/recovery (`test_learning_restart_recovery`,
`test_acid_worker_survival`, `test_incidents`); startup/mode boundary
(`test_bug232_launcher_mode_persistence`, `test_launcher_paper_boundary_bug212`);
chaos: `tests/acceptance/test_lifecycle_chaos.py` is a 6-line shim to the
operator script `scripts/manual/lifecycle_chaos.py` (542 lines, Windows-path
oriented, not pytest-collected) — inspected, NOT executed against any terminal
(no MT5 here); its unit-level pins were executed via the suites above.

## 5. Clean-circle records (S17 gate = 23 files, `/home/user/tmp/s17_gate_files.txt`)

| Run | Result |
|---|---|
| circle 1 (junitxml) | **414 tests, 0 failures, 0 errors, 11 skipped**, rc=0 |
| circle 2 (junitxml) | **414 tests, 0 failures, 0 errors, 11 skipped**, rc=0 |
| circle 3 (junitxml) | **414 tests, 0 failures, 0 errors, 11 skipped**, rc=0 |
| fast suite `tests/fast_suite.txt` ×3 | **313 tests, 0 failures, 2 skipped** each, rc=0 |

Disclosures: an earlier attempt at circle 3 in the same shell invocation was
OOM-killed (rc=137) — re-run alone and recorded above; two earlier rc=0 runs
precede these three (summary lines lost to output buffering; junitxml adopted
for deterministic counts). Skips (11): 8 × PostgreSQL CI arm
(`NSE_PG_TEST_URL` not set), 3 × artifact/Windows-conditional skips inside
launcher/portability files — environmental, listed in run output. First C2 run
(44/1/1) and failed circle 3 (bug140) are the defect discoveries S17-1/S17-3 —
counter reset each time, per mandate.

## 6. Mandate compliance snapshot (§5/§7)

Effective risk configuration resolved by `resolve_risk_mandate()` (pinned):
0.25%/trade, 1% daily loss, 5% drawdown, 0.75% aggregate open risk, 2x leverage,
3 concurrent positions, Africa/Dar_es_Salaam day. KNOWN DIVERGENCE (pre-existing,
owner-queued): mandate text says 30 entries/instrument/EAT day + 10,000 total
ceiling; repo effective values are 2 and 6 (documented in `MANDATE_DIVERGENCES`;
pin asserts current documented table, does not approve it). Boot defaults
pinned: PAPER, `live_arming_enabled=False`; broker mutations deny-all in SHADOW
and unarmed LIVE (pinned + runtime-gate `execution_seam_calls==0`). No order
(demo or live) was submitted during the audit; no commit/push/deploy; HEAD
unchanged `c214c77`.

## 7. Acceptance verdicts (mandate §17, items 1–8)

1. **Complete broker discovery + scanning with catalogue count + per-instrument
   evidence — BLOCKED (external: no MT5 terminal/account); OFFLINE machinery
   PARTIALLY VERIFIED** (12-symbol fixture catalogue, states, reasons).
2. **Data/analysis/signal states reconcile across scanner/strategies/dashboard —
   PARTIALLY VERIFIED** (offline integration evidence: chain test,
   `test_section13_state_reconciliation`, smoke chain, health truth).
3. **Risk-approved proposals reach gated OrderManager path WITHOUT live order
   submission — VERIFIED (offline; deny-all + execution_seam_calls==0);
   real-broker leg BLOCKED.**
4. **Grok request/proposal/research/test evidence — BLOCKED (external: no
   XAI_API_KEY; 0 Grok env vars verified; no provider response invented).**
5. **Position/persistence/restart/reconciliation tests pass — VERIFIED
   (integration suites green ×3; PG arm skipped environmentally).**
6. **All sections three clean circles after latest code changes — VERIFIED
   (S17: 3/3 after S17-1/2/3 repairs; S13–S16 circles preserved; S17 repairs
   are test-only and covered by this gate which includes their suites).**
7. **No unresolved Critical/High issue, safety breach, fabricated result or
   false release claim — PARTIALLY VERIFIED** (S17-2 HIGH repaired; residual
   documented: D-O6 rehydrate mandate-floor guard = owner decision; 13 further
   unisolated test files identified, not all patched — none observed writing).
8. **Release-readiness decision: BLOCKED (external).** Mandatory external
   verification absent: no MetaTrader 5 terminal/broker account (authentic
   catalogue, scanning, execution-boundary-with-real-broker, reconciliation)
   and no Grok API credential. Internal evidence is green and safety posture is
   intact, but per mandate §17 the release decision cannot be PASS.

## 8. Changed files (S17, uncommitted)

- `tests/e2e/test_download_ready_hotswitch_hotreload.py` — S17-1 settings-DB isolation.
- `tests/integration/test_runtime_config_api.py` — S17-2 settings-DB isolation.
- `tests/integration/test_end_to_end_closed_loop_bug140.py` — S17-3 decision-anchored outcome timestamp + bounded wait.
- `tests/integration/test_section17_e2e_readiness.py` — NEW (6 pins).
- `tests/integration/test_section17_e2e_chain.py` — NEW (8 tests, C2 chain + C3 injections).
- `docs/audit/section17/defects_and_repairs.md` — this register.

## 9. Unresolved risks / external blockers

BLOCKED (external): MT5 terminal+account; XAI_API_KEY/Grok network.
Queued for owner: D-O6 (rehydrate mandate-floor validation + global test
settings-DB guard); risk mandate text-vs-effective divergences (2/6 vs
30/10,000); S08-1 mandate digest; D-O5 advisory-vs-blocking; dual account
fingerprint schemes; S13-3 audit-DB source. Limitations: PostgreSQL/Windows
arms skipped; no coverage metrics produced; lifecycle chaos operator script not
executed (no terminal); "3/3" attests the listed gate, not the full 5,292-test
critical manifest.
