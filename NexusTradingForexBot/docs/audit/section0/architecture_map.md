# SECTION 0 — Architecture Map (Dar Quant Desk / NexusTradingForexBot)

Audited commit: `6eef95b` (branch `main` = `feature/live-scalping-runtime`).
All statements below carry file:line evidence gathered in Circle 1 (2026-12-22).

## 1. Runtime planes

The product runs as **five cooperating planes** around one Python trading core:

| Plane | Technology | Location | Responsibility |
|---|---|---|---|
| Trading core | Python 3.13 | `src/nexus_scalp/` (818 files) | Live tick pipeline, signals, risk, execution, workers |
| Web control dashboard | FastAPI + uvicorn | `src/nexus_scalp/web/` (50 files; `server.py` 4,149 ln) | REST/API, dashboard assets, command center |
| Go sidecar | Go 1.27 | `go-api/` (`module github.com/Opselon/NexusTradingForexBot/go-api`) | Go service plane, built and launched before uvicorn binds (`cli/engine_boot.py:1636`) |
| Frontend (modern) | Vite/TypeScript | `frontend/` | Modern UI build |
| Frontend (legacy) | Vanilla JS | `Web/` (command_center.html, app.js, …) | Command-center dashboard served by the web plane |

## 2. Application startup sequence (evidence-anchored)

Entry points (`pyproject.toml:86-88`):
- `nse` → `nexus_scalp.cli.main:app` (Typer; facade `cli/main.py` → `cli/app_factory.py`)
- `nexus` → `nexus_scalp.release.cli_shim:app`
- `python main.py` → delegates to `NexusTradingForexBot.py` (`main.py:22`)
- `python NexusTradingForexBot.py` — root launcher (args: `--config`, `--doctor`, `--repair`, `--gateway`, `--symbol`, `--mode`, `--no-banner`; `NexusTradingForexBot.py:538-595`)

Boot chain for `nse run` (docstring `cli/engine_boot.py:6-8`, verified call sites):

```
nse run
 └─ cli/engine_boot._run_engine (:835) → _run_engine_locked (:855)
     ├─ DB gate (database gate before any engine construction)
     ├─ adapter selection (native MT5 / Remote Gateway / paper)
     ├─ LiveEngine(...) constructed (:1175; class at application/live_engine.py:235)
     ├─ Go plane built/launched before uvicorn binds (:1636)
     └─ _start_web_and_engine: port probe (BUG-147) → uvicorn.Config (:1653)
         └─ asyncio gather: server.serve() + engine.run_loop() (:1664 comment)
```

Launcher-level safety at import time: `NexusTradingForexBot.py:45-49` installs the
`database.review_lock.install_review_write_guard` **before** any DB access.

FastAPI app factory: `web/server.py:620 def create_app(engine_ref)` — all routers
(`web/*_routes.py`, `web/api_v1/`) mount onto this app; `go_api_bootstrap.py`
manages the Go plane from the web side.

## 3. Runtime sequence (live tick → order)

```
engine.run_loop()
 └─ application/live/runtime_loop.py  run()  (:284)
     ├─ symbol = _repair_symbol(config.execution.symbol)  (:404)          [PRIMARY]
     ├─ _cold_start_warmup(symbol) (:468) → live/warmup.py (HTF seed+reseed)
     ├─ per-tick: _poll_tick (:240) → adapter.get_last_tick
     └─ _process_tick_pipeline(tick, account)  (live_engine.py:3737)
         ├─ _ctx_for(tick.symbol)  (live_engine.py:2743)                   [FOLD]
         │    alias fold via symbols_match → ONE SymbolContext per instrument
         │    (live/symbol_context.py) with broker-spelled BarAggregator /
         │    ScalpFeatureEngine / MarketRegimeClassifier + per-pair
         │    BrokerSpec/symbol_info (d683a78 / b1fe235)
         ├─ ctx.mark_tick(tick) — per-symbol dedup + spread accounting (b1fe235)
         ├─ offset-change watch → aggregator.reset_tick_baseline() (d683a78)
         ├─ ctx.aggregator.process_tick → completed M1 bars (market_data/bar_aggregator.py)
         └─ live/tick_pipeline.py  TickPipeline.run_pre_policy_stages (:~250-857)
             ├─ _sync_runtime_config (hot reload snapshot)
             ├─ liquidity governor warm, regime classification, freshness stamps
             ├─ manage_active_positions (per-ctx symbol_info; b1fe235)
             ├─ warmup gate (:707/:759) → HTF_WARMUP_INCOMPLETE early return
             ├─ inference: ONLY for the model's own symbol
             │    (feature_contract.tick_symbol_allowed; fail-closed b145408)
             ├─ signal_policy.evaluate_probabilities → TradeProposal
             ├─ DET stage (:826-857): deterministic_smc.DeterministicSMCEngine
             │    converts NO_TRADE → DET_SMC_BUY/SELL when MODEL_NOT_AVAILABLE
             └─ return → run_post_policy_stages
                 ├─ G29 live-freshness gate (DET exempt; b1fe235)
                 ├─ news gate, policy exposure gates (signals/policy.py)
                 └─ decision_executor.execute_decision_stage
                     (live/decision_executor.py:264)
                     ├─ risk_engine.evaluate_proposal (per-pair symbol_info)
                     ├─ order_manager.dispatch_order → execution/lifecycle/dispatch.py
                     │    (SAFE_MODE, maintenance, exposure, KILL_SWITCH gates)
                     └─ hedge policy (live_engine._evaluate_hedging_policy)
```

**Multi-instrument path (scanner-driven):**
`live/scanner_integration.scan_and_feed` (:149) → `live/multi_scanner.MultiInstrumentScanner.scan_cycle` (:192) →
per eligible symbol `engine._process_tick_pipeline(tick, account)`.
Contexts are isolated per instrument (one aggregator/feature-engine/regime/warmup each);
one failing symbol never stops the others (symbol_context creation, `live_engine._ctx_for`).

**Worker plane (background services):** `application/live/maintenance.py` kicks
HISTORY_SYNC (:521), INTELLIGENCE (:530), RESEARCH (:539), FACTORY (:554), TRAINING
(:562), SHADOW (:569), NEWS (:576), CALENDAR (:604); `runtime_loop.py:900` kicks
ACCOUNTING. Supervisor: `application/live_workers.py:48 WorkerSupervisor` (timeout
detach + kick-failure isolation). Hygiene runs via `maintenance.py:341-352`
(`hygiene.hygiene_runtime`). Research trigger hook:
`strategy_research/trigger.py` attaches to the RESEARCH worker tick (config-gated).

## 4. Configuration chain (verified)

```
code defaults (configuration/config.py — AppConfig/RiskConfig/ExecutionConfig…)
   < app_settings.db  (settings/service.py:12 "SYSTEM DEFAULTS < INSTALLATION SETTINGS";
     file: <user-data>/databases/app_settings.db — settings/paths.py:17)
     + YAML configs (configs/base.yaml, configs/live.yaml — AppConfig.load_from_yaml, config.py:383)
     + env overrides (config.py docstring: "YAML configurations with fallback to environment variables")
     + runtime hot reload (configuration/runtime_config.py → LiveEngine._sync_runtime_config)
secrets: settings/secret_store.py (DPAPI-backed provider keys; ai_provider_decisions.db)
```

Advisory-only (NOT consumed by runtime): `configs/dar_quant_desk_mandate.yaml` —
header states "the current Nexus live runtime does NOT yet consume it" (line 2).
Strategy research gate: `configs/strategy_research_config.json`
(`strategy_research/trigger.py:21-22`, env `NEXUS_STRATEGY_RESEARCH_CONFIG`).

## 5. Persistence map (verified filename constants)

| Store | Default path | Source |
|---|---|---|
| Settings | `<user-data>/databases/app_settings.db` | `settings/paths.py:17` |
| AI provider decisions | `<user-data>/databases/ai_provider_decisions.db` | `settings/paths.py:61` |
| Audit | `artifacts/audit.db` | `adapters/database/audit_repository.py:193` |
| Trading-floor agents | `artifacts/trading_floor.db` | `agents/store.py:34` |
| News engine | `artifacts/news.db` | `agents/research_agent.py:40` |
| Candle intelligence | `artifacts/candle_intel.db` | `candle_intelligence/config.py:56` |
| PostgreSQL planes | `NSE_PG_TEST_URL` / conn config | `database/fabric/pg_planes.py`, `database/connection_url.py` |
