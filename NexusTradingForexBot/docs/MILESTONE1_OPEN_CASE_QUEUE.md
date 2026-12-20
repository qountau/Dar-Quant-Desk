# Milestone 1 Original Non-Pass Case Queue

- Immutable original non-pass baseline: **149** cases.
- Latest mapped PASS: **134** (105 previously mapped + 29 individually verified exact cases).
- Still open: **15** (14 `NOT_RETESTED`, 1 `SKIPPED`).
- Historical baseline statuses remain unchanged. Focused PASS closes only the exact original node ID; synthetic/test-only fixtures do not certify production artifacts, external services, or deployment.

## Remaining open cases

| Original status | Latest follow-up | Original node ID | Latest evidence / blocker |
|---|---|---|---|
| ERROR | NOT_RETESTED | `tests/unit/test_db_hygiene_cleanup.py::test_dry_run_writes_nothing` | OPEN — EXACT TEST BLOCKED AT POSTGRESQL SETUP |
| ERROR | NOT_RETESTED | `tests/unit/test_db_hygiene_cleanup.py::test_idempotent_second_run_deletes_nothing` | OPEN — EXACT TEST BLOCKED AT POSTGRESQL SETUP |
| ERROR | NOT_RETESTED | `tests/unit/test_db_hygiene_cleanup.py::test_money_rows_never_touched` | OPEN — EXACT TEST BLOCKED AT POSTGRESQL SETUP |
| ERROR | NOT_RETESTED | `tests/unit/test_db_hygiene_cleanup.py::test_news_children_reconcile_after_cleanup` | OPEN — EXACT TEST BLOCKED AT POSTGRESQL SETUP |
| ERROR | NOT_RETESTED | `tests/unit/test_db_hygiene_cleanup.py::test_postcondition_failure_rolls_back` | OPEN — EXACT TEST BLOCKED AT POSTGRESQL SETUP |
| ERROR | NOT_RETESTED | `tests/unit/test_db_hygiene_cleanup.py::test_r1a_byte_identical_duplicates` | OPEN — EXACT TEST BLOCKED AT POSTGRESQL SETUP |
| ERROR | NOT_RETESTED | `tests/unit/test_db_hygiene_cleanup.py::test_r1b_retry_storm_collapse` | OPEN — EXACT TEST BLOCKED AT POSTGRESQL SETUP |
| ERROR | NOT_RETESTED | `tests/unit/test_db_hygiene_cleanup.py::test_r2_reanalysis_duplicates` | OPEN — EXACT TEST BLOCKED AT POSTGRESQL SETUP |
| ERROR | NOT_RETESTED | `tests/unit/test_db_hygiene_cleanup.py::test_r3_r7_tombstone_disjoint` | OPEN — EXACT TEST BLOCKED AT POSTGRESQL SETUP |
| ERROR | NOT_RETESTED | `tests/unit/test_db_hygiene_cleanup.py::test_r4_runs_duplicates_and_empty` | OPEN — EXACT TEST BLOCKED AT POSTGRESQL SETUP |
| ERROR | NOT_RETESTED | `tests/unit/test_db_hygiene_cleanup.py::test_r5_orphan_children` | OPEN — EXACT TEST BLOCKED AT POSTGRESQL SETUP |
| FAIL | NOT_RETESTED | `tests/unit/test_frontend_release_validation.py::test_build_scripts_parse_in_windows_powershell_and_pwsh` | OPEN — WINDOWS RUNNER REQUIRED |
| FAIL | SKIPPED | `tests/unit/test_liquidity_task02_integration.py::test_task02_15_golden_snapshot_parity` | diagnostics/milestone1-followup/liquidity-contract-current.xml |
| FAIL | NOT_RETESTED | `tests/unit/test_position_adviser_324d_regression.py::test_production_checkpoint_is_12d` | OPEN — AUTHENTIC PRODUCTION CHECKPOINT REQUIRED |
| FAIL | NOT_RETESTED | `tests/unit/test_trust_anchor_provider_portability.py::test_ensure_schema_no_longer_short_circuits_under_pooled_provider[False]` | OPEN — POOLED PROVIDER TEST BACKEND REQUIRED |

## Individually verified exact closures

Each listed original node has exact focused PASS evidence; neighboring/module evidence and provenance limitations are stored per case in the JSON queue. These are local test results, not external or production verification.

| Original node ID | Exact evidence |
|---|---|
| `tests/unit/test_incidents.py::TestMt5LedgerDivergence::test_divergence_detected` | `diagnostics/milestone1-followup/incidents-ledger-divergence-current.xml` |
| `tests/unit/test_official_model_contract.py::test_actual_runtime_loader_accepts_test_trained_fixture` | `diagnostics/milestone1-followup/official-model-contract-open-cases-current.xml` |
| `tests/unit/test_official_model_contract.py::test_behavioral_gate_rejects_other_random_seed` | `diagnostics/milestone1-followup/official-model-contract-open-cases-current.xml` |
| `tests/unit/test_official_model_contract.py::test_staging_runtime_rejects_incompatible_artifacts[fresh]` | `diagnostics/milestone1-followup/official-model-contract-open-cases-current.xml` |
| `tests/unit/test_official_model_contract.py::test_staging_runtime_rejects_incompatible_artifacts[metadata]` | `diagnostics/milestone1-followup/official-model-contract-open-cases-current.xml` |
| `tests/unit/test_official_model_contract.py::test_staging_runtime_rejects_incompatible_artifacts[scaler]` | `diagnostics/milestone1-followup/official-model-contract-open-cases-current.xml` |
| `tests/unit/test_official_model_contract.py::test_staging_runtime_rejects_incompatible_artifacts[tensor]` | `diagnostics/milestone1-followup/official-model-contract-open-cases-current.xml` |
| `tests/unit/test_packaged_db_and_mode_bug146_149.py::test_engine_mode_override_beats_persisted_settings` | `diagnostics/milestone1-followup/packaged-db-mode-open-cases-current-v4.xml` |
| `tests/unit/test_packaged_db_and_mode_bug146_149.py::test_set_execution_mode_hot_swaps_adapter_to_paper` | `diagnostics/milestone1-followup/packaged-db-mode-open-cases-current-v4.xml` |
| `tests/unit/test_position_adviser_324d_regression.py::test_advisory_fails_closed_on_missing_feature_key` | `diagnostics/milestone1-followup/position-adviser-open-cases-test-fixture.xml` |
| `tests/unit/test_position_adviser_324d_regression.py::test_advisory_fails_closed_on_stale_snapshot` | `diagnostics/milestone1-followup/position-adviser-open-cases-test-fixture.xml` |
| `tests/unit/test_position_adviser_324d_regression.py::test_disabled_adviser_returns_none` | `diagnostics/milestone1-followup/position-adviser-open-cases-test-fixture.xml` |
| `tests/unit/test_position_adviser_324d_regression.py::test_e2e_model_decision_reaches_hold_score` | `diagnostics/milestone1-followup/position-adviser-open-cases-test-fixture.xml` |
| `tests/unit/test_position_adviser_324d_regression.py::test_keep_verdict_yields_zero_adjustment` | `diagnostics/milestone1-followup/position-adviser-open-cases-test-fixture.xml` |
| `tests/unit/test_position_adviser_324d_regression.py::test_model_output_controls_advisory_action` | `diagnostics/milestone1-followup/position-adviser-open-cases-test-fixture.xml` |
| `tests/unit/test_position_adviser_324d_regression.py::test_persisted_selection_round_trip_is_12d` | `diagnostics/milestone1-followup/position-adviser-open-cases-test-fixture.xml` |
| `tests/unit/test_provider_read_guard_observability_chg0067.py::TestProviderReadRouting::test_failed_route_degrades_observably` | `diagnostics/milestone1-followup/provider-read-failclosed-current.xml` |
| `tests/unit/test_rejected_candidate_not_persisted.py::test_accepted_candidate_still_persists` | `diagnostics/milestone1-followup/rejected-candidate-persistence-current.xml` |
| `tests/unit/test_runtime_70d_observability.py::test_p1_buffer_dim_matches_scaler_dim_on_70d_bundle` | `diagnostics/milestone1-followup/runtime-70d-open-contracts-test-bundles.xml` |
| `tests/unit/test_runtime_70d_observability.py::test_p1_online_train_runtime_contract_summary` | `diagnostics/milestone1-followup/runtime-70d-open-contracts-test-bundles.xml` |
| `tests/unit/test_runtime_70d_observability.py::test_p1_trainer_rebind_aligns_with_scaler_dim` | `diagnostics/milestone1-followup/runtime-70d-open-contracts-test-bundles.xml` |
| `tests/unit/test_runtime_70d_p2_observability.py::test_p2_full_contract_snapshot_trace` | `diagnostics/milestone1-followup/runtime-70d-open-contracts-test-bundles.xml` |
| `tests/unit/test_runtime_70d_p2_observability.py::test_p2_legacy_50d_vector_rejection_layers_observed` | `diagnostics/milestone1-followup/runtime-70d-open-contracts-test-bundles.xml` |
| `tests/unit/test_runtime_gate.py::TestEndToEndSubprocess::test_evidence_artifact_written` | `diagnostics/milestone1-followup/runtime-gate-baseline-four-fixed-v2.xml` |
| `tests/unit/test_runtime_gate.py::TestEndToEndSubprocess::test_fast_gate_certifies` | `diagnostics/milestone1-followup/runtime-gate-baseline-four-fixed-v2.xml` |
| `tests/unit/test_runtime_gate.py::TestEndToEndSubprocess::test_full_gate_certifies_real_runtime` | `diagnostics/milestone1-followup/runtime-gate-baseline-four-fixed-v2.xml` |
| `tests/unit/test_runtime_gate.py::TestFailureInjection::test_missing_model` | `diagnostics/milestone1-followup/runtime-gate-baseline-four-fixed-v2.xml` |
| `tests/unit/test_sec_wave_security.py::TestCheckpointPathConfinement::test_symlink_escape_refused` | `diagnostics/milestone1-followup/checkpoint-path-confinement-current.xml` |
| `tests/unit/test_smoke_self.py::TestDurationGuard::test_full_smoke_under_budget` | `diagnostics/milestone1-followup/smoke-full-tier-unique-check-ids-current.xml` |

## Assertion-review gaps tracked separately (no double-count)

The original 33-case assertion-review scope is now fully reviewed. Two missed liquidity nodes are already included among the original 149 non-pass cases and the 134 exact mapped PASS cases above; they are **additional audit obligations, not additional test cases or status counts**.

| Exact original node | Original → latest | Current assertion contract and disposition | Evidence |
|---|---|---|---|
| `tests/unit/test_liquidity_task02_integration.py::test_task02_01_default_liquidity_off` | FAIL → PASS | Original and current assertion are both `cfg.model.liquidity_features_enabled is False`. The temporary test expectation change was reverted. Config/YAML/runtime defaults were restored to OFF. The exact case proves the fresh `AppConfig` default, not M1 golden parity. | `diagnostics/milestone1-followup/liquidity-safe-default-and-neighbors-current.xml` |
| `tests/unit/test_liquidity_task02_integration.py::test_task02_02_missing_setting_resolves_off` | FAIL → PASS | Original assertions (`row is None`; fresh `AppConfig` default is False) are retained. Added a direct runtime snapshot assertion with `RuntimeConfigStore` and `PersistentConfigStore` over the absent setting; exact focused rerun passes. This proves local runtime config fallback, not PostgreSQL/provider behavior. | `diagnostics/milestone1-followup/liquidity-missing-setting-runtime-fallback-current.xml` |

All 33 node-level comparisons, exact assertions/raises, AST fingerprints, mapped statuses and limitations are in `docs/MILESTONE1_ASSERTION_SCOPE_AUDIT.json`. The assertion review does not alter the original baseline or the 134/15 status split.

## Latest external verification status (2026-12-13)

Availability probes and collection-only evidence are recorded in `docs/MILESTONE1_EXTERNAL_VERIFICATION_STATUS_2026-12-13.md`. All 15 original open cases remain open, bucketed across five blocked requirements: 11 hygiene tests blocked by the missing disposable PostgreSQL service/DSN; pooled-provider case blocked by a separate genuine PostgreSQL pooled backend/DSN; Windows case blocked by the absent Windows 5.1/PowerShell 7 runner; M1 parity blocked by absent authentic parquet/provenance; adviser case blocked by absent authentic production package/provenance. Collection of test nodes did not execute test bodies and does not change statuses. Controlling mapping remains 134 PASS / 14 NOT_RETESTED / 1 SKIPPED.

For the bounded final independent-engineering disposition, including code changes, evidence, the incomplete broad-suite attempt, and all five exact resource blockers, see `docs/MILESTONE1_FINAL_ENGINEERING_REPORT.md`.
