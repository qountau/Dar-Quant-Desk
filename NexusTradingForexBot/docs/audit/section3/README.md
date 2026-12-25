# SECTION 03 — DYNAMIC FULL-UNIVERSE SCANNING AND SCHEDULING (H-REPORT)

⚠ EVIDENCE CLASSIFICATION (standing, mandate §7): this audit was produced on a
Linux sandbox with NO MetaTrader 5 terminal and NO broker account. All
verification is OFFLINE (source + tests + labelled fixtures). External broker
verification is **BLOCKED** on this host and is **NOT VERIFIED ≠ PASS**. No
real account identifiers, order IDs or credentials appear anywhere in this
report or the referenced files. SHADOW/READ_ONLY only; zero order authority;
no live arming.

---

## 1. DECISION

**Section 03: PARTIALLY VERIFIED — full broker-wide multi-instrument scanning
and scheduling implemented and audited OFFLINE (E1–E14 repaired, 45 new
regression tests, 3/3 clean circles); EXTERNAL BROKER VERIFICATION = BLOCKED
(§2, C2).** The mandated behaviour — complete broker catalogue as the
universe, broker-added symbols discoverable and scheduled WITHOUT restart,
distinct per-instrument states with precise reasons, one bad symbol never
stalling the universe, fair bounded scheduling, and dashboard counts
reconciling to runtime records — is VERIFIED in code and offline tests against
labelled simulated catalogues. What is NOT VERIFIED (and cannot be from this
host): live broker catalogue behaviour, live spread/eligibility gating against
real quotes, and real terminal reconnect/retire interplay. Those remain
BLOCKED and must be re-verified from a Windows host with a real MT5 terminal
before Section 03 may claim live verification. **No code was pushed, committed
or deployed (standing prohibition).**

---

## 2. CLAIMS + EVIDENCE LABELS

| # | Claim | Label | Evidence |
|---|---|---|---|
| A | Active universe = dynamic broker catalogue, expanded to all eligible broker instruments (gold/silver/metals/indices/energy/commodities/crypto); alias/suffix resolution without inventing names; every exclusion carries a reason | **VERIFIED (offline)** | `multi_scanner.discover()` (probe order, resolver convention, `_row_name`); E5 probe + honest rows; tests `test_universe_scanner_scheduling.py` + pinned `test_owner_universe_is_scope_and_discovery_is_catalogue_driven`, `test_govern_universe_expands_enabled_symbols_and_policy` |
| B | Broker-added symbol becomes discoverable + scheduled WITHOUT code edits/restart | **VERIFIED (offline)** | `refresh_catalog()` + `_multi_scanner_cycle` periodic re-govern; test `test_broker_added_symbol_is_discovered_and_governed_without_restart`; adversarial `outage->recovery->retire->readmit` |
| C | Distinct instrument states (DISCOVERED…SIGNAL_GENERATED + blocked states) with precise reasons, re-evaluated on change | **VERIFIED (offline)** | `InstrumentStateName` (12 states) + `set_state` (unknown states rejected) + `to_dict`; tests `TestInstrumentStates` (8) + registry round-trip |
| D | One bad/unsupported symbol never stalls or degrades the rest of the universe; per-instrument error isolation | **VERIFIED (offline)** | `asyncio.gather` + per-symbol try/except + `last_fetch_error`; adversarial slow-sibling (200 ms straggler absorbed); `test_exception_isolated_per_symbol_with_reason` |
| E | Fair scalable scheduling: bounded concurrency, backpressure (`max_symbols_per_pass`), fair rotation, never-scanned prioritised | **VERIFIED (offline)** | `_select_scan_targets` (stable rotation base + own never-scanned cursor); tests `TestSchedulingBudget` + adversarial 500-instrument run (all 500 reached in 60 budgeted passes) |
| F | NO_TRADE/ineligible is a correct outcome with recorded reason; no fabricated signals/probabilities | **VERIFIED (offline)** | gate reasons (TRADE_DISABLED/NO_SPECS/OPERATOR_RESTRICTED/…); E2 trade-mode gate fix (`trade_mode==0` only); states never invented (set_state audited) |
| G | Per-symbol freshness, scan state, last update, precise exclusion reason exposed; dashboard counts reconcile to scanner/runtime records | **VERIFIED (offline)** | `scanner` block + `scanner_state*` fields in `/api/v1/multi-symbol/status`; `/api/v1/market/symbols` universe; tests `TestDashboardReconciliation` |
| H | Remote fetches never stall the tick loop (transport policy mirrored) | **VERIFIED (offline)** | `scan_and_feed.fetch` async + `to_thread` for `RemoteMT5GatewayAdapter` (mirror of `RuntimeLoop._poll_tick`); test `test_scan_and_feed_offloads_remote_reads` |
| I | Live broker catalogue/reconnect/spread behaviour matches these semantics on a real terminal | **NOT VERIFIED — BLOCKED** | No MT5 terminal/broker on this Linux host (S02 external gate BLOCKED, still true). Offline fixtures never prove external connectivity (mandate §7). |
| J | Trade-mode/contract changes on EXISTING instruments are caught within `catalog_full_probe_sec` | **PARTIALLY VERIFIED** | full re-probe path verified offline (`test_broker_added_symbol...` re-govern leg); the 600 s cadence itself is a configuration value, untested against a live broker (blocked with C2). |

---

## 3. DEFECTS (register: `docs/audit/section3/defects_and_repairs.md`)

E1–E11 as audited (see register for exact code locations), plus:

- **E12** (found by tests during repair): budget rotation cursor invalid under
  band reordering → starvation of late entries. **FIXED** (stable sorted
  rotation + never-scanned priority cursor).
- **E13** (found by tests during repair): retired instruments never re-admitted
  by `refresh_catalog`; already-retired rows caused permanent refresh churn.
  **FIXED**.
- **E14** (found by Circle-3 adversarial): inverted quote (ask < bid) computed
  a negative spread → `-∞ ≤ cap` → wrongly `execution_ready`; NaN/inf ticks
  reached ANALYSIS_READY. **FIXED** (`TICK_INVERTED_QUOTE` /
  non-finite rejection + recovery clears errors).
- **E6 correction (honest)**: the hypothesised API double-count does NOT occur
  (the handler already fold-dedupes); the real gap was the broken E5 call +
  missing scanner-record reconciliation — repaired accordingly.

All 14 defects **CLOSED** by repair + regression tests. Two harness
corrections (stub signatures in `test_multi_symbol_runtime.py`) changed NO
expectations.

---

## 4. PER-CIRCLE LOGS (3/3 CLEAN — any defect resets; none after final change)

Final code change = the E14 guard + its 2 regression tests. After it:

**Circle 1 — source truth: CLEAN.**
Complete re-read of changed regions (multi_scanner states/gates/discover/
refresh/scan_cycle/_refresh_one/load, scanner_integration govern/scan_and_feed,
live_engine `_multi_scanner_cycle`, multi_symbol `discover_universe`, both web
handlers, agents gateway/scanner, config). `py_compile` 9 files OK; ruff clean;
85 targeted tests passed (45 new + 40 pinned). Call sites traced (set_state
callers valid; empty-scope semantics preserved; boot scope = probe-resolved
operator scope).

**Circle 2 — functional + integration: CLEAN.**
- `test_multi_instrument_scanner.py + test_multi_symbol_runtime.py +
  test_scanner_engine_interlink.py + test_symbol_whitelist_w3.py +
  test_universe_scanner_scheduling.py + test_trading_floor_agents.py +
  test_api_v1_contracts.py + test_config_startup_section1.py` → **145 passed**
- `test_broker_symbol_repair.py + test_c4_symbol_magic_unlock.py +
  test_gateway_e2e.py + test_remote_gateway.py + test_mcp_adapter_contract.py +
  test_live_engine_regime_state_freshness.py + test_api_v1_strategy_pipeline.py +
  test_command_center_api.py` → **206 passed, 6 skipped**
- `test_mt5_catalogue_discovery_contract.py + test_mt5_providers_phase14.py +
  test_mt5_reconnect_bug310.py + test_linux_mt5_platform.py +
  test_mt5_memory_bounds.py` → **107 passed**
- Total: **458 passed, 6 skipped** across 21 files. (PYTEST BOUNDARY NOTE:
  this is a targeted surface, not the whole 785-file suite — the full sweep is
  BLOCKED by the known JuiceFS time limit; boundary VERIFIED, not hidden.)

**Circle 3 — adversarial: CLEAN.**
Exercise (labelled fixtures, never broker data), all PASS:
1. 500-instrument catalogue, budget=10: all 500 reached within 60 passes, no starvation.
2. Duplicate + garbage catalogue rows → clean registry, no dupes.
3. Empty catalogue → zero refresh churn.
4. Fetch outage → `TEMPORARILY_UNAVAILABLE`+reason → recovery (error cleared) →
   catalogue retire → `RETIRED`+reason → readmit (no restart).
5. Slow-sibling isolation: 8 symbols scanned in 201 ms with a 200 ms straggler.
6. Budget boundaries (-5/0/1e9/"junk"/None/3): safe fallbacks, explicit budget honoured.
7. Tick chaos: inverted / NaN / inf / None / junk quotes all rejected with
   precise reasons; recovery to ANALYSIS_READY with error field cleared.
8. Classification edges (empty/digits/unicode/alias-suffixed names): always a labelled class.
9. Repeated cycles + re-discover: state histogram reconciles to registry.
Plus security/isolation regression: `test_factory_loop_sandbox_e2e.py +
test_bug311_shadow_isolation.py + test_cors_security.py +
test_official_model_tamper_proofing.py` → **41 passed**.

---

## 5. C1 / C2 / C3 EVIDENCE

- **C1 (code/contract evidence)** — **VERIFIED**: full source audit with exact
  file:line defect map (`defects_and_repairs.md`), 45 new contract/regression
  tests (`tests/unit/test_universe_scanner_scheduling.py`), all pinned contracts
  green (govern scope/write-back, boot contexts, scan_and_feed behaviour,
  multi-instrument scan_cycle semantics, W3 whitelist policy untouched).
- **C2 (external broker evidence)** — **BLOCKED**: no MT5 terminal/broker on
  this Linux host; per §7 credentials are never requested and mocks are never
  proof of connectivity. **NOT VERIFIED ≠ PASS.** Required before any live
  claim; re-verify from the Windows terminal host.
- **C3 (runtime/scheduler behaviour evidence)** — **PARTIALLY VERIFIED**:
  scheduler/scanner behaviour exercised end-to-end with the REAL code paths
  against labelled simulated catalogues (states, gates, budget/rotation,
  refresh/retire/re-readmit, dashboard reconciliation, remote-offload policy).
  Live-broker runtime behaviour is covered by C2 and stays NOT VERIFIED.

---

## 6. FILES CHANGED (this section; NOT committed/pushed — standing prohibition)

- `src/nexus_scalp/application/live/multi_scanner.py` — states, class gates,
  budget/rotation, refresh/retire/readmit, trade-mode fix, record hygiene.
- `src/nexus_scalp/application/live/scanner_integration.py` — `govern_universe`
  scope/rep params, async fetch (remote offload), scan budget wiring.
- `src/nexus_scalp/application/live_engine.py` — `_multi_scanner_cycle`:
  periodic catalogue refresh + re-govern (boot-scope), governed-universe seeding.
- `src/nexus_scalp/configuration/config.py` — `MultiSymbolConfig` (E10/E1 knobs).
- `src/nexus_scalp/application/live/multi_symbol.py` — E5 probe/rows, canon-scope
  match, E11 dead-constant removal.
- `src/nexus_scalp/web/api_v1/multi_symbol.py` — E5 call shape, E6 scanner records.
- `src/nexus_scalp/web/api_v1/market.py` — E7 active universe.
- `src/nexus_scalp/agents/gateway.py` + `agents/scanner_agent.py` — E9 catalogue watchlist.
- `tests/unit/test_universe_scanner_scheduling.py` — NEW, 45 tests (E1–E14).
- `tests/unit/test_multi_symbol_runtime.py` — 2 stub harness corrections (expectations unchanged).
- `docs/audit/section3/` — this report + `defects_and_repairs.md` + `configuration_map.md`.
