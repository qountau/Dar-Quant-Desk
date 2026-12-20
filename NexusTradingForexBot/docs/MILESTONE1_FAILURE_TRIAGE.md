# Milestone 1 Baseline Failure Triage

Input is the completed categorized-run ledger `docs/MILESTONE1_TEST_LEDGER.json` (97 batches; 13,394 tests accounted). This is a triage index, **not** a new test run and not a waiver. The complete test-level outcome and traceback excerpt remain in the ledger.

Non-pass total in the baseline: **149** (130 FAIL, 19 ERROR).

| Initial bucket | Tests |
|---|---:|
| Actionable code/test contract, fixture, or static-guard discrepancy (needs individual review) | 62 |
| Champion/model artifact or runtime certification missing/incompatible | 40 |
| External PostgreSQL service/credential unavailable or integration data absent | 18 |
| Windows/MT5/external market-data dependency or contract | 29 |

## Actionable code/test contract, fixture, or static-guard discrepancy (needs individual review) (62)

- **FAIL** `tests/unit/test_accounting_core_pg_read_plane.py::TestAccountingCoreReadsProviderStore::test_all_period_reports_covers_every_granularity`
- **FAIL** `tests/unit/test_accounting_core_pg_read_plane.py::TestAccountingCoreReadsProviderStore::test_period_reports_report_real_data_under_postgresql`
- **FAIL** `tests/unit/test_db_ddl_extraction_parity_chg0067.py::test_extraction_covers_every_reference_index`
- **FAIL** `tests/unit/test_db_ddl_extraction_parity_chg0067.py::test_extraction_covers_every_reference_table`
- **FAIL** `tests/unit/test_experiment_registry.py::test_capture_git_revision_outside_repo_is_unresolved_not_crash`
- **FAIL** `tests/unit/test_fabric_guards.py::test_guard_no_direct_sqlite3_in_domain_code[py_file609]`
- **FAIL** `tests/unit/test_fabric_guards.py::test_guard_no_pragma_outside_sqlite_infra`
- **FAIL** `tests/unit/test_fabric_guards.py::test_guard_no_raw_connect_outside_infra`
- **FAIL** `tests/unit/test_go_direct_serving_parity.py::test_config_schema_parity`
- **FAIL** `tests/unit/test_lane_c_new_log_records.py::test_f1_runtime_mode_trade_allowed_probe_failure_is_loud`
- **FAIL** `tests/unit/test_ld4_worker_kick_timeout.py::TestTimeoutLogVisibility::test_timeout_log_includes_last_cycle_duration`
- **FAIL** `tests/unit/test_ld4_worker_kick_timeout.py::TestTimeoutLogVisibility::test_timeout_log_unknown_when_worker_has_no_duration`
- **FAIL** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[10.0]`
- **FAIL** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[100.0]`
- **FAIL** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[1000.0]`
- **FAIL** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[10000.0]`
- **FAIL** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[100000.0]`
- **FAIL** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[1000000.0]`
- **FAIL** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[25.0]`
- **FAIL** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[50.0]`
- **FAIL** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[500.0]`
- **FAIL** `tests/unit/test_missing_outcome_backfill_bug174.py::test_dry_run_writes_nothing`
- **FAIL** `tests/unit/test_missing_outcome_backfill_bug174.py::test_gate_rejection_orphan_gets_not_dispatched_outcome`
- **FAIL** `tests/unit/test_missing_outcome_backfill_bug174.py::test_recovery_sweep_is_idempotent`
- **FAIL** `tests/unit/test_ml_qa_004_determinism_remediation.py::TestClockHelperIsNotAFlakySource::test_chain_clock_source_uses_no_wall_clock`
- **FAIL** `tests/unit/test_ml_qa_007_parity_latency_determinism.py::TestLoadIndependentInvariantsStayHard::test_round_trip_bound_is_asserted_on_cpu_time`
- **FAIL** `tests/unit/test_ml_qa_019_parity_coverage_cpu_budget.py::test_no_ml_qa_target_production_file_changed`
- **FAIL** `tests/unit/test_node_runtime_role.py::test_js_tests_workflow_declares_buildless`
- **FAIL** `tests/unit/test_node_runtime_role.py::test_node_not_referenced_by_engine_runtime`
- **FAIL** `tests/unit/test_obs_trace_chain.py::test_market_dispatch_banner_gated_on_ticket`
- **FAIL** `tests/unit/test_official_model_publication.py::test_workflow_exists_pins_actions_and_guards_untrusted_input`
- **FAIL** `tests/unit/test_paper_parity.py::TestPaperParity::test_snapshot_measured_with_both_sides`
- **FAIL** `tests/unit/test_paper_parity.py::TestPaperParity::test_stats_are_honest`
- **FAIL** `tests/unit/test_position_adviser_324d_regression.py::test_persisted_selection_round_trip_is_12d`
- **FAIL** `tests/unit/test_position_adviser_324d_regression.py::test_production_checkpoint_is_12d`
- **FAIL** `tests/unit/test_position_adviser_e2e.py::test_e2e_full_position_decision_chain`
- **FAIL** `tests/unit/test_position_adviser_path_containment.py::TestContainedArtifactPath::test_absolute_outside_repo_yields_none`
- **FAIL** `tests/unit/test_release_auth_gate.py::test_all_required_success_is_authorized`
- **FAIL** `tests/unit/test_release_auth_gate.py::test_completed_overwrites_pending`
- **FAIL** `tests/unit/test_replay_api_routes.py::test_control_step_play_state`
- **FAIL** `tests/unit/test_replay_api_routes.py::test_report_endpoint`
- **FAIL** `tests/unit/test_replay_api_routes.py::test_session_create_and_identity`
- **FAIL** `tests/unit/test_research_task4_validation.py::test_rs21_audit_exposes_rejection_reasons`
- **FAIL** `tests/unit/test_rt007_learning_cycle_persistence.py::test_rt007_magicmock_double_resolves_to_a_file`
- **FAIL** `tests/unit/test_rt008_watchdog_reconnect_backoff.py::test_quiet_feed_reports_stall_without_reconnect_storm`
- **FAIL** `tests/unit/test_runtime_70d_observability.py::test_p1_buffer_dim_matches_scaler_dim_on_70d_bundle`
- **FAIL** `tests/unit/test_runtime_70d_p2_observability.py::test_p2_full_contract_snapshot_trace`
- **FAIL** `tests/unit/test_runtime_gate.py::TestEndToEndSubprocess::test_evidence_artifact_written`
- **FAIL** `tests/unit/test_runtime_gate.py::TestJsonSchema::test_json_subprocess_output_is_pure_json`
- **FAIL** `tests/unit/test_s3_recovery_budget_golden.py::TestS3RecoveryBudgetCharacterization::test_allocation_once_and_budget_math`
- **FAIL** `tests/unit/test_s3_recovery_budget_golden.py::TestS3RecoveryBudgetCharacterization::test_cleanup_clears_all_six`
- **FAIL** `tests/unit/test_s3_recovery_budget_golden.py::TestS3RecoveryBudgetCharacterization::test_consumption_recomputed_from_absolutes`
- **FAIL** `tests/unit/test_s3_recovery_budget_golden.py::TestS3RecoveryBudgetCharacterization::test_cross_ticket_isolation`
- **FAIL** `tests/unit/test_s3_recovery_budget_golden.py::TestS3RecoveryBudgetCharacterization::test_time_horizon_exhaustion`
- **FAIL** `tests/unit/test_s6_dead_ticket_trace_golden.py::TestS6DeadTicketAutopsyTrace::test_no_dead_tickets_no_lookup`
- **FAIL** `tests/unit/test_s6_dispatch_parity_golden.py::TestDispatchParity::test_close_failure_pops_mechanism`
- **FAIL** `tests/unit/test_s6_dispatch_parity_golden.py::TestDispatchParity::test_close_success_trace`
- **FAIL** `tests/unit/test_s6_dispatch_parity_golden.py::TestDispatchParity::test_modify_sl_parity_and_safety_floor`
- **FAIL** `tests/unit/test_sec_wave_security.py::TestTrainerSinkContainment::test_sha256_file_rejects_outside_root`
- **FAIL** `tests/unit/test_silent_pass_observability_lanes_a.py::test_f1_runtime_mode_probe_failure_loud_and_permissive`
- **FAIL** `tests/unit/test_state_truth_matrix.py::test_matrix_configured_mode_matches_snapshot`
- **FAIL** `tests/unit/test_update_lifecycle_scenarios.py::test_sc2_backup_interruption_fails_update_install_intact`

## Champion/model artifact or runtime certification missing/incompatible (40)

- **FAIL** `tests/unit/test_fault_injection_observability.py::test_f3_corrupted_scaler_artifact_is_loud_not_silent`
- **FAIL** `tests/unit/test_htf_warmup_gate.py::test_12_feature_status_labels_are_scope_honest`
- **FAIL** `tests/unit/test_htf_warmup_gate.py::test_13_warmup_complete_never_contradicts_feature_status`
- **FAIL** `tests/unit/test_launcher_paper_boundary_bug212.py::test_boot_alignment_live_keeps_real_adapter`
- **FAIL** `tests/unit/test_launcher_paper_boundary_bug212.py::test_boot_alignment_paper_keeps_paper_adapter`
- **FAIL** `tests/unit/test_launcher_paper_boundary_bug212.py::test_boot_alignment_paper_replaces_real_adapter`
- **FAIL** `tests/unit/test_launcher_paper_boundary_bug212.py::test_boot_alignment_shadow_keeps_live_data_adapter`
- **FAIL** `tests/unit/test_launcher_paper_boundary_bug212.py::test_engine_constructor_aligns_adapter_at_boot`
- **FAIL** `tests/unit/test_launcher_paper_boundary_bug212.py::test_hot_mode_switch_contract_unchanged`
- **FAIL** `tests/unit/test_liquidity_task02_integration.py::test_task02_01_default_liquidity_off`
- **FAIL** `tests/unit/test_liquidity_task02_integration.py::test_task02_02_missing_setting_resolves_off`
- **FAIL** `tests/unit/test_model_artifact_contract_bug141.py::TestDeclaredContractDim::test_141_01_declared_from_meta_70d`
- **FAIL** `tests/unit/test_model_artifact_contract_bug141.py::TestDeclaredContractDim::test_141_02_declared_from_meta_50d`
- **FAIL** `tests/unit/test_official_model_contract.py::test_actual_runtime_loader_accepts_test_trained_fixture`
- **FAIL** `tests/unit/test_official_model_contract.py::test_behavioral_gate_rejects_other_random_seed`
- **FAIL** `tests/unit/test_official_model_contract.py::test_staging_runtime_rejects_incompatible_artifacts[fresh]`
- **FAIL** `tests/unit/test_official_model_contract.py::test_staging_runtime_rejects_incompatible_artifacts[metadata]`
- **FAIL** `tests/unit/test_official_model_contract.py::test_staging_runtime_rejects_incompatible_artifacts[scaler]`
- **FAIL** `tests/unit/test_official_model_contract.py::test_staging_runtime_rejects_incompatible_artifacts[tensor]`
- **FAIL** `tests/unit/test_packaged_db_and_mode_bug146_149.py::test_engine_mode_override_beats_persisted_settings`
- **FAIL** `tests/unit/test_packaged_db_and_mode_bug146_149.py::test_set_execution_mode_hot_swaps_adapter_to_paper`
- **ERROR** `tests/unit/test_position_adviser_324d_regression.py::test_advisory_fails_closed_on_missing_feature_key`
- **ERROR** `tests/unit/test_position_adviser_324d_regression.py::test_advisory_fails_closed_on_stale_snapshot`
- **ERROR** `tests/unit/test_position_adviser_324d_regression.py::test_disabled_adviser_returns_none`
- **ERROR** `tests/unit/test_position_adviser_324d_regression.py::test_e2e_model_decision_reaches_hold_score`
- **ERROR** `tests/unit/test_position_adviser_324d_regression.py::test_keep_verdict_yields_zero_adjustment`
- **ERROR** `tests/unit/test_position_adviser_324d_regression.py::test_model_output_controls_advisory_action`
- **FAIL** `tests/unit/test_rejected_candidate_not_persisted.py::test_accepted_candidate_still_persists`
- **FAIL** `tests/unit/test_runtime_70d_observability.py::test_p1_online_train_runtime_contract_summary`
- **FAIL** `tests/unit/test_runtime_70d_observability.py::test_p1_trainer_rebind_aligns_with_scaler_dim`
- **FAIL** `tests/unit/test_runtime_70d_p2_observability.py::test_p2_legacy_50d_vector_rejection_layers_observed`
- **FAIL** `tests/unit/test_runtime_failure_injection.py::test_fi5_corrupt_scaler_sidecar_end_to_end`
- **FAIL** `tests/unit/test_runtime_failure_injection.py::test_fi5_wrong_width_scaler_sidecar_is_flagged_corrupt`
- **FAIL** `tests/unit/test_runtime_failure_injection.py::test_fi6_degenerate_std_scaler_is_degraded_not_corrupt`
- **FAIL** `tests/unit/test_runtime_gate.py::TestEndToEndSubprocess::test_fast_gate_certifies`
- **FAIL** `tests/unit/test_runtime_gate.py::TestEndToEndSubprocess::test_full_gate_certifies_real_runtime`
- **FAIL** `tests/unit/test_runtime_gate.py::TestFailureInjection::test_missing_model`
- **FAIL** `tests/unit/test_shadow_phase11.py::TestWorkerRestartsNextRun::test_next_run_failure_is_isolated`
- **FAIL** `tests/unit/test_smoke_self.py::TestDurationGuard::test_full_smoke_under_budget`
- **FAIL** `tests/unit/test_state_contradiction_forensics.py::test_c004_mode_log_is_edge_triggered`

## External PostgreSQL service/credential unavailable or integration data absent (18)

- **ERROR** `tests/unit/test_db_hygiene_cleanup.py::test_dry_run_writes_nothing`
- **ERROR** `tests/unit/test_db_hygiene_cleanup.py::test_idempotent_second_run_deletes_nothing`
- **ERROR** `tests/unit/test_db_hygiene_cleanup.py::test_money_rows_never_touched`
- **ERROR** `tests/unit/test_db_hygiene_cleanup.py::test_news_children_reconcile_after_cleanup`
- **ERROR** `tests/unit/test_db_hygiene_cleanup.py::test_postcondition_failure_rolls_back`
- **ERROR** `tests/unit/test_db_hygiene_cleanup.py::test_r1a_byte_identical_duplicates`
- **ERROR** `tests/unit/test_db_hygiene_cleanup.py::test_r1b_retry_storm_collapse`
- **ERROR** `tests/unit/test_db_hygiene_cleanup.py::test_r2_reanalysis_duplicates`
- **ERROR** `tests/unit/test_db_hygiene_cleanup.py::test_r3_r7_tombstone_disjoint`
- **ERROR** `tests/unit/test_db_hygiene_cleanup.py::test_r4_runs_duplicates_and_empty`
- **ERROR** `tests/unit/test_db_hygiene_cleanup.py::test_r5_orphan_children`
- **FAIL** `tests/unit/test_pg_bundled_packaging.py::test_psycopg_pool_importable_in_dev_env`
- **FAIL** `tests/unit/test_pg_pool_config_reaches_pool.py::test_build_postgres_url_uses_the_persisted_row`
- **FAIL** `tests/unit/test_pg_query_logging.py::test_pool_failure_classification`
- **FAIL** `tests/unit/test_pg_query_logging.py::test_pool_failure_error_carries_stats`
- **FAIL** `tests/unit/test_pg_query_logging.py::test_pool_failure_guard_reraises_and_classifies`
- **FAIL** `tests/unit/test_postgres_failure_isolation.py::test_fabric_provisioning_reports_unreachable_provider`
- **FAIL** `tests/unit/test_provider_read_guard_observability_chg0067.py::TestProviderReadRouting::test_failed_route_degrades_observably`

## Windows/MT5/external market-data dependency or contract (29)

- **FAIL** `tests/unit/test_frontend_release_validation.py::test_build_scripts_parse_in_windows_powershell_and_pwsh`
- **FAIL** `tests/unit/test_htf_warmup_gate.py::test_11_warmup_state_transitions_emit_expected_log_events`
- **FAIL** `tests/unit/test_htf_warmup_gate.py::test_4_normal_inference_blocked_while_warmup_incomplete`
- **FAIL** `tests/unit/test_htf_warmup_gate.py::test_5_htf_fallback_caused_by_insufficient_history_is_detectable`
- **FAIL** `tests/unit/test_htf_warmup_gate.py::test_9_warmup_failure_remains_fail_safe`
- **FAIL** `tests/unit/test_htf_warmup_gate.py::test_insufficient_history_results_in_not_ready[insufficient_h1]`
- **FAIL** `tests/unit/test_htf_warmup_gate.py::test_insufficient_history_results_in_not_ready[insufficient_h4]`
- **FAIL** `tests/unit/test_incidents.py::TestMt5LedgerDivergence::test_divergence_detected`
- **FAIL** `tests/unit/test_lane_c_new_log_records.py::test_f3_mode_swap_broker_identity_failure_is_loud`
- **FAIL** `tests/unit/test_liquidity_task02_integration.py::test_task02_15_golden_snapshot_parity`
- **ERROR** `tests/unit/test_mt5_status_endpoint.py::TestMt5StatusEndpoint::test_live_configured_but_mt5_disconnected`
- **ERROR** `tests/unit/test_mt5_status_endpoint.py::TestMt5StatusEndpoint::test_mt5_disconnect_surfaces_in_live_state`
- **FAIL** `tests/unit/test_mt5_tick_boundary_bug188.py::test_epoch_seconds_input_window_normalized`
- **FAIL** `tests/unit/test_mt5_tick_boundary_bug188.py::test_input_window_shifted_by_broker_offset`
- **FAIL** `tests/unit/test_mt5_tick_boundary_bug188.py::test_naive_datetime_treated_as_utc_then_shifted`
- **FAIL** `tests/unit/test_mt5_tick_boundary_bug188.py::test_shifted_boundary_cannot_invert`
- **FAIL** `tests/unit/test_position_adviser_path_containment.py::TestContainedArtifactPath::test_symlink_payload_yields_none`
- **FAIL** `tests/unit/test_position_adviser_path_containment.py::TestSafeUnderRepo::test_symlink_payload_is_rejected`
- **FAIL** `tests/unit/test_postgres_failure_isolation.py::test_audit_repository_write_fails_loudly_without_sqlite_escape`
- **FAIL** `tests/unit/test_release_auth_gate.py::test_missing_check_blocks`
- **FAIL** `tests/unit/test_release_auth_gate.py::test_release_blocked_without_runtime_certification`
- **FAIL** `tests/unit/test_remote_gateway.py::test_verify_request_signature_empty_body`
- **FAIL** `tests/unit/test_remote_gateway.py::test_verify_request_signature_invalid`
- **FAIL** `tests/unit/test_remote_gateway.py::test_verify_request_signature_valid`
- **FAIL** `tests/unit/test_remote_gateway.py::test_verify_request_signature_wrong_body`
- **FAIL** `tests/unit/test_remote_gateway.py::test_verify_request_signature_wrong_timestamp`
- **FAIL** `tests/unit/test_sec_wave_security.py::TestCheckpointPathConfinement::test_symlink_escape_refused`
- **FAIL** `tests/unit/test_silent_pass_observability_lanes_a.py::test_f3_hot_swap_identity_failure_loud_and_swap_completes`
- **FAIL** `tests/unit/test_trust_anchor_provider_portability.py::test_ensure_schema_no_longer_short_circuits_under_pooled_provider[False]`

## Evidence limits and handling

- These are conservative signature-based groupings; “actionable” does not automatically mean product defect, since some failures may expose stale assertions or an unsuitable fixture. Investigate each exact traceback before changing behavior.
- Missing external PostgreSQL service/credentials, Windows/MetaTrader environment, real market data, and champion-model artifacts remain blockers until their required evidence is provisioned and verified. A missing dependency is never treated as a pass.
- Follow-up fixes and their JUnit proof are recorded separately in `docs/MILESTONE1_RUN_CHECKPOINT.md` and `diagnostics/milestone1-followup/`; the baseline ledger remains immutable historical evidence.
