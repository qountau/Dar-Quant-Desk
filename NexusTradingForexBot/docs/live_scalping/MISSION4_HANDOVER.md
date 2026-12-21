# Mission 4 — Strategy Research Feature Integration: Handover Report (Part 18)

**Date:** 2026-12-21 · **Branch:** `feature/live-scalping-runtime` → merged to `main`
**Source package:** `dar_quant_strategy_research_v1.0.0_feature_only.zip`
(SHA-256 `04f6906b9109b277fc147b7ada6728d4b092e83179d8f06bef767ebdfa9f3d6c`, verified against the official sums file; feature-only variant used as instructed).

---

## 1. Scope & compliance
Integrated (not file-copied) the v1.0.0 feature into NexusTradingForexBot so the real
Research Agent / Backtesting Agent / governance actually consume candidates. All 12
mandated defect classes fixed (D1–D12); 30 test areas + mandated E2E + 3 owner proofs
executed and green. No live trading, no broker mutation, no auto-promotion.

## 2. Git state
Baseline (Part 16): `6f592ed` clean tree. Final: 30 local commits (`6f592ed..afde017`
plus earlier mission-3 work), **pushed to GitHub** by owner authorization:
`main c07e748..9fafc40` (26 commits) then the Part-13/14/handover commits follow in
the final push. No PRs; direct push to main per owner instruction.

## 3. Provenance archive
Pristine byte-exact package kept at `third_party/strategy_research_v1.0.0/` (29 files,
never edited, excluded from ruff). Integrated code lives in
`src/nexus_scalp/strategy_research/` (v2, defect-fixed).

## 4. Defect register — ALL FIXED
| # | Defect | Fix |
|---|---|---|
| D1 | `registry.update_status()` accepted CHAMPION | StatusManager enforced AT the DB boundary; forbidden statuses fail foremost |
| D2 | Handoffs referenced moved incoming paths | Durable refs: SHA-256 content archive + archive path + incoming name |
| D3 | Adapters only wrote JSON files | Real dispatch: `ResearchAgent.ingest()` + `BacktestEngine` invocation paths |
| D4 | `queue.claim()` non-atomic | POSIX-atomic rename claims + leases + stale reclaim + dead-letter |
| D5 | Near-dup ignored rule params / SL-TP values | Params in rule signatures; level-block value signatures |
| D6 | Fingerprint sorted ALL lists | Canonicalize only order-irrelevant collections; rule order preserved |
| D7 | Example config never loaded; one status column | Fail-closed validated runtime config; 6 separate status tracks |
| D8 | Hardcoded universe, missing NZDUSD | Config universe (NZDUSD included, research scope); live universe owner-governed |
| D9 | No outbox recovery | `dispatch_outbox` table (PENDING→…→ACKED/FAILED/DLQ), recovery via `pending_outbox()` |
| D10 | Silent `except: pass` on rejection audit | Durable `log_rejection` audit rows with reason codes |
| D11 | v1 schema: untyped rules, undefined semantics | Schema v2: strict rule objects, operator/indicator whitelists, evaluation modes; explicit recorded v1→v2 migration |
| D12 | Backtest handoff at ingestion | Sequential: backtest enqueued only after implementation artifact |

## 5. Schema v2
Deterministic rules (`id/operator/left/right/evaluation`), 16 formally-defined
operators (`rule_semantics.py` — unknown rejected), 9 whitelisted indicators
(typed params), candle_close vs tick evaluation, cost units explicit, tick/real
volume required, contract specs, data provenance with authenticity, backtest
protocol consts, per-track status enums aligned to StatusManager.

## 6. Migration policy
v1 packages migrate via `migrate_v1_to_v2` ONLY with a full migration record
(enum mappings, defaults added, rewritten fields) stored in
`ingestion_metadata.migration`. v1 status enums remapped explicitly (e.g. v1
`governance_status=APPROVED` → `OWNER_APPROVAL_REQUIRED`, never implying live
approval). Nothing is silently reinterpreted.

## 7. Queue hardening
Atomic claim (second claimer loses), lease sidecars, stale reclaim with attempt
counter, dead-letter after max attempts, `archive_original` (exact bytes under
SHA-256), health counters endpoint.

## 8. Registry
6 status tracks with independent transition tables; `update_status(track,…)`
validates BEFORE any write (forbidden statuses raise first); idempotent
register; durable outbox + mark states; status history + audit events append-only.

## 9. Ingestion
claim → archive (content identity) → schema v2 (+ migration) → fingerprint →
params-aware dedup (near-dup recorded, owner/research decides) → register with
durable refs → RESEARCH outbox only → complete. Rejections keep original bytes
+ reason sidecar + audit row.

## 10. Research dispatch — PROOF 1 (real consumption)
`ResearchDispatcher` builds a real `nexus_scalp.research.candidates.StrategyCandidate`
(deterministic digest) and calls the REAL
`nexus_scalp.agents.research_agent.ResearchAgent.ingest()` — evidence: rows in
the agent's own `tf_research` store (`RESEARCH_AGENT_INGESTED:2`) + agent event.
Then compiles the implementation artifact or an explicit
`BLOCKED_IMPLEMENTATION` with exact unresolved refs.

## 11. Backtest dispatch — PROOF 2 (real Backtesting Agent)
Eligibility gate (artifact + `IMPLEMENTATION_READY`), research track advances to
`BACKTEST_PENDING`, then the REAL `nexus_scalp.research.backtest.BacktestEngine`
executes when data is authorized (test evidence: 40 trades over a clearly-labeled
FIXTURE dataset, `classification: FIXTURE` recorded — real engine, labeled data).
Undefined-semantics candidates never reach backtest as executable.

## 12. Governance — PROOF 3 (promotion bypasses rejected)
`CHAMPION`, `APPROVED_FOR_LIVE`, `LIVE_EXECUTION_ENABLED`, `LIVE` raise
`ValueError("Forbidden status…")` at the persistence boundary on EVERY track,
before row lookup. Illegal lifecycle jumps (e.g. `RESEARCH_CANDIDATE →
BACKTEST_PASS`) are rejected. Verified in the E2E proof suite.

## 13. Part 12 risk invariants & owner decisions REQUIRED
Unchanged: 0.25%/trade, 1%/day, 5% DD, 0.75% open risk, 2× lev, 3 positions,
Africa/Dar_es_Salaam, schema consts. **OPEN DECISIONS for the owner:**
1. `MAX_TOTAL_EXPOSURE`: brief Part 12 says 1; RGC-001 raised the engine to 3.
   Mandate "keep stricter until owner resolves" → interim active value **1**
   (both seams: `execution/order_manager.py`, `signals/policy.py` — a duplicated
   constant was found and synced; drift-guard test added). One-line revert to 3
   on your word + RGC-001 addendum update.
2. Entry limits: brief cites 10,000/EAT-day and 30/instrument; repo mandate enforces
   6/day and 2/instrument (stricter — kept active in the feature guard).

## 14. Instrument universe
Research universe = validated config (12 symbols incl. NZDUSD). Off-universe
symbols rejected at validation. XAUUSD execution-disabled preserved. Broker
discovery can suggest symbols, but the LIVE universe never expands automatically —
owner approval required.

## 15. Part 13 — real trigger
`ResearchWorker.tick()` gained a backward-compatible, crash-isolated tick-hook
seam; `StrategyResearchTrigger` (config-gated) drains ingestion + both outboxes
inside the EXISTING scheduler (`maintenance → _kick_worker("RESEARCH", …)`), wired
at `live_engine._start_research_worker`. Runtime config active:
`configs/strategy_research_config.json` (fail-closed loader; loosening attempts
rejected). No new daemons. Worker suites 23/23 unaffected.

## 16. Part 14 — dashboard (real persisted states only)
`GET /api/v1/research/strategy-pipeline/{status,strategies,strategies/{id}}`:
queue counts (real files), outbox states (real rows), registry statuses + history
(real DB). Unconfigured → structured 503 `STRATEGY_RESEARCH_NOT_CONFIGURED`;
missing DB → `{"available": false, "error": "REGISTRY_DB_ABSENT"}` — never
fabricated zeros. api_v1 suite 48/48.

## 17. Test evidence (tests were actually run)
30 mandated areas + mandatory E2E + 3 proofs: `tests/unit/test_strategy_research_pipeline.py`
**35/35** · trigger **5/5** · API **3/3** · exposure **20/20** · constants sync **2/2**.

## 18. Regression bundle
`/home/user/tmp/mission4_regression.log`: **204/204 passed** across 21 mission
suites (strategy research ×3, api_v1 ×3, exposure/order-manager ×3, research
worker + live workers ×4, engine mode + runtime scenarios, scanner + interlink +
paper close race, bug266 + bug304 ×2, release hardening). Earlier: gate family
88/88 (`test_cli_end_to_end` + `test_code_analyzer` + `test_check_local_gate`),
lint `All checks passed`, format 2978/2978.

## 19. Evidence classification
`real | research | replay | shadow | fixture` recorded on every claim. Research
agent consumption = **real**; proof-2 engine = **real engine over FIXTURE data
(labeled)**; production backtest = **BLOCKED_DATA_UNAVAILABLE** (no MT5 in this
sandbox) — the mandated honest terminal state without authentic evidence.

## 20. Zero broker mutation
Pipeline modules import no execution/OrderManager surfaces (asserted in-test).
Feature never places orders, modifies positions, bypasses RiskEngine/OrderManager,
or auto-promotes. Live arming gate untouched; live trading disabled throughout.

## 21. MT5 absence & Windows commissioning
Default data probe = `MT5_NOT_CONNECTED` → strategies persist as
`BLOCKED_DATA_UNAVAILABLE` on research+backtest tracks and STAY there (OOS/robustness
UNTESTED, promotion NOT_ELIGIBLE). Real-MT5 M1–M8 commissioning remains
BLOCKED in this sandbox (see `docs/live_scalping/WINDOWS_COMMISSIONING.md`).

## 22. Deliverables & artifacts
Integration plan (`docs/live_scalping/STRATEGY_RESEARCH_INTEGRATION_PLAN.md`),
this handover, RGC-001 addendum, defect ledger (DL-001…DL-018), pristine archive,
integrated modules + tests, regression log, refreshed FULL/CHANGES ZIPs +
`dar_quant_desk_sha256sums.txt` at `/home/user/`.

## 23. Security
A PAT transited chat to execute the owner-authorized push; **revoke/rotate it**.
No token value is stored in any file, git config, or environment. `.env`, DBs,
keys remain untracked per policy.

## 24. Known gaps / rollback
- Authentic-MT5 backtests await a Windows/MT5 environment (dispatch path ready;
  evidence rules enforced).
- If the owner resolves `MAX_TOTAL_EXPOSURE=3`, flip `order_manager.py` +
  `signals/policy.py` + the scanner test pin + RGC-001 addendum together.
- Feature rollback: delete `configs/strategy_research_config.json` (trigger
  becomes a no-op) or detach the tick hook; zero effect on the trading engine.
- UI panel rendering of the new endpoints is left to the existing frontend
  (endpoints + contract tests are the integration surface).

— End of Part 18 handover (24 items) —
