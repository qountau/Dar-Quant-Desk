# SECTION 0 — Registers

Commit `6eef95b`. Labels: VERIFIED / PARTIALLY VERIFIED / BLOCKED / NOT VERIFIED / FAILED.

## 1. Feature register (advertised vs wired)

| Feature | Advertised where | Wired evidence | Status |
|---|---|---|---|
| Live multi-instrument tick pipeline | README, CONTRACT | `live_engine._process_tick_pipeline` → `tick_pipeline.py`; scanner feed `scanner_integration.py:149` | VERIFIED |
| Alias-fold (canonical+broker spelling = one context) | live/multi_symbol | `live_engine._ctx_for` fold via `symbols_match`; tests `test_multi_symbol_runtime.py` 24/24 | VERIFIED |
| Deterministic SMC signals (DET_SMC) | mandate §5-6 | `signals/deterministic_smc.py`; det stage `tick_pipeline.py:826-857` | VERIFIED |
| Model inference gated to own symbol | feature_contract | `tick_symbol_allowed` (fail-closed `b145408`); test pin | VERIFIED |
| Per-pair broker math (BrokerSpec/symbol_info) | mandate PER-PAIR MATH | `symbol_context.py` + `_sym_info_for` (decision_executor) + `b1fe235/2febe2c` | VERIFIED |
| RiskEngine as sole order authority | CONTRACT | every entry passes `risk_engine.evaluate_proposal` (executor `:756`, hedge `:4137`) | VERIFIED |
| Hot-path circuit breaker | live_engine | `_hot_path_circuit` with shared cross-symbol state | VERIFIED |
| Worker supervisor + 12 background workers | live_workers | kick map (architecture_map §3) | VERIFIED |
| Runtime config hot reload | runtime_config | `_sync_runtime_config` per tick | VERIFIED |
| Model governance / shadow / champion eval | governance, shadow | workers + model_lifecycle orchestrator | VERIFIED |
| News intelligence + LLM analysis | news/ai_service | config-gated LLM (OpenAI-compatible; provider+base_url+model+key) | VERIFIED (config-gated) |
| Strategy Research & Ingestion | strategy_research | trigger on RESEARCH worker; queue/fingerprint/registry | VERIFIED (as ingestion) |
| **Grok API research connection** | strategy_research naming ("GROK_DAILY_RESEARCH_INGESTION", "Grok drop") | **zero HTTP calls in package** (grep verified); intake is file-drop only | **FAILED as API integration — currently file-drop ingestion only** (see §3) |
| Product mandate config consumption | configs/dar_quant_desk_mandate.yaml | header says the **live Nexus runtime** does not consume it — but the agent floor DOES: `agents/risk_agent.py:71` loads it (`NEXUS_MANDATE_YAML` env override) and `agents/execution_mode.py:4` conforms to it | VERIFIED split: agent floor CONSUMES; live runtime ADVISORY |
| **Risk-mandate number divergence** | `configs/dar_quant_desk_mandate.yaml:78-80` vs mandate prompt table (2026-12-22) | YAML: `maximum_new_trades_per_eat_day: 6`, `maximum_entries_per_instrument_per_eat_day: 2`; prompt table: 10,000/day and 30/instrument. All other rows (0.25%/1%/5%/0.75%/2x/3pos/Dar TZ) match exactly | **DIVERGENCE RECORDED** — resolution belongs to the risk-mandate section |
| Daily report 07:00 EAT | reporting pkg | Telegram daily intelligence exists; schedule wiring NOT VERIFIED in Circle 1 | PARTIALLY VERIFIED |
| Go sidecar plane | engine_boot | built/launched before uvicorn (`engine_boot.py:1636`) | VERIFIED (behavior of Go plane itself NOT VERIFIED in this section) |
| Historical replay mode | web replay_routes + paper/replay_source | routes exist | PARTIALLY VERIFIED (end-to-end not traced this section) |

## 2. Agent connectivity map

| Agent (6-agent floor) | Producer of | Consumer of | Runtime cadence | Live-tick path? |
|---|---|---|---|---|
| 1 MarketScannerAgent | scan rows | gateway data | on `TradingFloor.run_pass` (web `agents_router.py:399`, `cli/agents_commands.py`) | NO |
| 2 TechnicalAnalystAgent | analysis rows | scan rows | on demand | NO |
| 3 ResearchAgent (news) | catalyst rows | gateway + `artifacts/news.db` | on demand | NO |
| 4 RiskManagerAgent | risk verdicts | research context + own mandate dict (`risk_agent.py:41`) | on demand | NO |
| 5 ExecutorAgent | paper orders | risk-approved rows | on demand (paper/demo only) | NO |
| 6 MonitorPortfolioAgent | P&L/alerts | positions | on demand | NO |

**Finding (register-grade):** the trading-floor agents are integrated as an **on-demand
pipeline** (web endpoint + CLI commands + tests `test_trading_floor_agents.py`), not as a
periodic runtime service and not in the live tick loop. The live loop has its own
scanner→policy→risk→execution chain (`tick_pipeline`/`decision_executor`). Two parallel
decision stacks exist by design (live engine = production path; agent floor = orchestrated
research/paper pass). Label: VERIFIED (both wired; cadence difference documented).

Other agent-named services (distinct from the floor): `position_adviser` (Layer-2 adviser,
web routes), `ai_providers` orchestrator (position-decision adviser via OpenRouter),
`model_lifecycle` orchestrator, `LearningCycleOrchestrator` (live_engine:1352, config-gated
default-off).

## 3. External AI integration register

| Channel | Location | Transport | Credentials | Live-call evidence | Status |
|---|---|---|---|---|---|
| OpenRouter adapter | `ai_providers/adapters/openrouter.py` | OpenAI-compatible chat completions; endpoint/model/key from registry/DPAPI (line 19) | `settings/secret_store.py` + `ai_provider_decisions.db` | adapter performs HTTP (transport.py); mocked in unit tests | VERIFIED as code path; live call **NOT VERIFIED** (no key in sandbox) |
| News LLM analysis | `news/ai_service.py:205-223` | OpenAI-compatible (`api_base_url`, `model`, `api_key` config) | settings DB/env | config-gated; `news/analysis/pipeline.py` | VERIFIED as code path; live call NOT VERIFIED |
| Strategy factory LLM | `strategies/factory/provider.py` | Optional assisted generation; mirrors news pipeline pattern | secure store | failure-isolated (`PROVIDER_FAILURE`) | VERIFIED as code path; live call NOT VERIFIED |
| internal_ml / system_one | `ai_providers/adapters/internal_ml.py`, `system_one.py` | Internal models | n/a | in-process | VERIFIED |
| **Grok (xAI)** | `strategy_research` naming only (`dispatch.py:75,169`) | **none — file-drop ingestion ("Grok drop")** | n/a | **no HTTP client in package** | **BLOCKED / DISCONNECTED as provider API** — no `XAI_API_KEY` handling, no `api.x.ai` client exists |
| MT5 MCP | `ai_providers/mt5_mcp.py`, `adapters/mt5/mcp_adapter.py` | MCP read-only transport | config-gated | opt-in | VERIFIED (opt-in) |

Grok register note: the master mandate (F) requires a genuine `https://api.x.ai/v1`
integration. **Current state: NOT IMPLEMENTED** — the "Grok drop" is a manual package
ingestion convention. No credential exists in this environment (`XAI_API_KEY` unset), so a
live-authenticated Grok call is **BLOCKED** here; the missing requirements are: client
module, key handling via `settings/secret_store.py`, and the research-context request loop.

## 4. Disconnected-component register

| Component | Evidence | Status |
|---|---|---|
| `configs/dar_quant_desk_mandate.yaml` | file header line 2: "the current Nexus live runtime does NOT yet consume it" | ADVISORY for the live runtime — but **CONSUMED by the agent floor** (`agents/risk_agent.py:71`, `agents/execution_mode.py:4`) |
| Grok API layer in strategy_research | naming only; no HTTP client | DISCONNECTED (label), ingestion pipeline itself VERIFIED |
| `nexus-prototypes/` (root) | prototype tree, no importers from src | DISCONNECTED (by design: prototypes) |
| Root utility scripts (`export_xauusd_m1.py`, `probe_mt5.py`, `query_adviser_db.py`, `write_provenance.py`) | standalone, no importers | UTILITIES (standalone) |
| `hygiene/` worker | safety contract "no-op until implemented" (`hygiene/__init__.py`) | DELIBERATE NO-OP (contract-permitted) |
| Agent-floor periodic cadence | no scheduler kicks TradingFloor.run_pass; only web/CLI on demand | CADENCE GAP (functionality VERIFIED on demand) |
| `mslie` | only 2 external importers (news_liquidity_mslie_routes) | PARTIAL (wired to web only; not in tick path) |
| Legacy `Web/` frontend | served via `frontend_assets.py`; parallel to `frontend/` | VERIFIED dual-frontend (legacy maintained) |
