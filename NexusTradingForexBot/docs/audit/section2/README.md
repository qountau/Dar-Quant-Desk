# Section 02 — MT5 Connection, Adapter and Complete Broker Discovery

**SECTION COMPLETE — DECISION: CONTINUE TO NEXT SECTION (pending owner review).**
Circle count: 3/3 clean (Circle 3 after the final change: 525 passed / 7 skipped
across 36 affected-surface test files, 38/38 new contract tests, ruff clean).

**External terminal/account connectivity verification: BLOCKED** (Linux
sandbox — no MetaTrader 5 terminal, no broker account; `MetaTrader5` package
absent). Per mandate §7 this is recorded as BLOCKED and never as PASS. All
test evidence below is OFFLINE CONTRACT evidence and never broker proof.

---

## Per-claim evidence labels (mandate §8)

| # | Claim | Label | Evidence |
|---|-------|-------|----------|
| 1 | MT5 init/shutdown lifecycle is correct and fail-safe (BUG-310/BUG-130 semantics preserved; symbol-resolution cache invalidated on both seams) | **VERIFIED** (offline) | `TestResolutionCacheHygiene::test_cache_cleared_on_disconnect_and_connect`; `test_mt5_reconnect_bug310.py` 10/10 (pre-existing, regression-run ×2) |
| 2 | Terminal/account/server identity + permissions captured with provenance, no credentials in snapshots | **VERIFIED** (offline) | `AccountSnapshot`/`MT5ConnectionState.to_dict` field audit (Circle 1 read); `test_broker_identity_ownership.py` (regression-run); privacy contract in `providers.py`/`diagnostics.py` docstrings |
| 3 | Complete broker catalogue exposed and refreshable; no arbitrary asset-class filtering | **PARTIALLY VERIFIED** | Native `get_symbol_catalog()` = full `symbols_get()` VERIFIED offline + 68→98-name live evidence from 2026-12-17 session (multi-class: FX/metals/indices/crypto — see session logs; PAPER-vs-genuine distinction preserved). Non-native transports repaired (D3) and contract-tested offline. Live catalogue counts against THIS broker = **BLOCKED** (needs Windows terminal) |
| 4 | Alias/suffix resolution never invents names/quotes | **VERIFIED** (offline contract; live spot-checks from 2026-12-17 session) | `TestSharedResolutionLaw` (6/6 incl. fail-closed disabled/unknown cases); one shared law `providers.resolve_symbol_from_catalog` now used by ALL transports (native behavior moved verbatim); live `EURUSD→EURUSDm` repair traced through boot earlier (live evidence in session logs) |
| 5 | Per-instrument contract specs retrievable (broker name, description/path, trade mode, contract size, tick size/value, currencies, volumes, margin, stops/freeze, sessions) | **PARTIALLY VERIFIED** | `TestSpecSnapshotFields` (whitelist incl. select/visible/margin_initial/maintenance/session_* — D4); spec field list audited line-by-line against `symbol_info()` in Circle 1; LIVE per-instrument retrieval = **BLOCKED** |
| 6 | Ticks, historical rates/ticks, time conversion correct (broker↔UTC both directions) | **VERIFIED** (offline) + prior live certification | BUG-188 window-shift symmetry preserved (Circle 1 read of `get_rate_history`/`get_tick_history`); `_BrokerOffsetAutoDetector` law read in full; regression `test_mt5_history_reconstruction.py`, `test_mt5_chunked_history.py`, `test_chart_history_timeframe.py`, `test_broker_history_sync_watermark_bug133.py` all green ×2 |
| 7 | States kept distinct: market-closed ≠ symbol-unavailable ≠ account-restricted | **VERIFIED** (offline design+tests) | `TestStateDistinctions` (per-symbol NOT_FOUND error vs available+tick_stale vs spec trade_mode=0 vs account trade_allowed); `execution/market_entry_gate.py` verdict states (MARKET_CLOSED / WEEKLY_OPEN_GUARD / FRIDAY_CUTOFF / OPEN) traced in Circle 1 |
| 8 | Reconnect + catalogue refresh do not corrupt state | **VERIFIED** (offline) | D2 repair: success-only bounded cache + connect/disconnect invalidation (`TestResolutionCacheHygiene`, 4/4); scanner registry tests `test_multi_instrument_scanner.py`/`test_scanner_engine_interlink.py` green |
| 9 | Clear error handling on partial API failures | **VERIFIED** (offline) | D5 repair `_data_of`/`_require_fields` (`TestRemoteGatewayContract`, 5 error-contract tests); `run_mt5_call` structured diagnostics + failure-storm throttle audited (Circle 1) |
| 10 | Adapter methods traced through the MT5 port into the runtime | **VERIFIED** (trace) | Circle 1 path trace below; adapter-selection matrix (engine_boot/doctor/agents.gateway/runtime_mode/live_engine hot-switch) documented |
| 11 | Offline tests never mislabelled as broker proof | **VERIFIED** | This report's labels; `test_mt5_catalogue_discovery_contract.py` standing docstring; PAPER rows labelled "PAPER-SIMULATED (not a broker listing)" (`TestPaperCatalogue`) |

---

## Circle 1 — read & trace (full-surface read; defect candidates found)

**Status: COMPLETE (read-only).** Files/functions inspected and paths traced:

- `ports/mt5_port.py` (all 268 lines): `IMT5Port` contract; honest UNAVAILABLE
  defaults + provenance snapshots; base `resolve_symbol`→None fail-closed.
  GAP FOUND: no catalogue method declared (→ D3).
- `adapters/mt5/mt5_adapter.py` (2708 lines): `connect`/`disconnect` lifecycle
  (BUG-310 pre-shutdown + always-release, BUG-130 bounded retries,
  account-mismatch fail-safe, terminal identity capture), legacy reads,
  resolution chain (`_symbol_name_of`/`_list_broker_symbols`/`resolve_symbol`/
  `_resolved_symbol`), `connection_state`, catalogue/snapshots (30s stale-tick
  flag), history/orders/deals, chunked `copy_rates_from_pos` (50k), BUG-285
  invalid-OHLC drop + BUG-308 forming-bar marking, `get_tick_history`
  (BUG-188 window shift), calc snapshots, positions/pending/cancel, order
  dispatch/modify/close (PENDING_RETCODE_MAP official MQL5 incl. 10016).
  DEFECTS D1 (tick-history/calc raw-symbol queries), D2 (failure-caching).
- `adapters/mt5/providers.py` (1065+ lines): all snapshot builders + field
  whitelists, `broker_epoch_to_utc`/`normalize_utc`, `get_broker_server_utc_offset_minutes`
  (env > auto-detect > 180; invalid env → default + one WARNING),
  `_BrokerOffsetAutoDetector` (3-agreeing advancing observations, liveness
  window, no adoption from stale streams), `validate_ohlc_bars`.
  DEFECT D4 (spec whitelist gaps).
- `adapters/mt5/diagnostics.py` (all 385 lines): `run_mt5_call` structured
  diagnostics, official `RETCODE_LABELS` (BUG-226-corrected), failure-storm
  throttle with honest SUPPRESSED_N summaries, `MT5ConnectionState` machine.
- `adapters/mt5/mcp_adapter.py` (transport + symbol/tick/history/positions
  methods; write methods = clean read-only refusals): exact-name matching
  only, no catalogue/resolve (→ D3b). NOT instantiated by the runtime (→ D6).
- `adapters/mt5/remote_gateway.py` (all methods): HMAC bridge client;
  hard-key payload parsing (→ D5); no catalogue/resolve (→ D3c).
- `gateway/server.py`: bridge protocol (HMAC verification, demo-only guard,
  mutation deny-all without installed authorizer) delegating to
  `DirectMT5Adapter`; NO catalogue action (→ D3c).
- `adapters/paper/paper_adapter.py` (symbol/spec/tick/history surface):
  symbol-generic conventions (metal/JPY/FX); no catalogue (→ D3d).
- Runtime trace: `multi_scanner._raw_symbols`→duck-typed 3 names→empty on
  non-native transports; `multi_symbol.resolve_broker_symbol`/
  `probe_broker_spelling`; `scanner_integration.build_scanner` (owner-scope +
  max_instruments); `cli/engine_boot` adapter selection (PAPER | Remote
  gateway on non-win32/`gateway` flag | Direct native on win32);
  `live_engine:2464` scanner construction; `market_entry_gate` state verdicts.

## Circle 2 — repairs + contract tests (commands + actual results)

**Status: COMPLETE.** Repairs R1–R5 as tabulated in `defects_and_repairs.md`
(D1–D5; D6/D7 documented boundaries). New offline contract test file
`tests/unit/test_mt5_catalogue_discovery_contract.py` (38 tests) — first run
13 failed (test-side expectation bugs + one lost class constant from a
block-replace), each diagnosed and fixed honestly (no weakened assertions);
final 38/38. Commands actually executed and their results:

- `ruff check` on every touched file → `All checks passed!` (after fixing I001
  import order, F401 unused `re`, B023 loop-binding in the server handler).
- `pytest tests/unit/test_mt5_catalogue_discovery_contract.py` → **38 passed**.
- Affected-surface regression batches:
  - Batch A (18 MT5/broker/MCP/platform files) → **302 passed, 6 skipped**.
  - Batch B (7 paper + 5 scanner/multi-symbol + config startup) → **140 passed, 1 skipped**.
  - Batch C (gateway e2e/secrets, engine boot, doctor) → **71 passed**.
- BLOCKED-evidence probes: `uname -s` → `Linux`; `import MetaTrader5` →
  `ModuleNotFoundError`; `DirectMT5Adapter().connect()` → `False` with honest
  `TERMINAL_ERROR` state and `get_symbol_catalog() == []`.

## Circle 3 — final verification after the last change

**Status: COMPLETE.** After adding the server-side `GET_SYMBOL_CATALOG`
contract test (last change): new file **38/38**; combined affected-surface
re-run **347 passed, 6 skipped** (A-part incl. gateway) + **178 passed,
1 skipped** (B-part incl. new file) = **525 passed, 7 skipped** total; ruff
clean. No regressions; no skipped-then-called-passed summaries.

## Integration & regression evidence

- Section 1 contract tests (`test_config_startup_section1.py`) green in
  Circle 3 (config startup unaffected).
- Pre-existing known failures NOT introduced here (verified at pristine
  `wt_pre`): `test_healthfix_live_profile_convention.py` owner-contradiction
  pin (2026-12-21 ruling pending), e2e hotswitch :365, test_c004 :148 — none
  in the affected batches run here.
- Full-suite sweep remains environment-BLOCKED (JuiceFS saturation) — same
  standing limitation as Section 1; bounded to affected surface per the
  established method.

## Blockers / limitations (standing)

1. **Live broker verification BLOCKED** on this host (see labels). Before
   arming anything beyond SHADOW: run on the Windows host — connect, account
   identity, full catalogue dump + counts, alias resolution against the real
   suffix set, per-instrument spec retrieval incl. sessions/margin, tick/rate
   history windows across the broker-offset, reconnect + catalogue-refresh
   cycles. Label results VERIFIED/FAILED against this report's claims 1–10.
2. MCP transport remains deliberately un-wired (D6) — read-only by contract.
3. `SymbolInfo` legacy model limitation (D7) — snapshot path is authoritative.

## Files changed in this section (no commit — Section 02 prohibits push/commit)

- `src/nexus_scalp/ports/mt5_port.py` — `get_symbol_catalog()` port contract.
- `src/nexus_scalp/adapters/mt5/providers.py` — D4 spec whitelist; shared
  resolution law (`symbol_row_name`/`symbol_row_tradeable`/
  `resolve_symbol_from_catalog`).
- `src/nexus_scalp/adapters/mt5/mt5_adapter.py` — D1 (3 methods), D2 (cache
  hygiene), D3 (delegate resolve to shared law).
- `src/nexus_scalp/adapters/mt5/mcp_adapter.py` — D3b catalogue/resolve +
  alias fallback in symbol/tick lookups.
- `src/nexus_scalp/adapters/mt5/remote_gateway.py` — D3c catalogue/resolve +
  D5 `_data_of`/`_require_fields` on account/symbol/tick/history/positions.
- `src/nexus_scalp/gateway/server.py` — `GET_SYMBOL_CATALOG` bridge action.
- `src/nexus_scalp/adapters/paper/paper_adapter.py` — D3d PAPER catalogue.
- `src/nexus_scalp/application/live/multi_scanner.py` — port-catalogue probe +
  dict-row support.
- `tests/unit/test_mt5_catalogue_discovery_contract.py` — NEW (38 offline
  contract tests, standing NOT-BROKER-PROOF classification).
- `docs/audit/section2/` — this report, `configuration_map.md`,
  `defects_and_repairs.md`.
