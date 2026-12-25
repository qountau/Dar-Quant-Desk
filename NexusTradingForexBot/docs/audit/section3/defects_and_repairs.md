# Section 03 — Defects and Repairs (FINAL register)

Dynamic full-universe scanning and scheduling. Circle-1 findings + repair
verification (2026-12-22). **Status: E1–E14 all CLOSED** (repairs applied,
45 regression tests added, 3/3 clean circles after the final change).
All test evidence is OFFLINE (Linux sandbox, no MT5 terminal — external
broker verification BLOCKED, never presented as broker proof).

## E1 (HIGH) — catalogue is discovered ONCE at boot; no refresh, no retirement

- Where: `live_engine._multi_scanner_cycle` builds the scanner and calls
  `si.govern_universe` ONLY on the first cycle; afterwards `scan_cycle` iterates
  the frozen `registry`. `multi_scanner.discover()` only ADDS instruments
  (never retires vanished ones).
- Impact: a broker-added symbol is never discovered without an application
  restart (acceptance explicitly requires this); removed/renamed symbols stay
  in the registry forever (stale-state defect).
- Repair: periodic catalogue refresh in `_multi_scanner_cycle` (cadence-gated,
  catalog_hash-diffed); `discover()` gains retirement semantics (vanished rows
  → RETIRED state, dropped after the refresh); universe re-governed only when
  the catalogue actually changed (idempotent write-back).

## E2 (HIGH) — no explicit per-instrument state machine

- Where: `multi_scanner.InstrumentState` has only
  `eligible/ineligible_reason/execution_ready`.
- Missing vs mandate §4/Section-03 acceptance: DISCOVERED, DATA_AVAILABLE,
  SCANNING, ANALYSIS_READY, OPPORTUNITY_DETECTED, SIGNAL_GENERATED +
  TEMPORARILY_UNAVAILABLE, BROKER_RESTRICTED, INSTRUMENT_DISABLED,
  INSUFFICIENT_DATA, REJECTED_WITH_REASON.
- Repair: `state` + `state_reason` fields with that exact vocabulary, one
  audited transition helper, transitions driven from discover/scan/feed;
  surfaced in `to_dict` (reports + dashboard).

## E3 (MEDIUM-HIGH) — spread/freshness gates are XAU/FX-only (hidden class bias)

- Where: `multi_scanner._display_pip` (JPY/XAU/other) + `spread_caps` default
  `{"XAU": 25.0, "FX": 8.0}`; everything not XAU/JPY lands on the FX pip scale
  and FX cap — an index at 4500 with a 0.25 spread computes "2500 pips" and is
  never `execution_ready` (indices/energy/crypto/other silently gated out).
- Repair: class-aware classification (FX/JPY, METAL, INDEX, ENERGY, CRYPTO,
  OTHER) from specs + name; per-class pip scales and caps; unknown class is
  LABELLED and never gated by a wrong-class cap.

## E4 (MEDIUM-HIGH) — remote fetches block the event loop from the scan cycle

- Where: `scanner_integration.scan_and_feed.fetch` calls
  `adapter.get_last_tick(sym)` synchronously (inline in the event loop) even
  for `RemoteMT5GatewayAdapter` — while `RuntimeLoop._poll_tick` deliberately
  offloads remote reads with `asyncio.to_thread` ("native MT5 reads share
  driver state, so those remain inline; remote is offloaded").
- Impact: one slow/hung remote call (3s transport timeout × many symbols)
  stalls the primary tick loop AND serial sibling scans ("one slow symbol must
  not stall unrelated symbols"; "must not starve critical runtime work").
- Repair: async fetch mirroring `_poll_tick`'s policy exactly (remote →
  to_thread; native/paper inline by the documented driver-state rule),
  bounded by the existing scan semaphore.

## E5 (MEDIUM) — dashboard universe verification is broken three ways

- Where: `web/api_v1/multi_symbol.py` calls
  `discover_universe(adapter, approved or None)` passing a LIST where
  `discover_universe` expects a CONFIG (`owner_universe(config)` reads
  `.execution.enabled_symbols`) → the scope is always empty (silent semantic
  loss). Additionally `multi_symbol.discover_universe` probes stale method
  names (no `get_symbol_catalog` — the Section-02 port contract) and
  stringifies rows (`str(s).strip()`) → garbage names on dict/object rows.
- Repair: fix the call site (pass the engine config); teach `discover_universe`
  the port catalogue probe + `symbol_row_name`; keep the pinned
  `test_owner_universe_is_scope_and_discovery_is_catalogue_driven` semantics.

## E6 (MEDIUM) — dashboard counts double-count canonical + broker spelling

- Where: `govern_universe` writes BOTH canonicals and broker spellings into
  `execution.enabled_symbols` (D-34 ticket-matching contract) and
  `multi_symbol_status` iterates that list 1:1 → one suffixed instrument
  becomes two "instruments" rows (and `approved_universe` inflates).
- Repair: fold-dedupe the dashboard instrument rows (one row per instrument
  carrying both names), and surface scanner registry counts (discovered/
  eligible/stale/retired) directly so counts reconcile to scanner records.

## E7 (MEDIUM) — `/api/v1/market/symbols` shows the single primary symbol only

- Where: `web/api_v1/market.py::market_symbols` returns
  `[engine.config.execution.symbol]`.
- Impact: the dashboard's symbol list contradicts the multi-universe runtime
  (acceptance: dashboard counts reconcile to runtime records).
- Repair: return the active governed universe (fold-deduped, primary flagged),
  falling back to the configured symbol when the universe is not yet governed.

## E8 (MEDIUM) — history-seeding SymPass iterates the OPERATOR SCOPE, not the universe

- Where: `live_engine._multi_scanner_cycle` seeding loop iterates
  `scanner.allowlist` — which is the explicit operator scope and is EMPTY by
  default → with default config NO non-primary instrument is ever history-
  seeded, while the comment says "ONE unseeded APPROVED instrument per cycle".
- Repair: iterate the governed universe (fold-deduped registry symbols),
  one per cycle bound preserved (the backpressure stays).

## E9 (LOW-MEDIUM) — agents-stack scanner has a hardcoded 7-pair watchlist

- Where: `agents/scanner_agent.py::DEFAULT_WATCHLIST` (7 pairs) —
  `MarketScannerAgent.run` scans exactly this list (scanner entry point,
  driven by CLI `agents_commands` + web `agents_router`).
- Repair: derive the watchlist from the broker catalogue via the gateway
  adapter (`get_symbol_catalog` + shared row-name law) with the static list
  demoted to a LABELLED fallback when no catalogue is available.

## E10 (LOW) — dead scheduling knob `max_symbols_per_pass`

- Where: `configuration/config.py::MultiSymbolConfig.max_symbols_per_pass = 10`
  — declared but consumed NOWHERE (configuration mismatch).
- Repair: wire it as the per-pass scan budget with fair round-robin rotation
  (0 = scan the full eligible set per pass — the current real behavior);
  prioritise never-scanned instruments first so new entries establish data.

## E11 (LOW) — dead approved-universe constants/helpers

- Where: `multi_symbol.APPROVED_FOREX_UNIVERSE` (9 pairs) +
  `APPROVED_METALS_UNIVERSE` + `_APPROVED_FOREX/_APPROVED_METALS` — no caller
  anywhere (src or tests) since owner_universe became scope-only.
- Repair: delete the dead helpers/constants (a static list must never be a
  final authority; leaving them invites misuse). `probe_broker_spelling` /
  `resolve_broker_symbol` stay (used).

---

## REPAIR VERIFICATION NOTES (post-repair, test-driven)

- **E6 CORRECTED (honest)**: the API handler (`web/api_v1/multi_symbol.py`)
  ALREADY fold-dedupes `approved`/`instruments` via `symbols_match` — the
  hypothesised double-count does not occur there. The REAL E6 gap was
  (a) the broken `discover_universe` call (E5) and (b) scanner/runtime
  counts never surfaced for reconciliation. Repair = `scanner` block
  (registered/eligible/states histogram/last-cycle metrics) +
  `scanner_state`/`scanner_state_reason` per instrument row.
- **E12 (NEW, found by `TestSchedulingBudget`)**: budget rotation cursor was
  invalid across passes — the selection order was rebuilt from changing
  priority bands, so a cursor position meant different instruments each pass
  and late entries (SYM6m/SYM7m in the harness) could starve indefinitely.
  FIXED: stable sorted rotation base (fair within ceil(N/budget) passes) +
  never-scanned instruments prioritised with their OWN round-robin cursor.
  Regression: `test_rotation_is_fair_no_starvation`,
  `test_never_scanned_instruments_are_prioritised`.
- **E13 (NEW, found by `TestCatalogueRefresh`)**: `refresh_catalog` never
  re-admitted a RETIRED instrument that reappeared (it only diffed name
  presence), and already-RETIRED absent rows re-reported as "vanished" on
  every refresh (permanent churn → re-govern every interval). FIXED:
  `appeared` includes registry rows in state RETIRED; `vanished` excludes
  already-RETIRED rows. Regression: `test_reappearing_symbol_is_readmitted`,
  `test_cap_out_symbols_are_not_churn`.
- Harness corrections (NOT test changes): the two stub `_Scanner.scan_cycle`
  signatures in `tests/unit/test_multi_symbol_runtime.py` now match the real
  method (`budget` keyword-only) and await coroutine fetchers — expectations
  unchanged (24/24 still pass). `_Port` fixtures in the new tests carry
  `resolve_symbol` (real-adapter shape); a separate test pins the honest
  resolver-less behaviour (row name is the truth, never invented).
- Dead code removed with the repairs: `_display_pip` (superseded by
  `_CLASS_PIP`/`instrument_class`),
  `APPROVED_FOREX_UNIVERSE`/`APPROVED_METALS_UNIVERSE`/`_APPROVED_*` (E11).
- New test file: `tests/unit/test_universe_scanner_scheduling.py` — 42 tests
  covering E1–E11 + E12/E13 regressions (states, class gates, budget/rotation,
  refresh/retire/reappear, remote offload, discover_universe rows, dashboard
  reconciliation, agents watchlist, engine-cycle re-govern + seeding).

---

## E14 (FOUND BY CIRCLE-3 ADVERSARIAL — after the E1–E13 pass)

- **Category**: gate arithmetic vs hostile/broken feed data. **Severity**:
  MED-HIGH (wrong `execution_ready` on an impossible quote).
- **Located**: `multi_scanner._refresh_one` spread gate (pre-fix): spread was
  computed unconditionally, so an INVERTED quote (ask < bid) produced a
  NEGATIVE spread and `-inf <= cap` marked the instrument `execution_ready`;
  NaN/inf bid/ask passed `_f()` and reached `ANALYSIS_READY`.
- **Required behaviour**: a tick must be FINITE and NON-INVERTED to count as
  data (mandate: never report readiness without valid evidence).
- **Applied**: rejected with precise reasons —
  non-finite/missing → `TEMPORARILY_UNAVAILABLE / TICK_MISSING_BID_ASK`,
  inverted → `TEMPORARILY_UNAVAILABLE / TICK_INVERTED_QUOTE`;
  `last_fetch_error` set on failure, CLEARED on recovery (no stale errors);
  `load()` now restores recorded state fields and LABELS legacy records
  `REHYDRATED_LEGACY_RECORD` (never presented as fresh discoveries).
- **Repaired in**: `src/nexus_scalp/application/live/multi_scanner.py`
  (`_refresh_one`, `load`). **Status**: CLOSED.
- **Regression tests**: `test_inverted_quote_never_marks_ready`,
  `test_non_finite_tick_never_marks_ready` +
  Circle-3 adversarial family 7 (inverted/NaN/inf/junk + recovery).
- **Post-repair verification**: 3/3 clean circles re-run after this fix
  (Circle 1 source-truth 85 targeted tests; Circle 2 functional/integration
  458 passed / 6 skipped / 21 files; Circle 3 adversarial all-pass +
  41 security/isolation regression).
