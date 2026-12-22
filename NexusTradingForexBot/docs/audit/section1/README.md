# SECTION 1 — Configuration, Settings and Application Startup

**Status: COMPLETE (2026-12-22) — 3/3 clean circles.** Evidence labels per
mandate G. Companion files: `configuration_map.md` (definition → consumption
trace), `defects_and_repairs.md` (D1–D7 + mandate-backed test updates +
pre-existing findings).

## Decision

**SECTION COMPLETE** — the effective configuration is demonstrably correct
(owner-approved mandate E, stricter-wins with recorded divergences), persistent
where intended (settings-DB rehydrate across restarts), and consistent across
all runtime components (RiskConfig / snapshots / RiskEngine / OrderManager /
policy gate). The active instrument universe is dynamically discovered from the
broker catalogue; the static nine-pair list and the XAUUSD-only default are
GONE; gold can never be excluded by historical configuration; an explicit
operator scope restricts LOUDLY (OPERATOR_RESTRICTED + WARN + report). PAPER /
SHADOW / LIVE differentiation verified (default PAPER, BUG-148/212 chain
intact). Grok config surface (mandate F) resolves BLOCKED states honestly.
Per-value provenance recorded (env > yaml > mandate > default > override) and
emitted on the boot log line `runtime_config.provenance …` (proof artifact for
the owner's `logs/info/2026/12/2026-12-22.log`).

## Acceptance checklist

| Criterion | Evidence | Label |
|---|---|---|
| Effective config correct | `TestRiskMandateResolution` (5), snapshot boot trace | VERIFIED |
| Persistent where intended | restart tests (hot_reload + partial_edit, 26) | VERIFIED |
| Consistent across components | `test_exposure_constant_sync`, rgc001 shared-constant | VERIFIED |
| Universe dynamically broker-discovered | `TestDynamicUniverse` (5) | VERIFIED |
| Static 9-pair list never silently overrides catalogue | default empty scope; loud OPERATOR_RESTRICTED | VERIFIED |
| No silent XAUUSD-only reversion / gold exclusion | `test_govern_universe_injects_catalogue_into_policy` | VERIFIED |
| PAPER/SHADOW/LIVE differentiated | `test_mode_default_is_paper_never_silent_live` + BUG-148/212 trace | VERIFIED |
| Reloads / restarts | hot_reload + partial_edit suites | VERIFIED |
| Missing env vars | `test_missing_env_vars_leave_mandate_defaults_intact` | VERIFIED |
| Invalid values | `test_invalid_values_are_refused_atomically` | VERIFIED |
| Conflicting sources | `test_conflicting_sources_env_beats_yaml` (D6 repair) | VERIFIED |
| Unavailable Grok credentials | `TestGrokConfig` (4) — BLOCKED, never fabricated | VERIFIED |
| Risk mandate propagation (mismatch identified + source, never silently changed) | `test_entry_caps_resolve_stricter_wins_and_record_divergence` | VERIFIED |
| Full-suite regression sweep | 785-file sweep blocked by environment (JuiceFS I/O saturation, ~1%/35min) | **BLOCKED** — replaced by the complete affected-surface sweep (91 files, all greps of touched symbols) |

## Circle log

| Circle | Scope | Result |
|---|---|---|
| C1 (trace) | Full config-chain trace: YAML/env/CLI/settings-DB/snapshots/defaults/mode/universe/risk/Grok/startup-shutdown | FAILED — 5 defects (D1–D5) → repair phase |
| C2 (repair verification) | Repair builds + affected-surface sweep | Found D6 (env<yaml precedence), D7 (empty-scope validator broke restart persistence) + 3 repair bugs + stale pins → repaired → RESET |
| C3 attempt | Core set run | Found agent18 `[]`-as-impossible-shape pin vs D7 → updated (mandate-backed) → RESET |
| **C1 (final)** | Core verification set (16 files, 226 tests) | **CLEAN** 226/226 |
| **C2 (final)** | Core verification set | **CLEAN** 226/226 |
| **C3 (final)** | Core verification set | **CLEAN** 226/226 |

Affected-surface sweep (91 files) ran post-repair in 4 batches: 991 passed,
64 skipped, only the 3 pre-existing items below remained (each proven on the
pristine tree at d683a78 — NOT converted to PASS, recorded per mandate G).

## Pre-existing findings (recorded, NOT resolved — owner ruling / future audit)

1. `test_healthfix_config_bootstrap.py::test_first_run_creates_loadable_config`
   — repair template `mode: "LIVE"` (owner instruction 2026-12-21) vs the
   test's "must never default to LIVE". **Proven pre-existing at d683a78.**
2. `tests/e2e/test_download_ready_hotswitch_hotreload.py::…mode_switch_paper_to_live_and_back`
   — e2e fixture boots SHADOW where the test expects PAPER.
   **Proven pre-existing at d683a78** (same assertion).
3. `test_state_contradiction_forensics.py::test_c004_mode_log_is_edge_triggered`
   — a PAPER→LIVE truth change is not re-logged (`:148`).
   **Proven pre-existing at d683a78** (same assertion).
4. `_specs_dict` trade_mode convention (`0` treated as OK) — read-only
   observation; adapters rely on it; left untouched.

## Files changed (this section)

- NEW `src/nexus_scalp/configuration/mandate.py` — mandate-E table + resolver.
- NEW `tests/unit/test_config_startup_section1.py` — 18 contract tests.
- Repaired: `configuration/config.py` (mandate defaults, empty scope, GrokConfig,
  env>yaml), `configuration/runtime_config.py` (snapshot defaults, provenance,
  empty-scope validator), `application/live/multi_scanner.py` (catalogue
  discovery + loud scope), `application/live/multi_symbol.py` (scope semantics,
  catalogue-driven discover_universe), `application/live/scanner_integration.py`
  (build_scanner + govern_universe catalogue-driven), `signals/policy.py` +
  `execution/order_manager.py` (`MAX_TOTAL_EXPOSURE=3`), `application/live/runtime_loop.py`
  (repair path restored to D-34 contract).
- Mandate-backed test updates: 10 files (see defects_and_repairs.md).
- Ruff: clean on all touched files.
