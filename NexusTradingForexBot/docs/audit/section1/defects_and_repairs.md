# SECTION 1 — Defects, Repairs and Regression Tests (2026-12-22)

Three-circle protocol: a defect = record + root-cause + repair + regression
test + neighbour re-runs + circle reset. Nothing below was "fixed" by
weakening a test or deleting a safeguard; every expectation change is tied to
an explicit owner mandate (D/E, 2026-12-22) and documented in the test itself.

## Repaired defects (source changes)

| # | Defect | Root cause | Repair | Regression test |
|---|---|---|---|---|
| D1 | Static universe gate: hardcoded 9FX+XAUUSD fallback, allowlist-only discovery ("never enumerate the catalogue"), `max_instruments=len(allowlist)` cap | 2026-12-21 owner order encoded as permanent defaults | Catalogue always enumerated; `enabled_symbols` = explicit scope (default empty); loud `OPERATOR_RESTRICTED`; cap from `multi_symbol.max_instruments` (512) | `TestDynamicUniverse` (5 tests) + rewritten `test_owner_universe_is_scope_and_discovery_is_catalogue_driven`, `test_govern_universe_never_expands_beyond_approved` |
| D2 | Silent XAUUSD-only reversion: `enabled_symbols` default `["XAUUSD"]`, snapshot default `("XAUUSD",)`, policy gate default | Historical ruling left in defaults | Default = empty scope; policy gate keeps fail-closed default but WARNs (`policy.universe_unresolved`) and gets the catalogue injected at boot | `test_default_scope_is_empty_never_xauusd_only`, `test_govern_universe_injects_catalogue_into_policy`, `test_symbol_whitelist_w3.py` (updated ruling pin) |
| D3 | No per-value source recording | Snapshot labels existed only at document level | `RuntimeConfiguration.field_provenance` (env > yaml > mandate > default > override) + boot log line | `TestProvenanceAndPrecedence` (3 tests) |
| D4 | Risk defaults were placeholders (2.0/0.5/1/unlimited/UTC); `MAX_TOTAL_EXPOSURE=1` interim; entry caps ignored | Mandate E not implemented; 1-vs-3 unresolved | `configuration/mandate.py` resolver (stricter-wins + divergences); defaults everywhere derive from it; `MAX_TOTAL_EXPOSURE=3` both modules | `TestRiskMandateResolution` (5 tests) + `test_rgc001_exposure_constant_is_shared_by_both_gates` (pin updated per its own docstring), `test_exposure_constant_sync.py` |
| D5 | Grok config surface absent | Not built | `GrokConfig` + honest `resolve_credential()` BLOCKED states (mandate F) | `TestGrokConfig` (4 tests) |
| D6 | **Env vars did NOT override YAML** (explicit pydantic init kwargs beat env) contradicting the documented precedence | `load_from_yaml` passed YAML as init kwargs | Loader drops YAML keys shadowed by `NSE_*` vars; env source fills them through the same validators | `test_conflicting_sources_env_beats_yaml` |
| D7 | `execution.enabled_symbols` validator REJECTED empty lists -> every persisted empty scope made the whole rehydrate batch fail atomically (restart persistence broke) | Old "whitelist must be non-empty" rule | Empty = valid (no scope) | restart tests in `test_runtime_config_hot_reload.py` / `test_runtime_config_partial_edit.py` (green) |

## Test-expectation updates (all mandate-backed, documented in-file)

1. `test_multi_instrument_scanner.py::test_rgc001...` - pin 1 -> 3 (the test's own docstring instructs "on owner resolution update the constant + this pin").
2. `test_policy_exposure_limits.py` - 9 ceiling-relative scenarios now derive `total_exposure` from `MAX_TOTAL_EXPOSURE` (gate semantics unchanged; the ceiling value moved by owner mandate).
3. `test_bug258_reversal_risk_bypass.py` - position-count scenario fills to the ceiling (`range(MAX_TOTAL_EXPOSURE)`) instead of assuming 1.
4. `test_config_contract_agent18.py::test_snapshot_flat_roundtrip_keeps_whitelist` - default whitelist pin `["XAUUSD"]` -> `[]` (mandate D).
5. `test_symbol_whitelist_w3.py::test_config_default_matches_ruling` - ruling superseded by mandate D; default `[]`.
6. `test_multi_symbol_runtime.py` - universe tests rewritten to mandate-D semantics (scope + catalogue + loud restriction), never deleted.
7. `test_scanner_engine_interlink.py` - fixture seeds an EMPTY scope per mandate D (per-instance, no cross-test leakage).
8. `test_runtime_config_partial_edit.py` - 4 stale default pins (2.0/0.5) -> mandate defaults (5.0/0.25).

## Pre-existing findings (NOT introduced by Section 1; recorded, not resolved)

| Finding | Evidence | Disposition |
|---|---|---|
| `test_healthfix_config_bootstrap.py::test_first_run_creates_loadable_config` - repair template is `mode: "LIVE"` (owner instruction 2026-12-21, commit a55ede6) vs the test's "must never default to LIVE" | **Proven pre-existing at d683a78** (pristine tree, identical failure) | OWNER RULING NEEDED. Neither test nor template changed. |
| `_specs_dict` treats `trade_mode=0` as OK (`in (0, 4)` convention) - `TRADE_DISABLED` only gates on an explicit `trade_mode_ok=False` from the adapter | Read-only observation; adapters (incl. paper) rely on the 0-default | Left untouched (changing it could gate paper adapters). Recorded for a future audit. |
| Section-0 baseline undercount: healthfix failure was not in the "5 known failures" list | This section's re-runs | Corrected here; Section 0 decision unchanged (its scope excluded this surface). |
