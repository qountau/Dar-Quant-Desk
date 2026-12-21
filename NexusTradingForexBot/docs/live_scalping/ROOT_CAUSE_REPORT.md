# ROOT-CAUSE REPORT — why the runtime never executed autonomous multi-pair trades

Branch: `feature/live-scalping-runtime` (worktree state 2026-12-21, uncommitted by
owner instruction). Evidence is source line references in this tree — no guesses.

## 1. Complete execution-path trace (source level)

| # | Stage | Location | State |
|---|---|---|---|
| 1 | MT5 terminal connection | `adapters/mt5/mt5_adapter.py` `_auto_discover_terminal_path`:204, connect path | REAL |
| 2 | Broker symbol discovery | `mt5_adapter.py` raw `mt5.symbols_get()` rows :626 | EXISTS but **not used to build the trading universe** (RC4) |
| 3 | Symbol specifications | `mt5_adapter.py` `get_symbol_info` :534 | REAL |
| 4 | Market data / ticks | `get_rate_history`, `get_broker_tick` (`_resolved_symbol` suffix handling) | REAL |
| 5 | Tick delivery | `application/live/runtime_loop.py` `_repair_symbol` :100–138 | **one configured symbol** (RC2) |
| 6 | Feature/pipeline | `application/live_engine.py` `_process_tick_pipeline` :3463 | REAL, per tick |
| 7 | Strategy/signal | `signals/policy.py` `SignalPolicy.evaluate_probabilities` :227 + gates | REAL, but **whitelist-gated** (RC1) |
| 8 | Strategy registry | `strategies/` base/factory/ichimoku/research_store | REAL, factory single-symbol (RC2) |
| 9 | Risk | `RiskEngine.evaluate_proposal` (called in `execution/order_manager.py`:581,:1366) | REAL |
| 10 | Order proposal → OrderManager | `order_manager.py` `dispatch_order` :1179 | REAL |
| 11 | Exposure gate | `order_manager.py` `_is_exposure_available` :1210 + `signals/policy.py` `_evaluate_exposure_limits` :1929 | REAL, **cap = 1** (RC3) |
| 12 | Broker submission | `execution/lifecycle/dispatch.py` :381 (SAFE_MODE, maintenance window, exposure, volume clamp) | REAL |
| 13 | Broker response / fills | `tickets_cache.py`, `terminal_outcome.py`, `position_tracker.py` | REAL |
| 14 | Position/SL/TP mgmt | `protection_ledger.py`, `position_intelligence.py`, `position_state_machine.py` | REAL |
| 15 | Accounting / experience | `accounting/`, `experience/` (ledger outcome contract `terminal_outcome.py`:71) | REAL |
| 16 | Research / factory | `research/`, `strategies/research_store.py`, `AutonomousLoopWorker` (live_engine.py:1239) | REAL (single-symbol scope, RC2) |
| 17 | Model governance | `model_lifecycle/`, `governance/`, PHASE-10 challenger (live_engine.py:1245+) | REAL |
| 18 | Dashboard | `web/` API + `/alt` console | REAL but displayed the disconnected agent layer (RC5) |

## 2. Root causes (ranked by causal weight)

**RC1 — SYMBOL WHITELIST: XAUUSD-only operator ruling blocks every other pair.**
`signals/policy.py:2274` `_evaluate_enabled_symbols_gate`: “OPERATOR RULING gate
(2026-09-09): XAUUSD-only until multi-symbol is approved”. Ticks for any symbol
outside `enabled_symbols` return `NO_TRADE / SYMBOL_NOT_ENABLED` **before** any
analysis. Defaults hard-code `["XAUUSD"]` in `configuration/config.py:50` and
`configuration/runtime_config.py:90`. → No second pair could ever generate a
proposal. (That 2026 ruling is now explicitly superseded by the owner's
multi-instrument mandate; change governed in `RISK_GOVERNANCE_DECISION_RECORD.md`.)

**RC2 — SINGLE-SYMBOL RUNTIME.** `config.execution.symbol` (singular) drives the
runtime; `StrategyFactory(symbols=[config.execution.symbol or "XAUUSD"])`
(`live_engine.py:1233`); the loop repairs/monitors that one symbol
(`runtime_loop.py:100`). There is no per-instrument registry, no per-instrument
state, no scanner.

**RC3 — `MAX_TOTAL_EXPOSURE = 1` HARD INVARIANT.** `execution/order_manager.py:95`
— “at most one active position OR one pending order, engine-wide”, enforced at
dispatch (`order_manager.py:1210`) and at policy level
(`signals/policy.py:1952`). Even with N pairs enabled, trade #2 is vetoed.
Conflicts with the owner's approved three-position mandate → see
`RISK_GOVERNANCE_DECISION_RECORD.md` for the authorized change.

**RC4 — NO DYNAMIC BROKER DISCOVERY INTO THE UNIVERSE.** The adapter exposes raw
catalogue rows (`mt5_adapter.py:626`) but only for symbol repair/resolution.
Nothing enumerates broker instruments, fetches their specs, or registers them
for monitoring; the universe is a static config list.

**RC5 — THE DASHBOARD "AGENTS" ARE A DISCONNECTED PARALLEL LAYER.**
`src/nexus_scalp/agents/*` (scanner/analyst/risk/executor/monitor) contains **zero
references to OrderManager/dispatch_order** (grep over the package returns
nothing). Its “orders” are `tf_orders` shadow rows in `trading_floor.db`; the
real stack (`SignalPolicy → RiskEngine → OrderManager → DispatchEngine`) never
received them. Everything the dashboard animated came from this layer. This is
why progress looked real but no live trades happened.

## 3. Fix plan (this branch)

| Fix | Content |
|---|---|
| F1 | `MAX_TOTAL_EXPOSURE: 1 → 3` per decision record (both gates keep reading the single constant; all other mandate limits unchanged) |
| F2 | `application/live/multi_scanner.py` — real multi-instrument scanner: broker catalogue discovery (symbols_get + specs + alias/suffix resolution), per-instrument isolated state (tick, spread, bars, freshness, regime, eligibility, readiness), bounded concurrency, scan-cycle metrics, restart-persistent registry |
| F3 | Governed universe expansion: scanner eligibility → `execution.enabled_symbols` union (audited), superseding the XAUUSD-only ruling with an explicit operator-visible change |
| F4 | Multi-symbol strategy contexts: `StrategyFactory.symbols` = eligible set; per-instrument signal evaluation feeds the existing `_process_tick_pipeline` per tick — the central RiskEngine/OrderManager path is the ONLY execution path |
| F5 | Latency/quality instrumentation: scan cycle ms, per-symbol ms, queue depth, stale/dropped ticks, expired signals (mission §7) |
| F6 | `agents/` layer demoted to read-only research overlay — it may never present shadow rows as live orders |

## 4. Honest classification

- REAL today: full single-pair execution stack (ticks → signals → risk → dispatch
  → reconciliation → accounting → experience → research).
- BROKEN: multi-pair autonomy (RC1–RC4), dashboard truthfulness (RC5).
- BLOCKED in this sandbox: live MT5 verification (win32 terminal only) — the
  Windows commissioning package + MT5 test plan carry that, marked BLOCKED
  until run on the owner's machine. Fixtures in tests are labeled fixtures and
  are never presented as broker activity.
