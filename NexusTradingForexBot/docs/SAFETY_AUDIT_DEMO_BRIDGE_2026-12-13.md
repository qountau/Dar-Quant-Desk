# Safety / readiness audit — Broker Fleet + MT5 local monitor

**Audit date:** 2026-12-13  
**Scope:** the Broker Fleet UI additions and `tools/mt5_local_bridge/` authored in this workspace, plus the prior Nexus doctor result relevant to runtime readiness. This is a source-level readiness audit, not a broker certification, Windows execution test, financial audit, or security certification.

## Verdict

**NOT READY FOR LIVE TRADING.** The new Broker Fleet UI and local monitor provide a configuration/monitoring prototype, not a complete multi-broker trading product. The underlying Nexus source tree does contain MT5 order-send implementations (`src/nexus_scalp/adapters/mt5/mt5_adapter.py`, `src/nexus_scalp/execution/order_manager.py`); my earlier wording referred to the newly added bridge/UI, not the whole repository, and was too broad. Those existing order paths are not wired to the new fleet UI/supervisor or certified for this requested multi-broker workflow.

The checked-in `configs/base.yaml` defaults to `PAPER`, permits only `XAUUSD`, and carries different risk values than the prompt (0.5% per trade and 2% account drawdown, rather than 1% / 3% daily / 15% kill). I have not changed those limits. `RuntimeLoop.run()` operates on the configured `execution.symbol`; `enabled_symbols` is a signal whitelist, not proof of a multi-symbol scheduling/execution loop. This prevents treating “all pairs” as implemented.

The ZIP built alongside this report is a **source bundle with a DEMO/PAPER monitor prototype**, not a ready multi-broker trading product. No orders were sent, no account credentials were supplied, and no live mode was enabled.

## Findings

### Critical — no working trading engine in this deliverable

The local bridge only calls MT5 terminal/account/symbol-information APIs. It has no order-send, order-modify, or order-close functions. The Broker Fleet page has no order routes. The agent workbench describes planned tasks and reports that no worker is connected; it does not simulate completed agent work. As a result, this deliverable cannot trade either demo or live markets.

### High — required trading safety workflows are absent or unverified

This increment does not yet implement or validate position/history reconciliation, idempotent order recovery, broker-server SL/TP acceptance, spread/rollover/news gates, cost-stressed backtests, daily loss/drawdown enforcement, daily reports, or a complete terminal-crash restart policy. The template values are configuration intent only; no order path consumes or enforces them.

The monitor supervisor restarts a crashed *monitor worker* while its terminal is present. It does not restart an MT5 terminal after a crash, and it intentionally does not relaunch a terminal the user closed. A robust terminal-restart policy needs to distinguish a crash from an intentional close before restarting anything.

### High — Windows/MT5 integration not runtime-tested

The execution environment is Linux and has no user's Windows MT5 installation. Win32 process enumeration, `MetaTrader5.initialize(path=...)`, terminal data-folder writes, the scheduled task installer, and the MQL5 chart monitor were not run on Windows. The MQL5 source has not been compiled in MetaEditor.

### High — repository doctor still has data/model blockers

The last `nexus doctor --fix --yes --json` verification remained **DEGRADED**: there was no broker-sourced `XAUUSD_M1.parquet`, no trained model, and no model serving contract. Other environment/optional checks were uninitialized. No synthetic bars/model were introduced to clear these blockers.

### Medium — dashboard profiles are drafts, not durable configuration

Broker Fleet form state is held in memory for the current page session; JSON export is explicit and does not include a password. It is not yet connected to a persistent Windows profile store or to a trading worker. The UI polls the bridge through the relative `/mt5-bridge/` route, but an actual bridge will only be visible where that proxy/service are installed on the same PC.

### Medium — “scalping allowed” cannot be proven by symbol discovery

MT5 symbol availability and trade mode do not prove that a broker's terms permit scalping, news trading, or particular holding times. This requires broker-specific terms/rules review. A profitable trade count or profitability cannot be guaranteed; robust filters must be allowed to reject all trades.

### Low / contained — local monitor exposure

The monitor binds to `127.0.0.1`, uses a strict loopback host allowlist, and exposes GET-only health/account/symbol status. It never returns passwords. Account login, broker/server identity, terminal path, and symbol inventory are still locally sensitive information; do not expose the port through a LAN/VPS reverse proxy. Future state-changing endpoints would need stronger authentication and authorization.

### Setup requirement — not zero-touch

To have a visible in-terminal status panel, the user must run the user-scoped installer and compile/attach `NexusBridgeStatus.mq5` once per terminal. After that setup, the monitor is designed to start at interactive Windows logon and notice already-open/new terminals within about two seconds. MT5's own install/EA security controls prevent this source bundle from silently attaching an EA without operator action.

## Verification performed

- `npm run build` in `frontend/`: **PASS** (TypeScript + Vite production build).
- `curl` against `/broker-fleet`: **HTTP 200** in the workspace preview.
- `ruff check` for the new bridge and tests: **PASS**.
- `python3 -m py_compile` on new bridge Python files: **PASS**.
- Targeted bridge protocol tests: **6 passed** with pytest plugin autoload disabled (pytest's unrelated global asyncio config warning remains).
- Static grep of `tools/mt5_local_bridge/` for order-send/modify/close API names: **none found**.
- `git diff --check`: **PASS**.
- Full frontend `npm test`: previously **not clean** on this Node 20 environment; several existing tests require newer Node module hooks/TypeScript loader behavior or a running backend. This is not represented as a passing suite.
- Windows MT5/MetaEditor/broker demos: **NOT TESTED**.

## Release gate

Do not use this source bundle as a trading bot. Before a DEMO execution release, add and independently test the Windows bridge-to-worker configuration, candidate selection, per-broker cost model and 2x-cost gate, news/session/rollover gates, server-side SL/TP verification, risk caps, restart/reconciliation/idempotency, and demo order lifecycle. Run the complete Windows MT5 Strategy Tester and demo-account test matrix. Live release requires a separate explicit user authorization and a completed, independently reviewed safety/certification process; it is not part of this bundle.

## Follow-up implementation increment — static DEMO profile gate

A new `tools/mt5_local_bridge/profile.py` validator now rejects non-`DEMO_PAPER` profiles, any drift from the exact user-stated risk/cost-stress values, inline credential fields, unbounded or above-engine-ceiling total exposure, and missing broker-specific symbol/session/news/cost/rollover facts. `configs/mt5_demo/broker.example.yaml` deliberately remains incomplete; invoking the validator on it exits non-zero and reports unresolved inputs. This is a static configuration gate only: it is not imported by the runtime, does not attest a connected demo account, does not launch a trading process, and does not authorize order submission.

Follow-up verification: targeted profile + bridge protocol tests **12 passed**; Ruff, Python compilation, and `git diff --check` **passed**. After the earlier combined run timed out, the execution/risk regression files were rerun separately and passed: order lifecycle (4), canonical execution costs (12), spread gates (23), risk circuit breakers (11), broker symbol repair (17), session/DST (15), and duplicate-deal reconciliation across restart (2). This is unit-test coverage only, not a broker demo execution. Windows/MT5 and the actual broker order lifecycle remain untested.
