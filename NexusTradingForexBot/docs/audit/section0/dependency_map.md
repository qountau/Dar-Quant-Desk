# SECTION 0 — Dependency Map

Commit `6eef95b`. Edges verified by import greps (Circle 1) with re-verification in Circle 2.

## 1. Core layer edges (runtime path)

```
cli/engine_boot ──► application.live_engine (LiveEngine) ──► application.live.*
      │                     │                                     ├── tick_pipeline ──► signals.policy
      │                     │                                     │                 ──► signals.deterministic_smc
      │                     │                                     │                 ──► features.* (50D/70D)
      │                     │                                     ├── decision_executor ──► risk.risk_engine
      │                     │                                     │                     ──► execution.order_manager
      │                     │                                     │                     ──► execution.lifecycle.dispatch
      │                     │                                     └── symbol_context ──► market_data.bar_aggregator
      │                     │
      │                     ├──► adapters (mt5/mt5_adapter | mt5/remote_gateway | paper/paper_adapter)
      │                     ├──► adapters.database (audit, broker_history_sync)
      │                     ├──► model_lifecycle.orchestrator (live_engine.py:1312)
      │                     ├──► configuration.runtime_config ──► configuration.config
      │                     ├──► settings.service (app_settings.db)
      │                     └──► application.live_workers (WorkerSupervisor)
      │
      └──► web.server.create_app (engine_ref) ──► web/*_routes (50 modules)
                  │                              └──► go-api bootstrap (Go plane)
                  └──► agents.router ──► agents.orchestrator.TradingFloor (ON DEMAND)

maintenance.py worker kicks ──► adapters.database.broker_history_sync (HISTORY_SYNC)
                            ──► intelligence.worker (INTELLIGENCE)
                            ──► research.worker (RESEARCH) ◄── strategy_research.trigger
                            ──► strategies.factory.worker (FACTORY)
                            ──► model_lifecycle.worker (TRAINING)
                            ──► shadow.worker (SHADOW)
                            ──► news.worker (NEWS)
                            ──► calendar.worker (CALENDAR)
runtime_loop.py:900         ──► accounting.worker (ACCOUNTING)
```

## 2. Cross-package reference density (external importers, Circle 1 count)

| Package | External modules importing it |
|---|---|
| experience | 31 |
| platform_link, training, governance | 9 each |
| accounting, position_adviser | 7 each |
| labeling | 6 |
| candle_intelligence | 5 |
| incidents, log_shipping | 4 each |
| intelligence | 3 |
| mslie, marketplace, forensics, reporting | 2 each |

## 3. Duplicate-implementation watch list (inconsistent-result risk)

| Duplicate pair | Evidence | Note |
|---|---|---|
| `signals/policy.py:40` vs `execution/order_manager.py:104` `MAX_TOTAL_EXPOSURE` | drift-guard test `tests/unit/test_exposure_constant_sync.py` | Must stay equal; interim=1 per RGC-001 addendum |
| `RiskConfig` (`configuration/config.py:98`) vs `RiskSnapshot` (`configuration/runtime_config.py:93`) vs `agents/risk_agent.py:41` mandate dict | three copies of risk limits; `risk_agent` has `max_entries_per_eat_day: 6` | risk_agent's 6 **mirrors** `configs/dar_quant_desk_mandate.yaml:78` (`maximum_new_trades_per_eat_day: 6`) — see registers.md divergence note (YAML vs 2026-12-22 mandate prompt: 10,000/day + 30/instrument) |
| `research/` (backtest engine) vs `agents/backtest.py` (agent-floor backtest) vs `strategy_research/` (ingestion) | three research surfaces | Different scopes by design; naming collision risk documented |
| Paper adapter spec table vs MT5 `SymbolInfo` | `paper_adapter.get_symbol_info` classification (metal/JPY/FX) vs broker truth | Paper is a simulator by design; JPY fix `54bb823` |
| Legacy `Web/` JS dashboard vs `frontend/` Vite app | two frontends served from one backend | Both mounted; legacy by `web/frontend_assets.py` |

## 4. Import-boundary contracts found (enforced by tests/CONTRACT)

- `governance/` must not import execution (package docstring; CONTRACT).
- `cli/main.py` is a registration facade only; cli leaf modules must not import it (facade docstring).
- `strategy_research/` "Never places orders, never modifies positions, never bypasses
  RiskEngine/OrderManager" (`strategy_research/__init__.py`).
- `ai_providers/adapters/openrouter.py`: "NO HARDCODED ANYTHING: endpoint, model and key
  come from the registry / DPAPI" (line 19).
