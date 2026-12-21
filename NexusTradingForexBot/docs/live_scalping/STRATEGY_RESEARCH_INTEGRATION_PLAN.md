# Strategy Research Feature — Integration Plan & Defect Register (Mission 4)

**Date:** 2026-12-21 · **Source:** `dar_quant_strategy_research_v1.0.0_feature_only.zip`
**Source SHA-256:** `04f6906b9109b277fc147b7ada6728d4b092e83179d8f06bef767ebdfa9f3d6c` (verified against `dar_quant_strategy_research_v1.0.0_SHA256SUMS.txt`)
**Pristine archive:** `third_party/strategy_research_v1.0.0/` (29 files, byte-exact extract — never edited)
**Git baseline (Part 16, 2026-12-21T16:52Z):** branch `feature/live-scalping-runtime`, HEAD `6f592ed`, tree clean. No push/PR/deploy. Live trading disabled throughout.

Per mandate the v1.0.0 source is an upgradeable starting point: integrated modules live in
`src/nexus_scalp/strategy_research/` (fixed); the pristine copy is reference/provenance only.

## A. Defect register (Part 1 inspection — every module read)

| # | Defect (mandate) | Location in v1.0.0 | Fix (integrated module) |
|---|---|---|---|
| D1 | `registry.update_status()` accepts CHAMPION — StatusManager exists but is never called at the persistence boundary | `registry.py:213-246` | Enforce `StatusManager.validate_transition()` **inside** the DB write path (single choke point); FORBIDDEN statuses raise before any write; separate research vs governance status tracks (D7) |
| D2 | Handoff records reference the `data/incoming/…` path AFTER the file is moved | `ingestion.py:139-152` then `:154` (`move_to_processed`) | Durable refs: SHA-256 of exact original bytes + archive path that never moves; normalized copy saved separately; handoff records carry `{original_content_sha256, original_archive_path, incoming_name, processed_path}` |
| D3 | Research/backtest adapters only write JSON (a file ≠ an agent received a task) | `research_handoff.py`, `backtest_handoff.py` | Adapters dispatch to the REAL agents: `nexus_scalp.agents.research_agent.ResearchAgent` / `nexus_scalp.research.worker.ResearchWorker` (research) and `nexus_scalp.research.backtest` (backtest). Dispatch is durable-outbox based (D9) and **sequential**: backtest only after research produces an implementation artifact; undefined-rule-semantics candidates are blocked from backtest as executable |
| D4 | `queue.claim()` is a no-op — non-atomic, double-processing possible | `queue_manager.py:41-43` | Atomic claim via `os.rename` into a claims namespace (POSIX-atomic), lease + stale-lease reclaim, dead-letter dir, queue health counters |
| D5 | Near-duplicate signature drops rule `params`; SL/TP compare only `type` | `duplicate_detector.py:_rule_signature` (op\|left\|right only), `structural_similarity` SL/TP | Include canonicalized rule params + SL/TP/trailing/breakeven parameter values in signatures and similarity |
| D6 | Fingerprint sorts ALL lists (order-sensitive rule sequences collapse to one fingerprint) | `fingerprint.py:_canonicalize` | Canonicalize ONLY order-irrelevant collections (`market_universe`, `indicators`, `labels`, `session_conditions`, `required_data` keys…); preserve order for `entry_rules`, `exit_rules`, `breakeven_rules`, trailing sequences. Field policy table in code |
| D7 | Example config never loaded; research vs governance status share one column | `ingestion.py:__init__` (all hardcoded); `registry.update_status` writes only `validation_status` | Validated runtime config (`research_config.json` + strict config schema; example stays documentation). Registry: track-aware status updates (`research_status`, `backtest_status`, `oos_status`, `robustness_status`, `governance_status`, `promotion_status`) with per-track transition enforcement |
| D8 | Instrument universe hardcoded (15 symbols) & missing NZDUSD | `config/research_config.example.json:approved_instruments` | Universe from validated runtime config + existing MT5 broker discovery at dispatch time (`govern_universe` interlink, owner-approved); NZDUSD added to **research** universe; **never** auto-added to live universe; XAUUSD stays execution-disabled |
| D9 | No outbox recovery (crash between registration & dispatch loses the handoff) | absent | `dispatch_outbox` table (durable states: PENDING→DISPATCHED→ACKED/FAILED→DLQ); recovery sweep on worker tick |
| D10 | Rejection/audit gaps: invalid packages may fail registration silently (`except Exception: pass`) | `ingestion.py:120-127,145-149` | Deterministic rejection records with reason codes; audit event even when registration is impossible (guard row); no silent pass |
| D11 | v1 schema gaps vs mandate (semantics: candle-close vs tick, operators/indicators whitelist, sessions/TZ, cost units, tick vs real volume, contract specs, data provenance, OOS/robustness fields) | `schemas/strategy_package.schema.json` | **Schema v2** (strict, versioned) + explicit v1→v2 migration records (never silently reinterpret old packages); unknown operators/indicators rejected at semantic validation |
| D12 | Handoff immediately created for backtest at ingestion (violates sequencing) | `ingestion.py:151-158` | Research handoff at ingestion only; backtest dispatch strictly after research artifact + `IMPLEMENTATION_READY` |

## B. Part 12 — risk invariants & conflicts (documented; stricter kept until owner resolves)

| Invariant | Brief Part 12 | v1.0.0 config/schema | Repo active | Resolution |
|---|---|---|---|---|
| risk/trade 0.25%, daily 1%, DD 5%, open risk 0.75%, lev 2×, 3 pos, TZ Africa/Dar_es_Salaam | ✔ | ✔ | ✔ | **UNCHANGED** everywhere |
| `MAX_TOTAL_EXPOSURE` | 1 | not present | 3 (RGC-001, `order_manager.py:95` + `policy.py:40`) | **CONFLICT — owner decision required.** Per mandate "keep stricter until owner resolves": the feature pipeline guard enforces **1** (strictest) for its own gating/eligibility. Engine value left at RGC-001's 3 (owner-signed decision record, Part 16 preserve). If the owner confirms "engine must be 1", it is a one-line change + suite re-run. |
| max new entries / EAT-day | 10,000 | 10,000 | 6 (`configs/dar_quant_desk_mandate.yaml`) | Feature guard uses **6** (stricter); schema const kept as-is (Part 12 unchanged); documented |
| max entries / instrument / EAT-day | 30 | 30 | 2 (mandate yaml) | Feature guard uses **2** (stricter); documented |
| XAUUSD | execution-disabled | in universe list | execution-disabled | Preserved: research/backtest allowed, execution stays disabled |
| HARD_MAX_LOTS 10 | — | — | 10 | Unchanged; feature never places orders at all |

The feature **never** places orders, modifies positions, bypasses RiskEngine/OrderManager, or auto-promotes.

## C. Target architecture (integration, not file-copying)

```
Grok research → packages → [QueueManager: atomic claim] → IngestionPipeline v2
  → schema v2 + semantic validation (whitelists, rule determinism)
  → fingerprint (order policy) → duplicate detection (params-aware)
  → registry (SQLite, per-track status, StatusManager at DB boundary, audit, outbox)
  → ResearchWorker tick (existing scheduler, Part 13) claims outbox PENDING
  → REAL ResearchAgent consumption → implementation artifact | BLOCKED_*
  → (only artifact + IMPLEMENTATION_READY) → REAL backtest dispatch
      nexus_scalp.research.backtest / walk_forward_trainer
      authentic MT5 data only → else BLOCKED_DATA_UNAVAILABLE (never fabricate)
  → OOS / robustness → governance (GOVERNANCE_REVIEW_PENDING → OWNER_APPROVAL_REQUIRED)
  → owner approval is terminal authority (no auto-live; CHAMPION unreachable by code)
```

- **Real agents:** `agents/research_agent.py` (ResearchAgent) + `research/worker.py` (ResearchWorker, `tick()` = trigger point) for research; `research/backtest.py` + `training/walk_forward_trainer.py` for backtest/WFO; `governance/` + `training/champion_guard.py` for promotion gates.
- **Triggers (Part 13):** ingestion/dispatch inside the existing ResearchWorker tick + maintenance loop (no new daemon).
- **Dashboard (Part 14):** extend existing `web/` panels with real persisted registry/outbox states only.
- **Sequencing:** research prepares → backtest dispatch (mandate: sequential). Undefined-rule-semantics candidates never reach backtest as executable.
- **Content integrity:** exact original bytes archived immutably (SHA-256 indexed); normalization stored separately; rejections retained with reasons.

## D. Test plan (Part 15) — 30 areas + mandatory E2E (real in-process agents)

Mandatory E2E chain: deliver UNTESTED package → ingest → registry → research job + actual
result → artifact/blocker → eligible-only backtest dispatch → status persistence →
strategy stays UNTESTED/BLOCKED without MT5 evidence → zero broker mutations.
Owner-highlighted proofs: (1) actual Research Agent consumption, (2) prepared candidate
reaches the real Backtesting Agent (not a JSON file), (3) governance rejects
CHAMPION/promotion bypasses (incl. `update_status("CHAMPION")` → rejected at DB boundary).

## E. Execution phases

- **A** — this plan, pristine archive, baseline (done).
- **B** — port + fix core modules → `src/nexus_scalp/strategy_research/` (D1–D12).
- **C** — real agent adapters + sequential dispatch + BLOCKED_DATA_UNAVAILABLE path.
- **D** — worker triggers + dashboard states.
- **E** — 30-area tests + E2E + 3 proofs; regression bundle.
- **F** — handover report (Part 18, 24 items), refreshed ZIPs + SHA-256, honest gaps.

Status legend used throughout: `real | research | replay | shadow | fixture` per honesty rules.
