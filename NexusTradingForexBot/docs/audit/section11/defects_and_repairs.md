# SECTION 11 — AGENT ARCHITECTURE, ORCHESTRATION AND COMMUNICATION
## Defects, repairs and evidence register

Mandate: every agent needs a real entry point, caller/scheduler,
input/output contract, downstream consumer; proven handoffs; safe
failure/retry/duplicate/cancellation/restart behavior; no disconnected
duplicate suite; risk/execution authorities unbypassable; Grok research and
testing agents connected to actual storage and candidate lifecycle;
dashboard status reflects true execution. SHADOW/READ_ONLY throughout.

---

## CIRCLE 1 — INVENTORY AND HANDOFF AUDIT (2026-12-24)

### Agent inventory (complete; source-verified)

**Trading floor (`src/nexus_scalp/agents/`, 3,303 lines, read in full or by
complete def/contract maps):**
| Agent | Class | Entry point | Input → Output | Persistence |
|---|---|---|---|---|
| Scanner | `MarketScannerAgent` (scanner_agent.py, full read) | `TradingFloor.run_pass` :33 / CLI `nexus agents run-floor` (cli/agents_commands.py:33-42) / HTTP `GET /api/agents/scanner/opportunities?run=true` (web/agents_router.py:108) | broker catalogue watchlist (`gateway.catalog_symbols()`, labelled `FALLBACK_STATIC` only when absent — E9) → ranked opportunities envelope | `tf_opportunities` + `tf_events` per run; per-symbol error isolation |
| Analyst | `TechnicalAnalystAgent` (analyst_agent.py) | `run_pass` :40 / HTTP :132 | scanner symbols → setups envelope | `tf_setups` |
| Research (news) | `ResearchAgent` (research_agent.py) | `run_pass` :48 / strategy_research `ResearchDispatcher` (dispatch.py:130 calls `research_agent.ingest`) / HTTP :160 | news items → context + blackout | `tf_research` |
| Risk | `RiskManagerAgent` (risk_agent.py:111) | `run_pass` :54 / `POST /api/agents/risk/validate` | setup → rule-by-rule verdict + sizing (deterministic, no LLM; CRITICAL_RULES block on NOT_VERIFIED) | `tf_risk_decisions` |
| Executor | `ExecutorAgent` (executor_agent.py) | `run_pass` :57 / HTTP :174 | PASS verdict → PAPER_SIM ledger fills (broker branch fail-closed since S09-2) | `tf_orders`/`tf_fills` |
| Monitor | `MonitorPortfolioAgent` (monitor_agent.py:28) | `run_pass` :72 / HTTP :183 | fills + ticks → reconciled position book, equity, alerts, learning summaries | `tf_positions`/`tf_equity` |

Orchestrator `TradingFloor.run_pass` (orchestrator.py:29-88) chains
scanner→analyst→research→risk→executor(paper)→monitor, journaling every
step; contracts (contracts.py) enforce provenance envelopes + structured
errors (MT5_NOT_CONNECTED/NO_DATA/…); store.py defines the full tf_* schema
incl. append-only `tf_events` and `tf_agent_state`. Gateway (gateway.py)
degrades HONESTLY (MT5_LIVE/MT5_DEMO/PAPER_SIM/OFFLINE; never synthetic
prices). Real handoffs are integration-tested
(`tests/unit/test_trading_floor_agents.py`, 18 tests).

**Scheduled workers (application/live/maintenance.py:521-604, via
`WorkerSupervisor.kick_worker` — background tasks with timeout + inflight
dedup; ResearchWorker invoked through asyncio.to_thread per its contract —
slow work NEVER on the tick/order path):** HISTORY_SYNC, INTELLIGENCE,
RESEARCH (with `StrategyResearchTrigger` attached, strategy_research/
trigger.py — config-gated no-op without `configs/strategy_research_config.json`),
FACTORY, TRAINING, SHADOW, NEWS, CALENDAR.

**Responsibility map (mission list → existing components, no duplicate
suite):** Broker Discovery → market_data discovery (S04) +
`gateway.catalog_symbols`; Full-Universe Scanning → universe scanner (S04)
+ floor scanner; Per-Instrument Analysis → tick_pipeline (S10) + floor
analyst; Strategy Intelligence → strategies/ factory (S07); Signal Decision
→ signals/policy (S07); Risk Guardian → central `risk/risk_engine.py` (S08,
the live-path authority) + floor `RiskManagerAgent` (floor-pipeline gate);
Execution → OrderManager (S09, sole broker-mutation authority; floor
executor writes only the labelled PAPER_SIM ledger); Position Management →
OM lifecycle (S10) + position_adviser; Grok Strategy Research → **GAP,
S11-1**; Strategy Testing/Validation → research/ + strategy_research
`BacktestDispatcher` (honest BLOCKED_DATA_UNAVAILABLE) + agents/backtest;
Research/Learning → experience layer + `agents/learning.daily_review`
(CLI `nexus agents daily-review`, computes from real DB outcomes);
Agent Operations/Monitoring → monitor agent + agents_router (behind
`require_web_auth`, installed in server.py:627-629).

**Candidate lifecycle (strategy_research/):** ingestion pipeline →
QueueManager (claims, stale reclaim, archive/reject) → registry +
`status_manager.py` (transition table; FORBIDDEN_STATUSES reject
CHAMPION/APPROVED_FOR_LIVE/LIVE_EXECUTION_ENABLED/LIVE before any write) →
ResearchDispatcher/BacktestDispatcher (dispatch.py) → storage. REAL and
connected.

### Defects

## S11-1 (HIGH) — no Grok strategy-research agent exists anywhere in src

- **Evidence**: `grep -rn "api.x.ai|xai|XAI|grok" src/nexus_scalp` matches ONLY
  `configuration/config.py:176-205,443` (`GrokConfig`: api_base_url,
  `api_key_source="env:XAI_API_KEY"`, honest BLOCKED validation with "no
  assumed default" model) and a docstring in
  `strategy_research/queue_manager.py:169` ("Grok drop / tests").
  `ai_providers/adapters/` = internal_ml/openrouter/system_one — no xAI.
  No component in the codebase makes an authenticated request to xAI.
- **Impact**: §6/§11 require a genuine Grok-connected Strategy Research
  agent (real authenticated requests, provider/model/response-id metadata,
  structured proposals, timeout/rate-limit/retry handling, honest BLOCKED
  without credentials) connected to the storage/candidate lifecycle. The
  lifecycle exists but its Grok upstream is a manual file drop — the agent
  itself is missing. **Status: REPAIRED (implemented in this section;
  live call BLOCKED-credential-honest in this environment).**

## S11-2 (MEDIUM) — trading floor has no scheduler and no true per-agent status surface

- **Evidence**: `run_pass` callers = CLI (`cli/agents_commands.py:37-40`)
  and HTTP (`web/agents_router.py:399`) only — the maintenance loop
  schedules 8 workers, never the floor. `/floor/overview` (:89-105) shows
  gateway status + last 30 raw events, no per-agent last-run/ok/error/count
  evidence; `tf_agent_state` has NO writer in src (schema-only).
- **Impact**: "Agent Operations/Monitoring" has no operational cadence and
  the dashboard cannot show true per-agent execution evidence (acceptance:
  "Dashboard status reflects true agent execution, not hardcoded health" —
  not hardcoded today, but also not actually reported). **Status: REPAIRED
  (journal-derived per-agent status + config-gated dry cadence, default
  disabled — zero behavior change unless the owner enables it).**

## S11-3 (MEDIUM, REPORT-ONLY — owner decision D-O5 class) — floor risk agent limits differ from the owner mandate

- **Evidence (effective runtime, `load_mandate()` actual output)**:
  `max_entries_per_instrument_per_eat_day=2`, `max_entries_per_eat_day=6`.
  Owner mandate §5: 30 per instrument / 10,000 per EAT day (hard ceiling).
  Sources: `agents/risk_agent.py:35-46` MANDATE fallback + effective values
  printed by `PYTHONPATH=src python -c "from nexus_scalp.agents.risk_agent
  import load_mandate; ..."`. `configs/dar_quant_desk_mandate.yaml:79-80`
  itself records `maximum_new_trades_per_eat_day: 6`,
  `maximum_entries_per_instrument_per_eat_day: 2` AND the file header says
  the live runtime does not consume it. Additional mapping gaps in
  `load_mandate` (:96-103): `maximum_new_trades_per_eat_day` is not mapped
  to `max_entries_per_eat_day` and `maximum_aggregate_open_risk_equity_pct`
  is not mapped to `max_open_risk_pct` (fallbacks currently coincide).
  All OTHER effective values match the mandate exactly (0.25/1.0/5.0/2.0/3/0.75).
- **Action**: REPORTED, NOT CHANGED — standing rule §5 + roll-up owner
  decision D-O5 (caps 30/10k vs 6/2): limits change only with explicit
  owner authorization.

### C1 decision

CONTINUE → implement S11-1 (Grok research agent wired into the existing
ingestion/candidate lifecycle; honest BLOCKED without credentials) and
S11-2 (journal-derived agent status + config-gated floor cadence, default
off); S11-3 reported to owner (D-O5). Clean-circle counter: 0/3.

---

## REPAIR LOG (2026-12-24, all SHADOW/READ_ONLY, no limit/permission changes)

### S11-1 REPAIRED — `src/nexus_scalp/strategy_research/grok_agent.py` (new, 346 lines)
`GrokStrategyResearchAgent`: genuine authenticated client per §6 —
- endpoint from `GrokConfig` (`api_base_url` + `responses_path`;
  **official docs inspected 2026-12-24**: current xAI/Grok inference API is
  the Responses API — `POST {base}/responses`, `Authorization: Bearer
  $XAI_API_KEY`, `{"model", "input"}`; docs now show base
  `https://api.grok.com/v1` while the owner mandate states
  `https://api.x.ai/v1` — the field is CONFIGURABLE and accepts either;
  recorded for the owner, default NOT changed because S1's config pins it);
- honest states: BLOCKED_MISSING_MODEL / BLOCKED_MISSING_CREDENTIAL /
  BLOCKED_DISABLED / BLOCKED_AUTH — transport NEVER called when blocked,
  401/403 NEVER retried (exactly 1 attempt, pinned), 429/5xx retried ×3
  with backoff, timeout -> honest failure envelope;
- §6 context assembly (`build_research_request`: instruments, asset
  classes, timeframes, current strategies+weaknesses, mandate, research
  gaps) and structured proposal parsing (JSON contract);
- provider metadata recorded per response (provider, endpoint, model
  requested/responded, response id, created_at, latency, timestamps) into
  the append-only journal `artifacts/strategy_research/grok_requests.jsonl`
  — the API key NEVER appears in journal/results (pinned with a planted
  secret);
- **wired into the EXISTING candidate lifecycle**: proposals enter through
  `QueueManager.write_package()` -> same ingestion -> registry ->
  status_manager chain, labelled `proposal_status=UNVERIFIED_HYPOTHESIS`,
  `origin=GROK_XAI`, full provider metadata; `FORBIDDEN_STATUSES` guard
  (status_manager.py:15) unchanged — a Grok proposal can NEVER carry
  CHAMPION/APPROVED_FOR_LIVE/LIVE. Duplicate submissions of the same
  strategy_id overwrite one file — never duplicate tasks (pinned);
- **no authority**: module imports no execution/order/risk engine (pinned
  by source inspection); slow/async by contract — never on the tick or
  order path.
- LIVE call in this environment: **BLOCKED_MISSING_CREDENTIAL** (no
  XAI_API_KEY here) — reported honestly per §6; unit tests use a clearly
  labelled injected mock transport ONLY, which §6 permits for unit tests
  and which is NOT claimed as live-integration evidence.

### S11-2 REPAIRED — agent-operations truth + gated cadence
- `src/nexus_scalp/agents/operations.py` (new): `agent_execution_status()`
  derives per-agent state (NEVER_RAN / RAN / LAST_RUN_NOT_PASS, last
  action/status/detail, seconds since last run, 24h event and non-PASS
  counts) from the append-only `tf_events` journal with
  `source=DB_RECORDED` — no hardcoded health anywhere;
- `web/agents_router.py`: new authenticated `GET
  /api/agents/floor/agent-status` route serving exactly that evidence;
- `application/live_engine.py::_maybe_kick_floor_pass` + maintenance kick:
  OPTIONAL floor cadence gated by `NEXUS_TF_AUTO_PASS_MINUTES`
  (**default 0 = DISABLED -> strict no-op, pinned**) — when the owner
  enables it, a DRY pass (`run_pass(execute=False)`, no orders of any
  kind, pinned by source) runs through the SAME WorkerSupervisor seam as
  every other worker (background, timeout, inflight dedup, failure
  isolated) — integrated into the existing architecture, not a parallel
  ecosystem.

### S11-3 REPORT-ONLY — no limit changes made (standing rule §5 + D-O5).

---

## CIRCLE 2 — REAL WORKFLOW THROUGH THE ACTUAL ORCHESTRATOR (2026-12-24)

Executed `TradingFloor().run_pass()` FOR REAL (paper gateway via
`NEXUS_TF_MODE=paper`, isolated tmp DB `/home/user/tmp/s11_c2_floor.db`;
LABELLED: paper simulation, NOT broker evidence, no real/demo orders):

- **Pass 1 (execute=True, PAPER_SIM ledger only)**: steps =
  `[scanner OK, analyst OK, research FAILED(NEWS_NOT_INGESTED — honest
  isolated failure, pass continued), risk+executor OK, monitor OK]`;
  persisted rows: tf_opportunities=1, tf_setups=1, tf_risk_decisions=1,
  tf_equity=1, tf_events=7; risk verdict REJECTED=1 -> executor
  NEVER_RAN -> **tf_orders=0, tf_fills=0** (refusal path correct end to
  end); monitor reconciled equity 10,000.0, 0 mismatches.
- **agent-status truth on real data**: scanner RAN, analyst RAN, research
  LAST_RUN_NOT_PASS(NEWS_NOT_INGESTED), risk LAST_RUN_NOT_PASS(REJECT),
  executor NEVER_RAN, monitor RAN, orchestrator RAN — the new S11-2
  surface reports exactly what happened, including failures.
- **C3 on the real orchestrator**: two further dry passes (restart/
  duplicate semantics) -> no crash, journal appends (risk_decisions=3),
  **tf_orders still 0**; a research-agent failure never killed the pass
  (isolation proven live above); per-symbol scanner isolation verified by
  full source read (C1).

Handoff chain integration-tested BOTH by this real run and by the
pre-existing floor suite (18 tests) + new S11 pins (19).

## CIRCLE 3 — ATTACK BATTERY AND GATES (2026-12-24)

Attack pins (`tests/unit/test_section11_agent_architecture.py`, 19 passed):
dead agent -> LAST_RUN_NOT_PASS visible; stale run -> age surfaced (>4h
fixture); duplicate Grok submission -> single idempotent queue file;
timeout -> honest failure envelope after retries; permission escalation ->
Grok agent has no execution/risk imports, FORBIDDEN_STATUSES unreachable
from RESEARCH_CANDIDATE transitions, floor executor broker branch remains
the S09 fail-closed seam (S09 suite green in gate); restart -> stale queue
claim reclaimed (`reclaim_stale`); high load -> 200 journal events stay
queryable with exact counts; cadence default-off no-op + throttle pinned.

Gates — **3/3 CONSECUTIVE CLEAN CIRCLES after the latest repair (S11-2)**:
| Circle | Section gate (11 files: S11 pins, floor 18, strategy_research pipeline, agent6/11×2/12×2/16 contracts, S09 13, S10 20) | tests/fast_suite.txt |
|---|---|---|
| 1 | **177 passed, 0 failed** | 311 passed, 2 skipped (pre-existing env skips), 0 failed |
| 2 | **177 passed, 0 failed** | 311 passed, 2 skipped, 0 failed |
| 3 | **177 passed, 0 failed** | 311 passed, 2 skipped, 0 failed |

New/changed files: `strategy_research/grok_agent.py` (new),
`agents/operations.py` (new), `web/agents_router.py` (+route),
`application/live_engine.py` (+gated cadence),
`application/live/maintenance.py` (+gated kick line),
`tests/unit/test_section11_agent_architecture.py` (new, 19 pins).
Ruff clean on all touched files.

---

## COUNTER AND GRADE

**Clean-circle counter: 3/3.**

**GRADE: PARTIALLY VERIFIED.**
VERIFIED (evidence above): complete agent inventory with real entry points,
callers, I/O contracts, persistence and downstream consumers; real
orchestrator run proving every handoff including honest failure isolation
and correct refusal (0 orders); no duplicate agent suite (single floor +
single candidate-lifecycle pipeline, integrated); risk/execution
authorities unbypassable (central risk gate + fail-closed broker seam +
FORBIDDEN_STATUSES + no-authority Grok agent — all pinned); dashboard
agent status now derives from true recorded execution (S11-2); failures/
retries/duplicates/restart/load/stale behavior pinned.
NOT VERIFIED / BLOCKED (honest): a LIVE authenticated Grok request —
BLOCKED_MISSING_CREDENTIAL in this environment (agent implemented, wired,
unit-tested with labelled mocks only; §6 requires no fabrication); the
floor scheduler is implemented but owner-disabled by default
(NEXUS_TF_AUTO_PASS_MINUTES=0) — enablement is an owner decision; no real
MT5 terminal run of the floor (paper/offline evidence only, per §7-8).
OPEN FOR OWNER (not changed): S11-3/D-O5 — floor risk agent caps
(2/6 per instrument/day, effective values printed in C1) differ from the
owner mandate (30/10,000); `configs/dar_quant_desk_mandate.yaml` and
`load_mandate` mapping gaps documented; limits untouched.
Git: HEAD remains `c214c77` — **no commits/pushes made** (§7-8).
