# SECTION 0 — Project Inventory, Architecture and Dependency Map

**Repo:** Dar Quant Desk / NexusTradingForexBot — audited at commit `6eef95b`
(`main` = `feature/live-scalping-runtime`), 2026-12-22.
**Section scope:** inventory only — **no source code was changed** (verified: `git status`
shows only this `docs/audit/section0/` directory added).

## Deliverables

| Deliverable | File |
|---|---|
| Full architecture map (runtime planes, startup sequence, runtime sequence) | `architecture_map.md` |
| Component inventory (every package + root components) | `component_inventory.md` |
| Dependency map (layer edges, duplicate-implementation watch list, boundary contracts) | `dependency_map.md` |
| Feature register · Agent connectivity map · External-AI register · Disconnected-component register | `registers.md` |
| Test baseline (595-file sweep at this commit) | `test_baseline.md` |

## Coverage statement (honest)

- **All 818 Python files under `src/`** are mapped to an inventoried package — mechanically
  verified (completeness script: `packages: 58 missing: NONE`, run in every clean circle).
- **Function-level trace** (line-by-line call/data-flow) covers the runtime core:
  `application/` (LiveEngine, tick_pipeline, decision_executor, symbol_context, warmup,
  multi_scanner, runtime_loop, maintenance, live_workers), `adapters/`, `execution/`,
  `risk/`, `signals/`, `features/`, `configuration/`, `settings/`, `cli/`, `web/server.py`
  boot surface, `agents/` floor, `strategy_research/`, `ai_providers/`.
- **Module-level** (responsibility + callers + status) covers all remaining packages.
- Not inspected in this section: test bodies (baseline captures outcomes only), the Go
  plane internals, frontend internals, `nexus-prototypes/`, and the 11 excluded heavy
  test files.

## Circle log (three-clean-circle rule)

| # | Scope pass | Findings | Outcome |
|---|---|---|---|
| C1-v1 | Build all deliverables from systematic inspection | — | produced draft |
| C1-v2 | Completeness script + register-claim replay | **5 top-level modules unaccounted** (`api_client`, `bounded_map`, `news_context_contract`, `wave_gate`, `__init__`) | **FAILED → repaired inventory, counter reset** |
| C3-v1 | Adversarial: false-disconnect hunt | **`agents/risk_agent.py:71` loads the mandate YAML at runtime** (register said ADVISORY-only); mandate YAML `maximum_new_trades_per_eat_day: 6` + `maximum_entries_per_instrument_per_eat_day: 2` **diverge from the 2026-12-22 mandate prompt (10,000 / 30)** | **FAILED → repaired registers, counter reset** |
| **C1** | Completeness (58 pkgs, NONE missing) + corrected claims (4/4) + deliverables present + code-clean check | none | **CLEAN** |
| **C2** | Config-chain anchors (settings precedence, load_from_yaml) + persistence constants (5/5) + worker-kick lines (4/4) + caller-count replay (accounting 7, governance 9, intelligence 3, training 9, labeling 6 — exact) + 8 structure anchors 1:1 | none | **CLEAN** |
| **C3** | Adversarial: secrets scan (3 regex hits = `sk-` inside "risk-"/"TASK-" words, zero real secrets), disconnected-claims re-verified (agent floor runs only via web/CLI — 2 callers; hygiene no-op contract line), README-advertised stages exist (`ports/mt5_port.py`, `features/inference_validator.py`), baseline files present | none | **CLEAN** |

**Clean-circle count: 3/3 — consecutive, after the last repair.**

## Key register outcomes (detail in `registers.md`)

- Two parallel decision stacks, both VERIFIED: the **live tick pipeline** (production path)
  and the **6-agent TradingFloor** (on-demand via web `agents_router.py:399` + CLI).
- External AI: OpenRouter adapter, news LLM, strategy-factory LLM = real code paths
  (live calls NOT VERIFIED — no credentials in this sandbox). **Grok (xAI) API =
  NOT IMPLEMENTED** — `strategy_research` is a file-drop ingestion pipeline ("Grok drop"),
  zero HTTP calls; `XAI_API_KEY` handling does not exist. Label: BLOCKED/MISSING for live
  connectivity, ingestion pipeline itself VERIFIED.
- **Risk-mandate divergence recorded**: `configs/dar_quant_desk_mandate.yaml` (6 new
  trades/EAT day, 2/instrument) vs the 2026-12-22 mandate prompt (10,000/day, 30/instrument);
  all other risk rows match exactly. The live runtime enforces neither YAML row yet
  (RiskConfig defaults are placeholders) — resolution belongs to the risk-mandate section.
- Disconnected/advisory: `configs/dar_quant_desk_mandate.yaml` for the live runtime,
  `nexus-prototypes/`, root utility scripts; hygiene worker = contract-permitted no-op.

## Test baseline summary (detail in `test_baseline.md`)

885 test files; 595-file sequential sweep at this commit. All failures attributed:
4 files repaired in earlier mandate work, ENOSPC disk-pressure artifacts resolved by
re-runs, and **5 genuinely failing tests in 3 files remain as pre-existing baseline**
(`test_node_runtime_role`, `test_pg_bundled_packaging`, `test_pg_query_logging` ×3).

## Decision

**SECTION COMPLETE** — awaiting the next section prompt.
