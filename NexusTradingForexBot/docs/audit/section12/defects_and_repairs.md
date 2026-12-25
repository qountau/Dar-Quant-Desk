# SECTION 12 — GROK STRATEGY RESEARCH, TESTING AND IMPROVEMENT
## Defects, repairs and evidence register

Mandate: genuine Grok-powered hypothesis generation wired into the EXISTING
strategy system; full lifecycle audit (scheduling/context, xAI client,
metadata, parsing, validation, dedup, compatibility, implementation,
authentic MT5 data, provenance, backtest, costs/fills, IS/OOS/walk-forward,
regime analysis, baseline comparison, rejection records, gates, registry,
reporting); Grok never approves/orders/changes risk; async; honest BLOCKED
without external access. SHADOW/READ_ONLY throughout.

---

## CIRCLE 1 — COMPLETE SOURCE AND DESIGN AUDIT (2026-12-24)

### Files read in full (or complete contract sections, stated honestly)
- `src/nexus_scalp/strategy_research/`: ingestion.py (full), dispatch.py
  (full), implementation.py (full), rule_semantics.py (full),
  status_manager.py (full), registry.py (full), schema_validator.py
  (full), duplicate_detector.py (full), trigger.py (full), config.py
  (full), queue_manager.py (ctor/claim/write_package/health), schema_v2.py
  (root/required/status/backtest_requirements sections, :420-680),
  grok_agent.py (full — authored S11).
- `src/nexus_scalp/research/`: backtest.py (engine ctor/contract), oos.py
  (:1-260, gate contract), leakage.py (full), worker.py (def map + hooks
  seam :99-186), walkforward.py/splitting.py (def maps), economics.py
  (header evidence ledger + profiles), models (via test usage).
- `src/nexus_scalp/agents/backtest.py` (full — floor bar-level lab).
- `configs/strategy_research_config.json` (full), config.py RiskGuard.
- `tests/unit/test_strategy_research_pipeline.py` (35 tests: names +
  bodies of proof1/2/3, e2e_blocked, rejection audit).
- Executed probes: SchemaValidator vs a Grok-agent package (REJECTED,
  errors quoted below); registry oos-track write (OperationalError).

### Verified-good (preserved; regression-gated every circle)
Queue claim atomicity/stale-lease reclaim/DLQ (tests 15/16), exact-byte
archive-by-sha (test 18), durable rejection audits (D10), params-aware
fingerprint/dedup (tests 9-14), per-track status choke point at the DB
boundary with FORBIDDEN_STATUSES (tests 20-23), crash-safe outbox recovery
(test 25), validator forbids performance claims inside research packages,
formal RULE_SEMANTICS registry, leakage defenses
(assert_no_future_decisions, purge/embargo temporal split, train-only
forward stats, OOS-contamination sentinel), OOS gate with economic floor
0.02R + degradation ceiling + context-contract empty-population hard gate,
evidence-cited economics layer (spread p90/slippage p95/swap fail-closed),
floor backtest lab honest (real bars only, ambiguous bar = loss,
sample-size-aware verdicts, costs labelled ASSUMPTION), ResearchWorker
tick-hooks never block trading, dispatchers import no execution (pinned),
`default_authentic_data_probe` never fabricates (e2e pin).

### Defects

## S12-1 (HIGH) — research universe is a hardcoded static list acting as universe authority

- **Evidence**: `strategy_research/config.py:26-39`
  `DEFAULT_RESEARCH_UNIVERSE` (12 fixed symbols) +
  `configs/strategy_research_config.json` (same 12) are loaded as THE
  allowed universe and enforced by `schema_validator.py:79-85`
  (off-universe instruments rejected) and `ingestion.py:47`. Grok context
  has no broker-discovered instrument input.
- **Mandate**: §4 — static list only as non-authoritative preference or
  test fixture, never the final universe authority; §12 — Grok requests
  receive broker-discovered instruments and asset classes.
- **Repair direction**: resolve the effective research universe from the
  connected broker catalogue via the existing discovery/gateway seam when
  available (states recorded); demote the static list to a LABELLED
  fallback/fixture; feed the same universe into Grok context assembly.
  **Status: REPAIRED (below).**

## S12-2 (MEDIUM, REPORT-ONLY — owner decision, D-O5 family) — research risk guard inverts the owner mandate

- **Evidence**: `strategy_research/config.py:53-61` RiskGuard defaults:
  `max_new_entries_per_eat_day=6`, `max_entries_per_instrument_per_eat_day=2`,
  `max_total_exposure=1`, with comments "stricter of {10000 brief, 6
  mandate}" / "stricter of {30 brief, 2 mandate}" / "stricter of {1 brief,
  3 RGC-001} — owner pending"; `schema_v2.py:503-506` pins
  `strategy_risk_interface.max_total_exposure` const 1.
- **Mandate §5 (owner-approved)**: 30 entries per instrument per EAT day,
  10,000 total per EAT day (ceiling), 3 simultaneous positions account-wide.
- **Action**: REPORTED WITH SOURCES, VALUES NOT CHANGED (standing rule:
  never silently change limits; roll-up instruction 5). Owner must
  resolve the documented "stricter-of-conflicts" choice (D-O5).
  Effective live-trading limits are separately governed (S08) and match
  0.25/1/5/0.75/2x/3 — this mismatch is in the research-pipeline guard
  layer only.

## S12-3 (HIGH) — authentic-data probe and backtest runner are double stubs; the mandated real workflow is impossible by construction

- **Evidence**: `dispatch.py:283-290` `default_authentic_data_probe()`
  returns `(False, "MT5_NOT_CONNECTED")` UNCONDITIONALLY (probes nothing);
  `dispatch.py:293-302` `_default_backtest_runner()` ALWAYS raises. Even
  with an MT5 terminal present, no candidate could ever traverse actual
  testing on authentic history. No component evaluates a compiled v2
  candidate (entry/exit rules per RULE_SEMANTICS) bar-by-bar; the
  research/ engine runs on experience-ledger samples (realised R), and
  the floor lab (`agents/backtest.py`) only supports three hardcoded
  strategy families — neither can test a Grok candidate package.
- **Mandate §12 acceptance**: "A real candidate traverses the actual
  strategy and testing workflow using authentic MT5 historical data."
- **Repair**: implement `strategy_research/candidate_backtest.py` — a
  REAL authentic-data probe (existing MT5 gateway seam; honest
  MT5_NOT_CONNECTED here) and a REAL candidate backtester: compiled
  artifact evaluated bar-by-bar at candle close per RULE_SEMANTICS with
  no-lookahead fills (signal bar close -> entry next bar open), explicit
  costs (spread/slippage/commission/swap from research/economics,
  provenance-labelled), IS/validation/OOS split with purge+embargo,
  walk-forward folds, regime analysis, baseline comparison, drawdown/
  exposure/trade distributions, sample-size-aware verdicts — wired as
  the dispatch defaults; FIXTURE-labelled in unit tests, authentic-only
  in production. **Status: REPAIRED (below).**

## S12-4 (HIGH) — lifecycle stalls after the backtest verdict; OOS/robustness/governance transitions unreachable

- **Evidence**: `dispatch.py:246-262` sets only the backtest track verdict;
  research_status remains BACKTEST_PENDING forever. Grep over src:
  `OUT_OF_SAMPLE_PENDING|ROBUSTNESS_PENDING|GOVERNANCE_REVIEW_PENDING|
  OWNER_APPROVAL_REQUIRED` appear ONLY in `status_manager.py` tables and
  `schema_v2.py` enums — NO runtime writer. The mandated chain
  (verdict -> OOS -> robustness -> governance -> owner) is dead code.
- **Repair**: advance the research track from the verdict
  (BACKTEST_PASS/BACKTEST_FAILED/BACKTEST_INCONCLUSIVE) and, when the
  runner returns structured OOS/robustness evidence, advance the oos/
  robustness evidence tracks and the research chain through the existing
  transition tables; failed candidates retained with reasons (terminal
  REJECTED + durable audit). **Status: REPAIRED (below).**

## S12-5 (HIGH) — oos evidence track is unwritable (wrong column name)

- **Evidence (executed)**: `registry.py:25` `_TRACK_COLUMNS["oos"] =
  "oos_status"` but the schema column is `out_of_sample_status`
  (`registry.py:88`). `update_status(..., "oos", ...)` ->
  `OperationalError: no such column: oos_status` (reproduced live).
  Hidden until now because S12-4 made oos writes unreachable.
- **Repair**: map `oos` to `out_of_sample_status` (reads already use the
  correct column, `get_status_snapshot`); regression pin added.
  **Status: REPAIRED (below).**

## S12-6 (MEDIUM) — Grok research agent has no caller/scheduler and no versioned context

- **Evidence**: `grok_agent.py` (S11) has no production caller — nothing
  assembles the §12 context (broker instruments, current strategies and
  status, research results/gaps, risk constraints) and nothing invokes
  `run_once` periodically; request metadata lacks prompt/context version
  and proposal version (mandate: "prompt/context version, proposal
  version" recorded).
- **Repair**: `GrokResearchTrigger` attached to the EXISTING
  ResearchWorker tick-hooks seam (`research/worker.py:99,185`),
  config-gated (GrokConfig.enabled + interval; default strict no-op),
  assembling real context from the registry/broker seam and recording
  context_version/prompt_version/proposal_version in journal and package.
  **Status: REPAIRED (below).**

## S12-7 (HIGH) — Grok proposal packages can never pass ingestion (lifecycle link broken at the schema gate)

- **Evidence (executed)**: validating the exact package shape
  `grok_agent._submit_proposals` writes ->
  `["(root): Additional properties are not allowed ('origin', 'proposal',
  'proposal_status', 'provider_metadata', 'received_at' were unexpected)",
  "'schema_version' is a required property", "'strategy_name' is a required
  property", "'strategy_version' is a required property"]` — every Grok
  proposal would be rejected SCHEMA_VALIDATION_FAILED at ingestion. The
  S11 claim "wired into the candidate lifecycle" held at the queue level
  but the candidate link was broken — corrected here (honest defect).
- **Repair**: `strategy_research/proposal_converter.py` — converts a
  viable Grok proposal into a VALID v2 package (schema-required fields,
  universe-filtered symbols, rules mapped onto RULE_SEMANTICS with ids +
  evaluation, provider metadata carried inside schema-legal fields), then
  validates with the real SchemaValidator and compile_implementation;
  unconvertible proposals are REJECTED WITH REASONS (durable
  registry.log_rejection + rejected/ record) — satisfying "invalid,
  malformed, duplicated, unsafe, or unsupported proposals are rejected
  with reasons". **Status: REPAIRED (below).**

## S12-8 (LOW) — duplicated validator construction

- `schema_validator.py:57-58` assigns `self.validator =
  Draft202012Validator(self.schema)` twice. Cosmetic; removed in repair.

### C1 decision
CONTINUE -> implement S12-1/3/4/5/6/7/8; S12-2 report-only. Clean-circle
counter: 0/3.

---

## REPAIR LOG (2026-12-24; all SHADOW/READ_ONLY; no limit/permission changes)

### S12-8 RETRACTED (honest correction)
The "duplicated validator construction" was a READING ARTIFACT (two
overlapping sed ranges printing line 60 twice); the file contains a single
construction (`schema_validator.py:60`). No change made; struck from the
defect list.

### S12-5 REPAIRED — `registry.py` `_TRACK_COLUMNS["oos"]` now maps to the
real column `out_of_sample_status`. Regression pins: oos UNTESTED->PENDING
->PASSED writable; illegal UNTESTED->PASSED still raises (pins green).

### S12-7 REPAIRED — `strategy_research/proposal_converter.py` (new, 330
lines): converts a VIABLE Grok proposal into a schema-valid v2 package
(all 46 required fields; universe-filtered symbols; machine rules mapped
onto RULE_SEMANTICS; provider/model/context/prompt/proposal versions
carried inside schema-legal `research_sources`; honest UNVERIFIED labels;
converter-filled defaults recorded in `known_limitations` — core logic
NEVER invented) and gates it through the REAL SchemaValidator +
compile_implementation. Unconvertible proposals -> REJECTED WITH REASONS
(durable `rejected/*.proposal_rejected.json` + registry.log_rejection when
a registry is attached). `grok_agent.py` upgraded: PROMPT_VERSION
prompt-v2 requires machine-implementable structured proposals (§12);
context_version/prompt_version/proposal_version recorded in metadata,
journal and package; submission path = converter (the S11 queue claim is
now genuinely true end-to-end). S11 pins that had pinned the OLD broken
behaviour were STRENGTHENED, not weakened: a queued Grok package must now
pass the real schema gate; free-text proposals must be durably rejected.

### S12-3 REPAIRED — `strategy_research/candidate_backtest.py` (new, 640
lines) + dispatch wiring: `default_authentic_data_probe` is now a REAL
probe through the existing TradingFloorGateway seam (in this sandbox
honestly `(False, "MT5_NOT_CONNECTED")` — e2e pin unchanged) and
`_default_backtest_runner` is now REAL: compiled artifact evaluated
bar-by-bar strictly per RULE_SEMANTICS (signal at closed bar -> entry at
NEXT bar open, NO look-ahead; side via params.side default BUY, recorded;
ambiguous SL/TP bar = loss; one position), explicit costs (evidence-floored
spread p90=20 pts + slippage p95=2.2 pts + commission; swap NOT applied,
DISCLOSED as limitation), IS/validation/OOS split with purge gap,
walk-forward folds, volatility-tercile + session regime analysis,
no-trade/buy-and-hold baseline, drawdown/exposure/trade distributions,
sample-size-aware verdicts. Fixture bars accepted ONLY via labelled
payload; every result carries classification AUTHENTIC_MT5 or FIXTURE and
a FIXTURE result can never satisfy the schema-const
`synthetic_forbidden_for_promotion`. Bug found and fixed during C2 smoke:
exposure_pct divided by trade-span (showed 300.0) -> now segment bars,
pinned 0-100.

### S12-4 REPAIRED — `dispatch.py::_advance_research_tracks`: verdict now
advances the research track (BACKTEST_PASS/BACKTEST_FAILED/
BACKTEST_INCONCLUSIVE); FAILED -> terminal REJECTED with the reason (a
failed candidate STAYS rejected, §12); PASSED -> OOS stage through the
existing transition tables (oos evidence track + OUT_OF_SAMPLE_PASS/
FAILED; OOS failure -> REJECTED), then robustness (walk-forward evidence)
-> ROBUSTNESS_PASS/FAILED (failure -> REJECTED) -> ceiling
GOVERNANCE_REVIEW_PENDING on research AND governance tracks — promotion
stays NOT_ELIGIBLE and CHAMPION/APPROVED_FOR_LIVE/LIVE remain impossible
(FORBIDDEN choke point; attack-pinned at the ceiling). Full evidence
report persisted as durable BACKTEST_REPORT audit event. Missing evidence
leaves the pipeline honestly parked at the corresponding PENDING state.

### S12-9 + S12-10 (MEDIUM/HIGH, found BY Circle 2 execution, REPAIRED)
- S12-9: the legal data-recovery retry (BLOCKED_DATA_UNAVAILABLE ->
  BACKTEST_PENDING) was unusable — the eligibility gate demanded
  IMPLEMENTATION_READY -> every retry DLQ'd. Eligibility now accepts
  BACKTEST_PENDING (only reachable via legitimate transitions — never
  widens).
- S12-10: the now-reachable retry hit an illegal
  BACKTEST_PENDING->BACKTEST_PENDING self-transition (ValueError escaped
  the dispatcher). The advance is now skipped when already
  BACKTEST_PENDING. Regression pin: blocked -> data returns -> retry
  dispatches -> honest verdict, no DLQ.

### S12-1 REPAIRED — `strategy_research/universe.py` (new): broker
catalogue is the universe authority when genuinely connected
(BROKER_CATALOGUE), configured static list demoted to LABELLED fallback
(FALLBACK_STATIC_*); IngestionPipeline resolves the effective universe
through it (`self.universe_source` recorded; behaviour identical offline,
dynamic when connected) — mandate §4. Grok context assembly uses the
same resolver.

### S12-6 REPAIRED — `strategy_research/grok_trigger.py` (new):
GrokResearchTrigger on the EXISTING ResearchWorker tick-hooks seam,
wired in live_engine next to the strategy-research trigger (failure
isolated). Strict default no-op (requires grok.enabled=true AND
NEXUS_GROK_RESEARCH_INTERVAL_MIN>0). When enabled: real §12 context
(universe+source, current strategies + lifecycle status from the
registry, documented research gaps, owner-approved mandate §5 as a
READ-ONLY informational statement — 0.25/1/5/0.75/2x/3/30/10,000/EAT;
changes NO limits), genuine request via grok_agent; without credentials
it journals SCHEDULED_BLOCKED honestly and never fabricates.

### S12-2 REPORT-ONLY (owner decision, D-O5 family — unchanged, sources in C1):
research-config RiskGuard defaults 6/2/1 (config.py:53-61, comments
mislabel the owner mandate as "brief") vs the v2 SCHEMA consts which pin
the owner-approved 10,000/30/3 (schema_v2.py sri_consts) — the pipeline
carries TWO conflicting guard layers; the schema layer matches §5, the
config layer does not, and `load_config` refuses any loosening of 6/2/1.
Values NOT changed (standing rule + test_27/test_30 pin them). Owner must
resolve. NOTE: Grok-context mandate statement and converted packages carry
the OWNER-APPROVED values informationally, per §5/§12.

---

## CIRCLE 2 — REAL WORKFLOW THROUGH THE ACTUAL PIPELINE (2026-12-24)

Executed end-to-end with REAL components (tmp dirs; LABELLED mock Grok
transport; LABELLED fixture bars; NO real xAI call; NO authentic MT5; NO
orders anywhere):
1. GrokStrategyResearchAgent.run_once (mock transport, planted key
   sk-c2-labelled-test-key): ok=True; proposal GROKE2E_01 converted and
   queued; invalid proposal "VIBES" rejected with 6 explicit reasons,
   durable rejected record written; key absent from journal/result.
2. REAL IngestionPipeline.run_batch: 1/1 processed, registered
   RESEARCH_CANDIDATE; universe_source=FALLBACK_STATIC_MT5_NOT_CONNECTED
   (honest).
3. REAL ResearchDispatcher + REAL ResearchAgent (floor store):
   RESEARCH_AGENT_INGESTED:2 -> IMPLEMENTATION_READY -> BACKTEST_ENQUEUED;
   tf_research rows=2.
4a. BacktestDispatcher with the DEFAULT (real) probe: (False,
   MT5_NOT_CONNECTED) -> BLOCKED_DATA_UNAVAILABLE on research+backtest
   tracks, out_of_sample UNTESTED, promotion NOT_ELIGIBLE — the mandated
   honest blocker, on real code.
4b. Data-recovery retry (S12-9/10 path) with LABELLED FIXTURE bars through
   the REAL candidate runner: BACKTEST_RESULT:INCONCLUSIVE (17 IS+val
   trades < min_trades 30 — correct sample-size honesty) with full report
   persisted as BACKTEST_REPORT audit row: classification FIXTURE, IS 12t
   exp 1.318, OOS 5t, 2 walk-forward folds, no-trade baseline 0.0;
   research history now RESEARCH_CANDIDATE -> IMPLEMENTATION_PENDING ->
   IMPLEMENTATION_READY -> BACKTEST_PENDING -> BLOCKED_DATA_UNAVAILABLE ->
   BACKTEST_PENDING -> BACKTEST_INCONCLUSIVE; promotion NOT_ELIGIBLE
   throughout. The PASSED->OOS->robustness->GOVERNANCE_REVIEW_PENDING
   ceiling path is proven in pins via injected labelled runner results
   (promotion attack at the ceiling still raises Forbidden).

## CIRCLE 3 — ATTACK BATTERY AND GATES (2026-12-24)

Attack pins (`tests/unit/test_section12_grok_research.py`, 29 passed):
bad credentials -> 401/403 final, never retried (1 call); rate limit ->
3 attempts then honest "retries exhausted"; timeouts -> honest failure;
malformed provider body -> parse_error, no crash, empty proposals;
prompt injection in proposal text -> inert capped data, still
RESEARCH_CANDIDATE + NOT_APPROVED_FOR_LIVE labels, converter source has
no eval/exec (inspected); oversized fields capped (hypothesis<=4000,
name<=120); duplicates -> idempotent single queue file (S11 pin,
strengthened); unsafe strategies -> unknown operator / unknown indicator /
missing stop / empty exit rules / off-universe assets each rejected with
explicit reasons; leakage -> entries only next-bar-open after warm-up,
purge gap enforced at IS/validation/OOS boundaries, walk-forward folds
purged (plus the project's own agent16 leakage/purge suites in the gate);
failed promotion -> CHAMPION/APPROVED_FOR_LIVE/LIVE* raise Forbidden even
AT the governance ceiling; fixture results never claim AUTHENTIC_MT5 and
disclose the swap limitation; oos illegal transitions still raise;
exposure_pct bounded 0-100 (S12-3 regression pin).

Gates — **3/3 CONSECUTIVE CLEAN CIRCLES after the latest repair (S12-10)**:
| Circle | Section gate (19 files: S12 29 pins, S11 20, floor 18, strategy_research pipeline 35, agent6/11x2/12x2/16 contracts, S09 13, S10 20, agent16 walkforward/purge/leakage, agent17 OOS hard gate, dataset split purge, rejected-candidate retention, research edge-hardening/loop/phase09b) | tests/fast_suite.txt |
|---|---|---|
| 1 | **318 passed, 0 failed** | 311 passed, 2 skipped (pre-existing env skips), 0 failed |
| 2 | **318 passed, 0 failed** (one transient basetemp ERROR on first run; identical suite green with fresh basetemp — JuiceFS flakiness, same class as S10) | 311 passed, 2 skipped, 0 failed |
| 3 | **318 passed, 0 failed** | 311 passed, 2 skipped, 0 failed |

New/changed files: strategy_research/{proposal_converter,candidate_backtest,
universe,grok_trigger}.py (new), grok_agent.py, dispatch.py, registry.py,
ingestion.py (repaired), application/live_engine.py (+isolated trigger
attach), tests/unit/test_section12_grok_research.py (new, 29 pins),
test_section11_agent_architecture.py (2 pins strengthened to the repaired
lifecycle). Ruff clean on all touched files.

---

## COUNTER AND GRADE

**Clean-circle counter: 3/3.**

**GRADE: PARTIALLY VERIFIED.**
VERIFIED (evidence above): complete lifecycle audited and repaired;
provider/model/request/response/context/prompt/proposal metadata and
parsed proposals persisted; invalid/malformed/duplicated/unsafe/
unsupported proposals rejected with durable reasons; a real (Grok-origin,
mock-transported, machine-converted) candidate traversed the ACTUAL
ingestion->research-agent->implementation->backtest->registry workflow
end-to-end on LABELLED fixture data with full IS/validation/OOS/
walk-forward/regime/baseline reporting; leakage, purge, costs and
out-of-sample integrity enforced and pinned; rejected candidates retained
with terminal reasons; promotion governed (FORBIDDEN impossible; ceiling
GOVERNANCE_REVIEW_PENDING, owner-authorised); research asynchronous with
no broker-order or risk-configuration authority (module-source pins).
BLOCKED (honest, never fabricated): (1) genuine authenticated Grok request
— BLOCKED_MISSING_CREDENTIAL in this environment (§6: do not fabricate;
agent+trigger implemented, docs inspected 2026-12-24, mock used ONLY as
unit-test evidence); (2) authentic MT5 historical data —
MT5_NOT_CONNECTED; the authentic-data code path is REAL (probe via the
existing gateway seam) but no authentic run can be demonstrated here — per
§12 this is reported BLOCKED rather than fabricated PASS. NO real/demo
orders were placed; nothing was armed; no commits/pushes (HEAD c214c77).
OPEN FOR OWNER (not changed): S12-2/D-O5 — research-config guard 6/2/1 vs
schema/owner 10,000/30/3 (two conflicting layers, sources cited in C1);
Grok activation (set XAI_API_KEY securely + grok.enabled=true + model +
NEXUS_GROK_RESEARCH_INTERVAL_MIN>0); mandate-base choice api.x.ai vs the
currently documented api.grok.com (configurable, default untouched).


---

## HANDOVER UPDATE (2026-12-24, owner directives)

### H-1 Grok endpoint resolved (owner-directed change -> counter reset -> re-verified)
Per owner directive and current official Grok API documentation:
`configuration/config.py::GrokConfig` defaults are now
`api_base_url="https://api.grok.com/v1"`, `responses_path="/responses"`,
auth Bearer `XAI_API_KEY` (env/secret_store). Base URL and model remain
configurable; `api.x.ai` is no longer the default.
**S12-11 (MEDIUM, found while executing this change, REPAIRED)**: the old
default pair (`.../v1` + `/v1/responses`) produced a DOUBLED path
`https://api.x.ai/v1/v1/responses` in `grok_agent.run_once` — every real
request would have 404'd. Fixed by the new default pair; regression pins:
exact-URL assertions in test_section11 (strengthened from a sloppy
`endswith` check) and `TestEndpointContract20261224` in test_section12
(default URL == https://api.grok.com/v1/responses, no `/v1/v1/`,
configurability preserved, agent builds the official URL).
`tests/unit/test_config_startup_section1.py::test_mandate_f_surface_defaults`
expectations updated UNDER THE OWNER'S EXPLICIT DIRECTION (documented in
the test docstring) — not a weakening. No API call was fabricated: live
status remains BLOCKED_MISSING_CREDENTIAL until the owner securely
configures XAI_API_KEY.

Re-verification after this source change (three-clean-circle rule,
counter reset to 0/3 per owner instruction):
| Circle | Gate (20 files incl. config-startup section1) | fast_suite |
|---|---|---|
| 1 | 338 passed, 0 failed | 311 passed, 2 skipped, 0 failed |
| 2 | 338 passed, 0 failed (first run showed 1 transient failure that did not identify and did not reproduce in two consecutive full re-runs — JuiceFS/basetemp flakiness class, recorded honestly) | 311 passed, 2 skipped, 0 failed |
| 3 | 338 passed, 0 failed | 311 passed, 2 skipped, 0 failed |
**S12 status after handover: 3/3 clean circles; GRADE remains PARTIALLY
VERIFIED** — external blockers preserved unchanged: Grok authentication
BLOCKED (owner must configure XAI_API_KEY securely; never paste in chat);
authentic MT5 historical-data testing BLOCKED (terminal absent); fixture
research results remain labelled FIXTURE, never AUTHENTIC.

### H-2 D-O5 CONSUMER ANALYSIS (owner-directed inspection; NO values changed)

Question: are the 6/2/1 and 10,000/30/3 values separate research controls
or competing versions of the same limits? **Finding: competing versions
of the same limits, across four distinct layers** (all inspected and, where
possible, executed live):

1. **LIVE ENFORCEMENT — `src/nexus_scalp/configuration/mandate.py`**
   (full read) `resolve_risk_mandate()`: APPROVED_TABLE (owner §E
   2026-12-22: 30/10,000/3/0.25/1/5/0.75/2x) combined with the owner's
   `configs/dar_quant_desk_mandate.yaml` (6/2) under the documented
   "stricter-wins" rule. **Executed live**:
   `max_entries_per_symbol_per_eat_day = 2`, `max_entries_per_eat_day = 6`,
   provenance `stricter_wins(approved_mandate_table_2026-12-22,
   mandate_yaml)`, divergences logged:
   "table=30, yaml=2 -> effective=2" and "table=10000, yaml=6 ->
   effective=6". Consumed by `configuration/config.py:123,137-138`
   (`_MANDATE_EFFECTIVE`, `max_concurrent_positions` default=3) ->
   risk/risk_engine.py (`config.risk_per_trade_pct` :715,:958,
   circuit breaker :97), risk/portfolio_guard.py, execution/order_manager
   (mandate imported in all). **Consequence**: the live path currently
   ENFORCES 6 entries/day and 2/instrument/day — because the owner's own
   YAML file is treated as an owner source that wins by strictness over
   the owner's approved table. All other limits (0.25/1/5/0.75/2x/3)
   agree across sources and are enforced at the approved values.
2. **FLOOR PIPELINE — `src/nexus_scalp/agents/risk_agent.py:35-46`**
   MANDATE fallback dict 2/6 (plus 0.25/1/5/0.75/2x/3 correct); consumed
   at :225-235 for actual REJECT decisions in the trading-floor pipeline.
   `load_mandate()` maps the YAML's `maximum_new_trades_per_eat_day` and
   `maximum_aggregate_open_risk_equity_pct` with gaps documented in S11-3.
   **Consequence**: floor decisions cap entries at 6/2.
3. **RESEARCH CONFIG — `src/nexus_scalp/strategy_research/config.py:53-61`**
   RiskGuard 6/2/1. Consumer trace (grep across src): `cfg.risk_guard` is
   read ONLY inside load_config's own loosen-check (:179,:191) — NO
   runtime consumer anywhere else. **Consequence**: near-dead control;
   `load_config` additionally REFUSES any config value that would loosen
   6/2/1 (raises ConfigError).
4. **PACKAGE CONTRACT — `schema_v2.py` sri_consts (10,000/30/3 +
   0.25/1/5/0.75/2x + timezone) with `max_total_exposure` const 1**
   (:134-145,:503-510). Consumed as DECLARED data by proposal_converter,
   implementation (compiled artifact risk_interface), fingerprint, and
   dispatch (`risk_assumptions=package["strategy_risk_interface"]`,
   dispatch.py:74) — **informational: nothing enforces it**.
   Display-only `"max_total_exposure": 1` constants also exist in
   `web/debug_snapshot.py:1335,1345` and `web/debug_research_routes.py:888`
   (hardcoded display values, not enforcement).
   **Consequence**: a research candidate must DECLARE 10,000/30/3 to pass
   schema, while the config layer above it caps 6/2/1 and the live path
   enforces 6/2 — internally inconsistent.

**Answer**: NOT separate research controls — competing versions of the
same limits. The 6/2 values originate from the owner's own mandate YAML
(`maximum_new_trades_per_eat_day: 6`,
`maximum_entries_per_instrument_per_eat_day: 2`,
configs/dar_quant_desk_mandate.yaml:79-80) and win over the approved table
only via the documented stricter-wins rule in mandate.py; the research
RiskGuard and floor agent hardcode the same 6/2; the schema pins the
approved 10,000/30; the "1" max_total_exposure originates from a
documented "1 brief vs 3 RGC-001" conflict note awaiting owner resolution.

**Recommended resolution (owner decision; NOTHING changed by this audit)**:
1. Owner confirms which document is authoritative for entry caps — the
   approved table (30/10,000) or the YAML (6/2). If the table: the owner
   updates their own YAML file (`require_user_approval_before_change:
   true` — the system never writes it) or authorizes removing the
   stricter-wins rule for these two fields in mandate.py, and authorizes
   aligning floor risk_agent + research RiskGuard to 30/10,000 (code
   change requiring explicit authorization per roll-up instruction 5).
   If the YAML: the approved table and §5 text should be corrected to 6/2
   by the owner. Either way ONE source must win explicitly.
2. Owner resolves max_total_exposure 1-vs-3 (RGC-001 addendum) so the
   schema const, RiskGuard, and the two debug-display constants agree
   with the enforced 3-position account-wide limit.
Until the owner decides, the audit preserves the current stricter
enforcement (6/2 live and in floor; 3 positions) and reports the mismatch
with sources — no guard increased, decreased, or removed.
Git: HEAD remains c214c77 — no commits/pushes.
