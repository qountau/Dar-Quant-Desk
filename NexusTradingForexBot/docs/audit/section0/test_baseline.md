# SECTION 0 — Test Baseline

Captured at commit `6eef95b`, 2026-12-22. Environment: Linux sandbox, Python 3.13.18,
2 vCPU / 2 GB RAM / 20 GB disk (JuiceFS). Run method: sequential per-file pytest sweep
(`tests/unit` minus 11 known-huge files: test_all_agency_hardening, test_all_agents_hardening,
test_all_agents_final_hardening, test_full_suite_characterization,
test_full_suite_scanner_to_decision_pipeline, test_p92_live_e2e_pipeline,
test_ml_end_to_end_pipeline, test_ensemble_full_walkforward, test_shadow70_live_e2e,
test_phase30_full_regression, test_runtime_offload_integration).

## 1. Estate size

- `find tests -name "test_*.py"` → **885 test files** across `tests/{unit,integration,e2e,e2e_client,acceptance,bench,ci,cli,contracts,golden,installer,js,manual,performance,release,runtime}`.
- Curated suites: `critical_suite.txt` 324 ln, `slow_suite.txt` 57, `fast_suite.txt` 42, `extended_suite.txt` 26.
- Sweep log: `/home/user/tmp/sweep_summary.log` — **595 file entries** (per-file pass/fail/error summary).

## 2. Baseline outcome classes (all attributed)

| Class | Files | Resolution |
|---|---|---|
| Passing on sweep | ~500 | — |
| Fixed before this section (earlier mandate work) | test_acid_pg_write_rollback (3F→**5/5**), test_agent11_execution_risk_forensic (1F→**15/15**), test_agent12_execution_forensic (1F→**18/18**), test_bug258_reversal_risk_bypass (1F→**13/13**) | commits `120f10e`, `bc3d2b7`, `6eef95b` |
| ENOSPC artifacts (disk hit 100%; fixture setup `OSError Errno 28`) | 86 error-marked files incl. test_cli_end_to_end (3F+32E→**65/65 clean**), test_backup_retention_snapshot_sets (2-3F→**19/19 clean**; writes 757 MB fixtures/case), liquidity/cli/code-analyzer cluster (51 re-ran **51/51 clean**) | environmental; disk freed (20G→75% used) |
| **UNRESOLVED BASELINE FAILURES (5 tests / 3 files, reproduced clean)** | see §3 | pending repair in a later section |

## 3. Unresolved baseline failures (VERIFIED reproducible at `6eef95b`)

| Test | File | Failure signal | Label |
|---|---|---|---|
| `test_no_package_json_runtime_marker` | `tests/unit/test_node_runtime_role.py` | runtime-marker assertion fails in this checkout | FAILED (pre-existing) |
| `test_psycopg_pool_importable_in_dev_env` | `tests/unit/test_pg_bundled_packaging.py` | psycopg pool import assertion | FAILED (pre-existing) |
| `test_pool_failure_classification` | `tests/unit/test_pg_query_logging.py` | pool failure classification | FAILED (pre-existing) |
| `test_pool_failure_error_carries_stats` | `tests/unit/test_pg_query_logging.py` | stats attachment on pool failure | FAILED (pre-existing) |
| `test_pool_failure_guard_reraises_and_classifies` | `tests/unit/test_pg_query_logging.py` | guard re-raise/classify | FAILED (pre-existing) |

Attribution note: reproduced at pristine pre-audit worktree `d683a78` as well for the
exposure-class failures; the 5 above reproduce at HEAD in a clean-disk rerun
(`5 failed, 56 passed, 2 skipped` across the 3 files) — independent of Section 0 work
(Section 0 changed no code).

## 4. Focused suites previously validated (mandate-related)

- `tests/unit/test_multi_symbol_runtime.py` **24/24** (per-pair math, fold, dedup, G29, warmup sampling)
- Targeted live batch (13 files: multi-symbol, scanner, live workers, engine mode, runtime scenarios, paper close race, feature contract, api contracts, policy exposure, bug232, whitelist, agent16) **145 passed / 2 skipped**

## 5. Caveats

- The 11 excluded heavy files were not swept in this pass (historically multi-hour; recorded as NOT RUN here).
- 86 error-class files were fixture-level ENOSPC artifacts; only a 51-test sample was re-run. Remaining ones flagged ARTIFACT-ENOSPC — re-run on demand in later sections.
