# SECTION 03 — CONFIGURATION MAP (dynamic full-universe scanning & scheduling)

⚠ EVIDENCE CLASSIFICATION (standing): every statement below is VERIFIED from
source in this workspace or labelled PARTIALLY VERIFIED / BLOCKED. No external
broker was reachable from this Linux host; nothing here proves live broker
behaviour.

## 1. Configuration keys touched (`src/nexus_scalp/configuration/config.py`)

| Key (under `execution.multi_symbol`) | Before | After | Why |
|---|---|---|---|
| `enabled` | true | unchanged | |
| `per_symbol_contexts` | true | unchanged | |
| `scan_interval_ms` | 1000 | unchanged | adaptive cadence (UpdateScanPeriod port) |
| `scan_fast_ms` | 250 | unchanged | |
| `max_symbols_per_pass` | 10 (**DEAD** — never consumed) | **0** (= full eligible set per pass) wired as the per-pass scan budget with fair rotation | E10. 0 preserves the real prior behaviour (mandate §4: scan every eligible instrument); >0 bounds each pass for backpressure — every instrument is still reached within ceil(N/budget) passes. |
| `catalog_refresh_sec` | — | **NEW, 60** | E1. Cadence of the light catalogue refresh (ONE `symbols_get`-equivalent read per interval; new symbols admitted / vanished retired without restart). |
| `catalog_full_probe_sec` | — | **NEW, 600** | Full spec re-probe + re-govern cadence (catches trade-mode/contract changes on existing registry rows). |
| `deterministic_signals` | true | unchanged | |
| `max_instruments` | 512 | unchanged | catalogue admission CAP (never a scope; beyond-cap symbols are uncatalogued, not churn) |

## 2. Runtime structures (not configuration, but operator-visible)

- **Operator scope** `execution.enabled_symbols`: at boot = explicit operator
  scope (empty = none); after `govern_universe` write-back = the ACTIVE
  universe (canonicals + broker spellings, the D-34 ticket contract). Re-govern
  passes the BOOT-TIME scope (`scanner.allowlist`) explicitly so the written
  back universe never gates itself (E1).
- **Spread caps** `MultiInstrumentScanner.spread_caps` (constructor): default
  `{"XAU": 25.0, "FX": 8.0}` — unchanged semantics for those two classes,
  now applied per CLASS with class pip scales (E3):
  | class | pip scale | default cap | source |
  |---|---|---|---|
  | FX | 0.0001 | 8.0 (`FX`) | unchanged |
  | FX_JPY | 0.01 | 8.0 (`FX_JPY`→`FX` fallback) | unchanged |
  | XAU | 0.01 | 25.0 (`XAU`) | unchanged |
  | METAL | 0.01 | 25.0 (`METAL`→`XAU` fallback) | NEW (was FX-capped: wrong-class gate) |
  | INDEX / ENERGY / CRYPTO | class scale | none by default | NEW: gate SKIPPED (`SKIPPED_NO_CAP`) unless a cap is configured — never FX-gated |
  | OTHER | — | — | labelled; gate SKIPPED (`SKIPPED_NO_CLASS`) — never a wrong-class cap |
- **Adaptive cadence**: hot (spread/freshness anomalies in 5 s window) →
  `scan_fast_ms`, else `scan_interval_ms` (unchanged).

## 3. Instrument lifecycle states (runtime records, E2)

`DISCOVERED → DATA_AVAILABLE → SCANNING → ANALYSIS_READY → OPPORTUNITY_DETECTED
→ SIGNAL_GENERATED`, with terminal/blocked states `TEMPORARILY_UNAVAILABLE`
(FETCH_FAILED / TICK_MISSING_BID_ASK / TICK_INVERTED_QUOTE),
`BROKER_RESTRICTED`, `INSTRUMENT_DISABLED` (trade_mode == 0),
`INSUFFICIENT_DATA` (NO_SPECS / BAD_CONTRACT_SIZE / BAD_DIGITS),
`REJECTED_WITH_REASON` (OPERATOR_RESTRICTED …), `RETIRED` (CATALOGUE_REMOVED).
Every state carries `state_reason` + `state_ts`, sourced from actual runtime
events only. Unknown states are REJECTED (never silently accepted).

## 4. Removed / never added

- `APPROVED_FOREX_UNIVERSE`, `APPROVED_METALS_UNIVERSE`, `_APPROVED_FOREX`,
  `_APPROVED_METALS` (dead static-universe authority, zero references) — E11.
- `_display_pip` (superseded by `_CLASS_PIP`/`instrument_class`).
- `DEFAULT_WATCHLIST` in `agents/scanner_agent.py` REMAINS but is a LABELLED
  FALLBACK only (`watchlist_source: BROKER_CATALOGUE | FALLBACK_STATIC |
  EXPLICIT`) — E9.

## 5. Dashboard surfaces (reconciliation, E6/E7)

- `GET /api/v1/multi-symbol/status` → `scanner` block (registered / eligible /
  states histogram / last cycle metrics) + per-instrument `scanner_state`,
  `scanner_state_reason`, `scanner_freshness_ts`, `scanner_ineligible_reason`
  — counts come STRAIGHT from the scanner registry + `_multi_scanner_last_report`.
- `GET /api/v1/market/symbols` → the ACTIVE universe (fold-deduped,
  `primary` flagged, `count`) — not just the configured primary.
- `web/api_v1/multi_symbol.py` calls `discover_universe(engine.config)` (the
  correct config shape) — E5.
