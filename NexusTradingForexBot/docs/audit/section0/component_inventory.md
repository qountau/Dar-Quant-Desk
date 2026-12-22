# SECTION 0 — Component Inventory

Commit `6eef95b`. Status legend: **COMPLETE** = defined responsibility + real caller + known
inputs/outputs + documented connection to next component; **DISCONNECTED** = exists but not
integrated into a runtime path; **ADVISORY** = consumed by nothing at runtime; **PARTIAL** =
integrated but incomplete/placeholder behavior found. Coverage: all 818 files under `src/`
mapped at package level; runtime-core packages verified to function level (see README coverage note).

## A. Trading core — application layer (`src/nexus_scalp/application/`, 27 files)

| Component | Path | Responsibility | In → Out | Real callers | Status |
|---|---|---|---|---|---|
| LiveEngine | `application/live_engine.py` (5,841 ln; class :235) | Composition root of the live trading engine; owns contexts, workers, hot-path circuit | config+adapter → decisions/orders | `cli/engine_boot.py:1175`, web server engine_ref | COMPLETE |
| TickPipeline | `application/live/tick_pipeline.py` | Per-tick stages: features → policy → det stage → post-policy | tick → TradeProposal | `live_engine._process_tick_pipeline` | COMPLETE |
| DecisionExecutor | `application/live/decision_executor.py` | Proposal → risk eval → dispatch; reversal protocol | proposal → TradeOrder/None | `tick_pipeline.run_post_policy_stages` | COMPLETE |
| SymbolContext | `application/live/symbol_context.py` | Isolated per-instrument state (bars, features, regime, warmup, broker specs) | tick → state | `live_engine._ctx_for` | COMPLETE |
| WarmupService | `application/live/warmup.py` | HTF H1/H4 readiness + reseed | adapter history → warmup state | `runtime_loop:468`, `live_engine._resync_from_broker` | COMPLETE |
| MultiInstrumentScanner | `application/live/multi_scanner.py` | Concurrency-bounded per-symbol scan; broker-symbol registry | tick_fetcher → scan report | `scanner_integration.scan_and_feed` | COMPLETE |
| ScannerIntegration | `application/live/scanner_integration.py` | Scanner cycle + per-symbol feed into the tick pipeline | adapter → pipeline | web/CLI scan endpoints, engine loop | COMPLETE |
| RuntimeLoop | `application/live/runtime_loop.py` | Main tick loop, boot sequence, worker kicks | adapter ticks → pipeline | `engine.run_loop()` | COMPLETE |
| RuntimeMode | `application/live/runtime_mode.py` | Engine mode transitions (LIVE/PAPER/SHADOW) | operator commands → mode | web operator routes | COMPLETE |
| FeatureContract | `application/live/feature_contract.py` | Model feature-block contract + per-tick model-symbol gate | artifact → gate verdict | `tick_pipeline` inference gate | COMPLETE |
| ModelBundleStore | `application/live/model_bundle_store.py` | Model bundle activation + serving-symbol verdict | artifacts → `_serving_model_symbol` | `live_engine` boot | COMPLETE |
| LiveFreshness | `application/live_freshness.py` | Freshness stamps + G29 proposal gate | state → gate verdict | `run_post_policy_stages` | COMPLETE |
| FeedEpoch | `application/live/feed_epoch.py` | Tick dedup/epoch classification (BUG-169) | tick → accept/dup | `runtime_loop` | COMPLETE |
| BarHandler / ChampionSync / HotSwap / Inference / Maintenance / ModelHealth / ShadowRecorder | `application/live/*.py` | Bar finalization, champion sync, hot swap, inference helpers, maintenance cycles, model health, shadow recording | various | engine/maintenance paths | COMPLETE (individually) |
| CommandIntent / LiveSequence / Shutdown / LiveWorkers | `application/*.py` | Intent parsing, boot sequencing, shutdown, WorkerSupervisor (`live_workers.py:48`) | — | engine | COMPLETE |

## B. Adapters (`src/nexus_scalp/adapters/`, 18 files)

| Component | Responsibility | Status |
|---|---|---|
| `mt5/mt5_adapter.py` + `mt5/providers.py` | Native MetaTrader5 adapter (ticks, bars, orders, symbol specs, broker-offset autodetect `providers.py:197`) | COMPLETE |
| `mt5/mcp_adapter.py` | MCP transport adapter (read-only by contract, `config.py:145-150`) | COMPLETE (opt-in) |
| `mt5/remote_gateway.py` + `gateway/` pkg | Remote MT5 gateway client + Windows bridge server (`--gateway` launcher flag) | COMPLETE |
| `paper/paper_adapter.py` | Simulated broker (fills, snapshots; per-pair specs metal/FX/JPY — `54bb823`) | COMPLETE |
| `paper/paper_data.py`, `paper/replay_source.py` | Paper data feed + historical replay source | COMPLETE |
| `database/audit_repository.py`, `audit_write_plane.py` | Audit persistence (`artifacts/audit.db`) | COMPLETE |
| `database/broker_history.py` + `broker_history_sync.py` | Broker history fetch + `BrokerHistorySyncWorker` | COMPLETE |
| `database/dead_letter_store.py`, `executions_idempotency.py`, `provider_store.py` | Dead letters, idempotency, provider decision store | COMPLETE |

## C. Signals & features

| Component | Responsibility | Status |
|---|---|---|
| `signals/policy.py` | SignalPolicy: probability evaluation, spread/RR/exposure gates, policy flip protection | COMPLETE |
| `signals/deterministic_smc.py` | Deterministic SMC engine (sweeps/FVG/premium-discount/session/spread/RR) → DET_SMC proposals | COMPLETE |
| `signals/decision_dedup.py`, `rule_matrix.py`, `stability_controller.py` | Decision dedup, rule matrix, stability | COMPLETE |
| `features/scalp_features.py` | ScalpFeatureEngine (50D vector) | COMPLETE |
| `features/features70.py`, `runtime70.py`, `liquidity_engine*.py`, `liquidity_runtime.py` | 70D contract blocks: news 50-59 + liquidity 60-69 | COMPLETE |
| `features/regime_classifier.py`, `session_time.py`, `temporal.py`, `schema*.py`, `inference_validator.py`, `latency_tracer.py`, `importance.py` | Regime, sessions, schemas, validation | COMPLETE |
| `market_data/bar_aggregator.py` | M1 aggregation + fail-closed symbol guard + `reset_tick_baseline()` | COMPLETE |
| `models/scalp_net.py`, `attention.py`, `calibration.py` | PyTorch model definitions | COMPLETE (research-side) |

## D. Risk & execution

| Component | Responsibility | Status |
|---|---|---|
| `risk/risk_engine.py` | RiskEngine: evaluate_proposal, dynamic sizing, drawdown/concurrency/lot gates | COMPLETE |
| `risk/circuit_breakers.py` | Daily loss budget, consecutive-loss cooldown (BUG-252) | COMPLETE |
| `risk/portfolio_guard.py`, `live_portfolio_authority.py`, `concurrency_policy.py`, `drift_breaker.py`, `runtime_safety.py`, `sizing_policy.py`, `time_policy.py`, `paper_parity.py` | Portfolio guardrails, safety state, sizing, time policy | COMPLETE |
| `execution/order_manager.py` (OrderLifecycleManager) | Order dispatch delegation, exposure count (`:1226-1249`), AI reversal (`:1263`) | COMPLETE |
| `execution/lifecycle/dispatch.py` (DispatchEngine) | Entry router: KILL_SWITCH/SAFE_MODE/maintenance/exposure gates (`:407-`) | COMPLETE |
| `execution/lifecycle/{exit_policy,protection,reconciliation,pending_orders,ticket_state,scoring}.py` | Exit policy, SL protection, reconciliation | COMPLETE |
| `execution/market_entry_gate.py`, `local_authorization.py`, `terminal_outcome.py`, `recovery_budget.py`, `position_*`, `tickets_cache.py`, `order_write.py`, `protection_ledger.py` | Entry gate, local auth, terminal outcomes, position tracking | COMPLETE |

## E. Configuration & settings

| Component | Responsibility | Status |
|---|---|---|
| `configuration/config.py` | AppConfig/RiskConfig/ExecutionConfig… YAML+env load (:383) | COMPLETE |
| `configuration/runtime_config.py` | Frozen snapshots + hot reload (RiskSnapshot :93-112) | COMPLETE |
| `settings/service.py` | SettingsService: code < app_settings.db precedence (:12); `load_settings_service` (:1028) | COMPLETE |
| `settings/secret_store.py`, `paths.py`, `provider_options.py` | DPAPI secrets, user-data paths | COMPLETE |
| `configs/*.yaml`, `configs/strategy_research_config.json` | Runtime configs | COMPLETE (consumed) |
| `configs/dar_quant_desk_mandate.yaml` | Product mandate record | **PARTIAL** — live runtime does NOT consume it (header line 2), but the agent floor does (`agents/risk_agent.py:71`) |

## F. Persistence & database (`database/`, 50 files)

Engine/migrations (`engine.py`, `migrate_engine.py`, `migration/`), drivers (`drivers/` incl.
`postgres_driver.py`), PG write plane (`fabric/pg_planes.py`), gates (`gate.py`,
`maintenance_gate.py`), log store, audit read, dedup guard, manifest. Status: COMPLETE.
Interim constant note: `MAX_TOTAL_EXPOSURE` sync requirement between `signals/policy.py:40`
and `execution/order_manager.py:104` is pinned by `tests/unit/test_exposure_constant_sync.py`.

## G. Agents — 6-agent trading floor (`agents/`, 15 files)

`TradingFloor` orchestrator (`agents/orchestrator.py:24`): scanner → analyst → research →
risk → executor(paper) → monitor (`run_pass(:37)`). Persistence `artifacts/trading_floor.db`.
Entry: `web/agents_router.py:28,399` (`get_floor().run_pass(execute=…)`) and
`cli/agents_commands.py`. **NOT called from the live tick loop** (verified: `live_engine`'s
"orchestrator" refs are `model_lifecycle.orchestrator`, not the agent floor). Status:
COMPLETE as an on-demand pipeline; runtime-cadence integration = see registers.md.

| Agent | File | Role |
|---|---|---|
| 1 MarketScanner | `scanner_agent.py` | Multi-pair adaptive scan |
| 2 TechnicalAnalyst | `analyst_agent.py` | Technical + AI analyst |
| 3 Research | `research_agent.py` | News/catalyst/sentiment (`artifacts/news.db`) |
| 4 RiskManager | `risk_agent.py` | Deterministic safety gate (own mandate dict; NO LLM) |
| 5 Executor | `executor_agent.py` | Paper/demo execution only |
| 6 Monitor | `monitor_agent.py` | Positions, P&L, alerts + learning summaries |

Support: `gateway.py` (MT5/paper data gateway), `store.py`, `contracts.py`, `ta.py`,
`learning.py` (daily self-improvement), `backtest.py`, `execution_mode.py` (owner LIVE-arming switch).

## H. Research & model stack

| Component | Responsibility | Status |
|---|---|---|
| `research/` (50 files) | Strategy Research, Backtesting & Validation Engine (dataset, walk-forward artifacts, candidates, evidence, `worker.py:53 ResearchWorker`) | COMPLETE |
| `strategy_research/` (14 files) | Strategy Research & Ingestion: queue/fingerprint/duplicate-detect/registry/gating; trigger attaches to RESEARCH worker tick (`trigger.py`); intake = **file drop** ("Grok drop", `dispatch.py:169`), no HTTP (verified: zero urllib/requests/httpx/aiohttp in package) | COMPLETE as ingestion pipeline; external-provider connection = see registers |
| `model_lifecycle/` (30 files) | Model Lifecycle & Challenger; `worker.py:41 TrainingWorker`; `orchestrator.py ModelLifecycleOrchestrator` (wired `live_engine:1312`) | COMPLETE |
| `model_lab/`, `model_generation/`, `model_provisioning/` | Dev lab, generation pipeline, first-run model acquisition (BUG-293) | COMPLETE |
| `shadow/` (23) + `shadow/shadow70/` | Shadow trading & champion evaluation; `worker.py`/`shadow70/worker.py` | COMPLETE |
| `training/` (8) | Training & online adaptation | COMPLETE |
| `governance/` (12) | Model governance (no-execution-imports contract) | COMPLETE |
| `strategies/` (19) | Seedable built-in strategies + factory (`factory/worker.py:46 AutonomousLoopWorker`, optional LLM provider `factory/provider.py`) | COMPLETE |

## I. Intelligence & context services

| Component | Responsibility | Callers | Status |
|---|---|---|---|
| `news/` (34) | News Intelligence Engine (PHASE 12); `worker.py:40 NewsWorker`; AI analysis `ai_service.py` (OpenAI-compatible LLM) | maintenance kick, web news routes | COMPLETE |
| `calendar/` (6) | Economic event layer; `worker.py:79 CalendarWorker` | maintenance kick | COMPLETE |
| `intelligence/` (12) | Trade Intelligence Brain; `worker.py:50 IntelligenceWorker` | maintenance kick (3 ext refs) | COMPLETE |
| `mslie/` (9) | Market Structure & Liquidity Intelligence | web routes (2 ext refs) | PARTIAL — 2 external refs only |
| `candle_intelligence/` (9) | Candle intelligence (BUG-061), own store | 5 ext refs | COMPLETE |
| `experience/` (16) | Experience Intelligence (decision lifecycle ledger) | 31 ext refs | COMPLETE |
| `accounting/` (9) | Unified accounting/performance; `worker.py:45 AccountingWorker` | runtime_loop:900 | COMPLETE |
| `position_adviser/` (18) | Layer-2 Position Decision Adviser | 7 ext refs, web routes | COMPLETE |
| `incidents/` (15) | Incident correlation; `worker.py:66 IncidentWorker` | 4 ext refs | COMPLETE |
| `forensics/` (16) | Forensic monitoring (TASK-11/12) | 2 ext refs + CLI forensic gate | COMPLETE |
| `observability/` (24) | Logging, task spawner, contract validation | core-wide | COMPLETE |
| `reporting/` (7) | Telegram daily intelligence | 2 ext refs | COMPLETE |
| `marketplace/` (24) | Strategy marketplace (CHG-0056, isolated domain) | 2 ext refs | COMPLETE (isolated by design) |
| `hygiene/` (14) | DB hygiene worker (safety contract: no-op until implemented) | maintenance.py:341 | COMPLETE (deliberate no-op semantics) |
| `log_shipping/` (4) | Opt-in log shipping | 4 ext refs | COMPLETE (opt-in) |
| `platform_link/` (10) | GitHub star verification via NSE-Platform | 9 ext refs | COMPLETE |
| `platform/`, `ports/`, `indicators/`, `labeling/`, `domain/`, `storage/`, `smoke/`, `diagnostics/`, `pr_evidence/`, `release/`, `cli/`, `web/`, `database/`, `gateway/` | Support planes (see dependency_map) | — | COMPLETE |

## J. Root-level components

| Item | Responsibility | Status |
|---|---|---|
| `NexusTradingForexBot.py` | Production launcher (argparse modes; installs review write guard :45-49) | COMPLETE |
| `main.py` | Redirector to the launcher | COMPLETE |
| `Web/`, `frontend/`, `go-api/` | Dashboard planes (see architecture_map) | COMPLETE |
| `scripts/` | build/ci/dev/diagnostics/analysis + `demo_strategy_research.py` demo driver | COMPLETE |
| `tests/` (885 test files; suite lists `critical_suite.txt` 324 ln etc.) | Test estate | see test_baseline.md |
| `.github/workflows/` | ci, docker, go-api, js-tests, docs, dependency locks | COMPLETE |
| `Dockerfile`, `docker-compose.yml`, `installer/`, `training-env/` | Packaging/install tooling | COMPLETE |
| `tools/` | `mt5_local_bridge/` (Windows MT5 bridge, gateway server side), `pg_audit_live_probe.py`, `pg_audit_ui_check.py` | COMPLETE (ops tooling) |
| `third_party/mql5_reference` | MQL5 reference spec (strategy parity source) | REFERENCE |
| `third_party/strategy_research_v1.0.0` | Origin source of `strategy_research/` integration (Mission 4) | REFERENCE |
| `nexus-prototypes/` | Prototype tree (own dist/node_modules) | DISCONNECTED (prototypes, by design) |
| `api/migration` | API migration artifacts | SUPPORT |
| `src/cli/train_model.py` | End-to-end ScalpNet training pipeline CLI (`python -m cli.train_model`), 50D contract, walk-forward; caller: `tests/unit/test_train_model_cli.py` | COMPLETE (training entry point; separate from `nexus_scalp.cli`) |
| `src/nexus_scalp/api_client.py` | Lightweight typed Python client over `/api/v1` (1 external caller) | COMPLETE (utility) |
| `src/nexus_scalp/bounded_map.py` | `BoundedLRUMap` — bounded in-process cache for guard/report caches (4 callers) | COMPLETE (utility) |
| `src/nexus_scalp/news_context_contract.py` | Canonical news-context field order shared across model layers (3 callers) | COMPLETE (contract module) |
| `src/nexus_scalp/wave_gate.py` | Multi-PR wave gate for the push/merge loop (2 callers) | COMPLETE (CI/ops utility) |
| `agents/` (REPO ROOT, not the package) | **Agent-governance documents**: REVIEW_LOCK.md (enforced by launcher `NexusTradingForexBot.py:45-49` review write guard), contracts.md, change_control.md, git_governance.md, runtime_invariants.md, bug_index.json, error_ledger.yaml, taskboard, decisions/ | GOVERNANCE DOCS (launcher-enforced where stated) |
| `CONTRACT.md`, `README.md`, `docs/`, `SAFE_BUNDLE_NOTICE.md` | Documentation | COMPLETE |
| `export_xauusd_m1.py`, `probe_mt5.py`, `query_adviser_db.py`, `write_provenance.py` | One-off utility scripts (root) | UTILITIES (standalone, no callers) |
