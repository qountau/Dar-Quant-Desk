# Dar Quant Desk — Milestone 1 Test Ledger

> Live evidence ledger generated from the frozen collector manifest, per-batch `.done.json`, JUnit XML and logs. Missing evidence is never a pass.

- Collected node IDs: **13394**
- Per-test status totals: `{'PASS': 12773, 'SKIPPED': 472, 'FAIL': 130, 'ERROR': 19}`
- Batch state totals: `{'COMPLETED': 97}`
- Run manifest: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/manifest.json`
- Collected IDs: `/var/tmp/dar-quant-local/diagnostics/collected-tests-final.json`
- Machine-readable ledger: `/home/user/NexusTradingForexBot/docs/MILESTONE1_TEST_LEDGER.json`

## Batch evidence

| Category | Batch | State | Tests / pass / fail / error / skip | Duration (s) | Files | Log | JUnit |
|---|---|---|---:|---:|---|---|---|
| fast_unit | fast_unit-001 | COMPLETED | 146 / 146 / 0 / 0 / 0 | 18.04 | tests/ci/test_assert_test_db_isolation.py<br>tests/ci/test_beforepush_wrapper.py<br>tests/ci/test_check_workflows.py<br>tests/ci/test_ci_runner_routing.py<br>tests/ci/test_classify_changes.py<br>tests/ci/test_critical_manifest_gate.py<br>tests/ci/test_gate_scope_integrity.py<br>tests/ci/test_mutation_runner_smoke.py<br>tests/ci/test_pr_policy_benchmark_lane.py<br>tests/ci/test_pr_policy_fresh_bootstrap.py<br>tests/ci/test_pr_policy_single_execution.py<br>tests/ci/test_pr_policy_speed_cap.py<br>tests/ci/test_prune_runner_state.py<br>tests/ci/test_run_test_plan.py<br>tests/ci/test_runner_home_isolation.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-001.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-001.xml` |
| fast_unit | fast_unit-002 | COMPLETED | 297 / 213 / 0 / 0 / 84 | 97.33 | tests/ci/test_shard_plan.py<br>tests/contracts/phase2/test_api_db_contracts.py<br>tests/contracts/phase2/test_deep_opt_l4_evidence_body.py<br>tests/contracts/phase2/test_lineage_temporal_contracts.py<br>tests/contracts/phase2/test_provider_contracts.py<br>tests/contracts/phase2/test_state_failure_replay_contracts.py<br>tests/installer/test_app_icon.py<br>tests/installer/test_download_integrity.py<br>tests/installer/test_install_release_ps1.py<br>tests/installer/test_installer_protocol.py<br>tests/installer/test_lifecycle.py<br>tests/installer/test_rc_regressions.py<br>tests/installer/test_venv_transaction.py<br>tests/release/test_enduser_operability.py<br>tests/release/test_release_hardening.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-002.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-002.xml` |
| fast_unit | fast_unit-003 | COMPLETED | 250 / 250 / 0 / 0 / 0 | 47.23 | tests/release/test_release_start_smoke_contract.py<br>tests/release/test_release_yml_heredoc_shell_safety.py<br>tests/unit/factory/test_factory_dead_index.py<br>tests/unit/governance/test_gov_dead_index.py<br>tests/unit/news/ingest/test_bug282_rfc822_and_identity.py<br>tests/unit/news/ingest/test_deduplicator.py<br>tests/unit/news/ingest/test_payload_value_gate.py<br>tests/unit/news/ingest/test_payload_value_gate_benchmark.py<br>tests/unit/news/test_admission_hot_loop.py<br>tests/unit/news/test_news_body_duplicate_reclaim.py<br>tests/unit/news/test_news_source_factory.py<br>tests/unit/news/test_news_summary_echo.py<br>tests/unit/news/test_payload_archival_lifecycle.py<br>tests/unit/shadow/test_payload_mirror_reclaim.py<br>tests/unit/shadow/test_shadow_minimal_representation.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-003.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-003.xml` |
| fast_unit | fast_unit-004 | COMPLETED | 191 / 191 / 0 / 0 / 0 | 81.45 | tests/unit/test_accounting_advanced_metrics.py<br>tests/unit/test_accounting_core.py<br>tests/unit/test_accounting_deduplication.py<br>tests/unit/test_accounting_hedging.py<br>tests/unit/test_accounting_normalize.py<br>tests/unit/test_accounting_pnl_regression.py<br>tests/unit/test_accounting_retention.py<br>tests/unit/test_accounting_timezone.py<br>tests/unit/test_acid_transaction_integrity.py<br>tests/unit/test_acid_worker_survival.py<br>tests/unit/test_acid_write_plane_durability.py<br>tests/unit/test_adaptive_position_management.py<br>tests/unit/test_agent11_execution_risk_forensic.py<br>tests/unit/test_agent11_scenario_coverage_contract.py<br>tests/unit/test_agent12_bug247_hardening.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-004.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-004.xml` |
| fast_unit | fast_unit-005 | COMPLETED | 155 / 155 / 0 / 0 / 0 | 55.23 | tests/unit/test_agent12_bug250_exit_classification.py<br>tests/unit/test_agent12_execution_forensic.py<br>tests/unit/test_agent13_methodology_integrity.py<br>tests/unit/test_agent14_dataset_integrity.py<br>tests/unit/test_agent14_qa_wave2_dataset_identity.py<br>tests/unit/test_agent15_bug244_bar_sell_tp_containment.py<br>tests/unit/test_agent16_hotpath_perf.py<br>tests/unit/test_agent16_w2_bars_hygiene.py<br>tests/unit/test_agent16_walkforward_purge_embargo_leakage.py<br>tests/unit/test_agent17_oos_hard_gate.py<br>tests/unit/test_agent18_replay_forensics.py<br>tests/unit/test_agent3_champion_registry_sync.py<br>tests/unit/test_agent5_bug249_251_252.py<br>tests/unit/test_agent5_replay_gap_parity.py<br>tests/unit/test_agent6_execution_contract.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-005.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-005.xml` |
| fast_unit | fast_unit-006 | COMPLETED | 286 / 279 / 0 / 0 / 7 | 103.13 | tests/unit/test_agent8_retrain_buffer_width_guard.py<br>tests/unit/test_agent8_w2_trainer_hygiene.py<br>tests/unit/test_agent9_rollback_integrity.py<br>tests/unit/test_agent9_update_pidfile_liveness.py<br>tests/unit/test_ai_attribution.py<br>tests/unit/test_ai_provider_registry_upsert_arity.py<br>tests/unit/test_ai_providers.py<br>tests/unit/test_ai_providers_control_plane.py<br>tests/unit/test_ai_providers_db_failure.py<br>tests/unit/test_ai_reversal_deadlock.py<br>tests/unit/test_alt_ui_standalone_server.py<br>tests/unit/test_api_v1_contracts.py<br>tests/unit/test_api_v1_observability_logs.py<br>tests/unit/test_audit_flush_contract.py<br>tests/unit/test_audit_ledger_export_w3.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-006.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-006.xml` |
| fast_unit | fast_unit-007 | COMPLETED | 263 / 263 / 0 / 0 / 0 | 60.58 | tests/unit/test_audit_legacy4_surface.py<br>tests/unit/test_audit_read_plane_registration_chg0067.py<br>tests/unit/test_audit_repository_memory_uri_bug156.py<br>tests/unit/test_backtest_report.py<br>tests/unit/test_backtest_report_asset.py<br>tests/unit/test_backtest_report_integration.py<br>tests/unit/test_backup_retention_snapshot_sets.py<br>tests/unit/test_behavior_anomaly_intelligence_phase16.py<br>tests/unit/test_breakeven_audit_throttle.py<br>tests/unit/test_broker_identity_ownership.py<br>tests/unit/test_broker_offset_autodetect.py<br>tests/unit/test_broker_offset_config.py<br>tests/unit/test_broker_symbol_repair.py<br>tests/unit/test_broker_valuation_forensics.py<br>tests/unit/test_browser_launch.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-007.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-007.xml` |
| fast_unit | fast_unit-008 | COMPLETED | 141 / 136 / 0 / 0 / 5 | 77.99 | tests/unit/test_browser_launch_eur.py<br>tests/unit/test_bug106_phase2_optimization.py<br>tests/unit/test_bug176_schema_flag.py<br>tests/unit/test_bug182b_online_train_width_contract.py<br>tests/unit/test_bug185_record_contract_alignment.py<br>tests/unit/test_bug185_terminal_state_resolver.py<br>tests/unit/test_bug197_news_count_bounds.py<br>tests/unit/test_bug217_news_state_bounds.py<br>tests/unit/test_bug222_esc_sinks.py<br>tests/unit/test_bug225_untrained_champion_canary.py<br>tests/unit/test_bug226_paper_provenance.py<br>tests/unit/test_bug232_mode_boundary.py<br>tests/unit/test_bug234_htf_window_parity.py<br>tests/unit/test_bug235_retrain_persist_guard.py<br>tests/unit/test_bug237_update_setup_payload.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-008.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-008.xml` |
| fast_unit | fast_unit-009 | COMPLETED | 161 / 161 / 0 / 0 / 0 | 106.35 | tests/unit/test_bug243_bundle_class_head_mint.py<br>tests/unit/test_bug245_policy_candidate_measure.py<br>tests/unit/test_bug256_dispatch_halt_wiring.py<br>tests/unit/test_bug257_champion_drift_sentinel.py<br>tests/unit/test_bug258_reversal_risk_bypass.py<br>tests/unit/test_bug259_breaker_anchor_restart.py<br>tests/unit/test_bug259_hold_score_hold_clock.py<br>tests/unit/test_bug260_margin_usage_enforcement.py<br>tests/unit/test_bug262_close_time_evidence.py<br>tests/unit/test_bug263_snapshot_integrity_gate.py<br>tests/unit/test_bug264_maintenance_pin_collision.py<br>tests/unit/test_bug266_paper_data_wiring.py<br>tests/unit/test_bug268_min_loss_grace_clock.py<br>tests/unit/test_bug269_docker_starter_servable.py<br>tests/unit/test_bug271_champion_retrain_fingerprint.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-009.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-009.xml` |
| fast_unit | fast_unit-010 | COMPLETED | 151 / 151 / 0 / 0 / 0 | 67.97 | tests/unit/test_bug274_wrapper_state_leak.py<br>tests/unit/test_bug275_hygiene_cadence_clock.py<br>tests/unit/test_bug276_unique_constraint_shadow.py<br>tests/unit/test_bug277_doctor_warning_vocabulary.py<br>tests/unit/test_bug278_shadow70_not_compared.py<br>tests/unit/test_bug278_test_harness_artifact_isolation.py<br>tests/unit/test_bug279_feed_stall_fail_loud.py<br>tests/unit/test_bug280_frequency_throttle_unification.py<br>tests/unit/test_bug283_hunter_regime_adapter.py<br>tests/unit/test_bug284_suitability_micro_sample_floor.py<br>tests/unit/test_bug285_overflow_drain.py<br>tests/unit/test_bug285_overflow_wiring.py<br>tests/unit/test_bug285_price_boundaries_fail_closed.py<br>tests/unit/test_bug286_sentinel_class_guard.py<br>tests/unit/test_bug290_bounded_guard_maps.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-010.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-010.xml` |
| fast_unit | fast_unit-011 | COMPLETED | 210 / 210 / 0 / 0 / 0 | 78.90 | tests/unit/test_bug292_spread_sketch_offload.py<br>tests/unit/test_bug293_failopen_boundaries.py<br>tests/unit/test_bug294_bounded_runtime_behavior.py<br>tests/unit/test_bug295_hygiene_dead_rules.py<br>tests/unit/test_bug297_evaluator_hot_path_reads.py<br>tests/unit/test_bug298_fresh_install_bootstrap.py<br>tests/unit/test_bug298_provisioning_web_api.py<br>tests/unit/test_bug299_friction_cap_saturation.py<br>tests/unit/test_bug300_ai_triage_fallback.py<br>tests/unit/test_bug303_ci_notify_env_and_report.py<br>tests/unit/test_bug304_final_summary_delivery.py<br>tests/unit/test_bug304_warm_shutdown.py<br>tests/unit/test_bug305_broker_offset_env_consumer_parity.py<br>tests/unit/test_bug306_windows_ci_compat.py<br>tests/unit/test_bug308_forming_bar_boundary.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-011.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-011.xml` |
| fast_unit | fast_unit-012 | COMPLETED | 274 / 273 / 0 / 0 / 1 | 83.21 | tests/unit/test_bug308c_gate11_artifact_integrity.py<br>tests/unit/test_bug311_shadow_isolation.py<br>tests/unit/test_bug542_drawdown_sync.py<br>tests/unit/test_bug543_live_yaml_schema.py<br>tests/unit/test_byte_identical_news_dedup.py<br>tests/unit/test_c3_spread_session_wiring.py<br>tests/unit/test_c4_symbol_magic_unlock.py<br>tests/unit/test_calendar_maintenance_wiring.py<br>tests/unit/test_capital_protection_a15.py<br>tests/unit/test_causal_conv_invariants.py<br>tests/unit/test_cc_read_plane_001.py<br>tests/unit/test_challenger_attach_pipeline.py<br>tests/unit/test_challenger_statistical_gate.py<br>tests/unit/test_champion_bundle_recovery_contract.py<br>tests/unit/test_champion_writer_governance.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-012.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-012.xml` |
| fast_unit | fast_unit-013 | COMPLETED | 213 / 213 / 0 / 0 / 0 | 88.84 | tests/unit/test_chart_history_timeframe.py<br>tests/unit/test_chart_resync_phase15b.py<br>tests/unit/test_ci_final_gate_fail_closed.py<br>tests/unit/test_code_analyzer.py<br>tests/unit/test_command_center_adversarial.py<br>tests/unit/test_command_center_api.py<br>tests/unit/test_command_center_eval_projection.py<br>tests/unit/test_command_center_spatial_route.py<br>tests/unit/test_concurrency_policy.py<br>tests/unit/test_confidence_semantics_repair.py<br>tests/unit/test_config_contract_agent18.py<br>tests/unit/test_config_tab_routes.py<br>tests/unit/test_control_center_truth.py<br>tests/unit/test_counterfactual_engine.py<br>tests/unit/test_critical_suite.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-013.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-013.xml` |
| fast_unit | fast_unit-014 | COMPLETED | 214 / 201 / 0 / 0 / 13 | 40.15 | tests/unit/test_dar_quant_desk_mandate.py<br>tests/unit/test_dashboard_origin_preference.py<br>tests/unit/test_data_bootstrap_first_run.py<br>tests/unit/test_data_raw_parquet_replay.py<br>tests/unit/test_database_contract.py<br>tests/unit/test_database_hygiene_task11.py<br>tests/unit/test_database_lifecycle_purge.py<br>tests/unit/test_database_log_store.py<br>tests/unit/test_database_platform_task_db.py<br>tests/unit/test_database_portability.py<br>tests/unit/test_database_purge_scheduler.py<br>tests/unit/test_database_views.py<br>tests/unit/test_dataset_manifest.py<br>tests/unit/test_dataset_split_purge_bug244.py<br>tests/unit/test_db_config_seam_precedence_chg0067.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-014.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-014.xml` |
| fast_unit | fast_unit-015 | COMPLETED | 301 / 287 / 2 / 11 / 1 | 41.16 | tests/unit/test_db_connection_url.py<br>tests/unit/test_db_console_failure_payloads.py<br>tests/unit/test_db_ddl_extraction_parity_chg0067.py<br>tests/unit/test_db_first_run_prompt.py<br>tests/unit/test_db_hygiene_cleanup.py<br>tests/unit/test_db_manage_status_hardening.py<br>tests/unit/test_db_provider_routes.py<br>tests/unit/test_db_provider_truth.py<br>tests/unit/test_db_status_latency_fixes.py<br>tests/unit/test_dbconsole_research_provider_contract.py<br>tests/unit/test_dead_letter_retention_cap.py<br>tests/unit/test_debug_intelligence.py<br>tests/unit/test_debug_snapshot_phase20.py<br>tests/unit/test_debug_truth_contract.py<br>tests/unit/test_decision_dedup_replay.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.xml` |
| fast_unit | fast_unit-016 | COMPLETED | 153 / 142 / 0 / 0 / 11 | 54.21 | tests/unit/test_decision_evidence_completeness.py<br>tests/unit/test_decision_id_integrity.py<br>tests/unit/test_dedup_guard.py<br>tests/unit/test_dependency_drift_resolver.py<br>tests/unit/test_diagnostics.py<br>tests/unit/test_directional_lab.py<br>tests/unit/test_directional_sensitivity.py<br>tests/unit/test_dispatch_risk_gate.py<br>tests/unit/test_docker_release_lane.py<br>tests/unit/test_docker_startup_phase21.py<br>tests/unit/test_drift_breaker.py<br>tests/unit/test_duplicate_task_rows.py<br>tests/unit/test_economic_assumptions.py<br>tests/unit/test_economic_parity_harness.py<br>tests/unit/test_engine_boot_daemon_command.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-016.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-016.xml` |
| fast_unit | fast_unit-017 | COMPLETED | 995 / 988 / 4 / 0 / 3 | 118.53 | tests/unit/test_eur_first_run_config_persist.py<br>tests/unit/test_evidence_json_and_correlation_redaction.py<br>tests/unit/test_evidence_semantics_bug140.py<br>tests/unit/test_execution_architecture.py<br>tests/unit/test_execution_costs_canonical.py<br>tests/unit/test_execution_quality_contract.py<br>tests/unit/test_exit_optimizer_self_learning.py<br>tests/unit/test_exit_policy_geometry.py<br>tests/unit/test_exit_replay_harness.py<br>tests/unit/test_exit_separation_w3.py<br>tests/unit/test_experience_intelligence.py<br>tests/unit/test_experience_provenance_contract.py<br>tests/unit/test_experiment_registry.py<br>tests/unit/test_fabric_guards.py<br>tests/unit/test_factory_backtest_report_projection.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-017.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-017.xml` |
| fast_unit | fast_unit-018 | COMPLETED | 310 / 304 / 1 / 0 / 5 | 89.14 | tests/unit/test_factory_llm_save_bug131.py<br>tests/unit/test_factory_loop_sandbox_e2e.py<br>tests/unit/test_factory_score_parse_bug130.py<br>tests/unit/test_feature_drift_monitor.py<br>tests/unit/test_feature_importance.py<br>tests/unit/test_fidelity_data_to_decision.py<br>tests/unit/test_final_replicas.py<br>tests/unit/test_flood_control.py<br>tests/unit/test_forensic_repair_account_and_audit.py<br>tests/unit/test_forensics.py<br>tests/unit/test_forward_test_freeze.py<br>tests/unit/test_frontend_assets_phase14.py<br>tests/unit/test_frontend_release_validation.py<br>tests/unit/test_gap_safe_sequences.py<br>tests/unit/test_gate_convergence_evidence.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-018.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-018.xml` |
| fast_unit | fast_unit-019 | COMPLETED | 264 / 262 / 1 / 0 / 1 | 219.49 | tests/unit/test_gateway_e2e.py<br>tests/unit/test_git_governance.py<br>tests/unit/test_go_api_bootstrap.py<br>tests/unit/test_go_direct_serving_parity.py<br>tests/unit/test_h5_candle_intel_gate.py<br>tests/unit/test_hardened_protocol.py<br>tests/unit/test_hardening_p1_p2.py<br>tests/unit/test_health_data_check.py<br>tests/unit/test_health_db_reason.py<br>tests/unit/test_health_governance_truth.py<br>tests/unit/test_health_news_cycle.py<br>tests/unit/test_health_runtime_truth.py<br>tests/unit/test_healthfix_bundle_selection.py<br>tests/unit/test_healthfix_config_bootstrap.py<br>tests/unit/test_healthfix_contract_metadata.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-019.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-019.xml` |
| fast_unit | fast_unit-020 | COMPLETED | 259 / 249 / 9 / 0 / 1 | 212.97 | tests/unit/test_healthfix_db_migrate_on_setup.py<br>tests/unit/test_hold_duration_clock.py<br>tests/unit/test_hold_time_fallback_g3.py<br>tests/unit/test_hot_swap_governance.py<br>tests/unit/test_htf_train_live_parity.py<br>tests/unit/test_htf_warmup_gate.py<br>tests/unit/test_hunter_min_quality_pins_bug227.py<br>tests/unit/test_hunter_sample_strategy_coverage.py<br>tests/unit/test_hyperparam_search.py<br>tests/unit/test_incidents.py<br>tests/unit/test_intelligence_phase09.py<br>tests/unit/test_issue689_stale_engine_clock_domain.py<br>tests/unit/test_l4_schema_lifecycle_indexes.py<br>tests/unit/test_l7_archive_restore_roundtrip.py<br>tests/unit/test_l7_managed_db_retirement.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-020.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-020.xml` |
| fast_unit | fast_unit-021 | COMPLETED | 138 / 127 / 10 / 0 / 1 | 153.87 | tests/unit/test_l7_news_archive_retirement.py<br>tests/unit/test_label_integrity.py<br>tests/unit/test_lane_a_silent_pass_registry.py<br>tests/unit/test_lane_c_new_log_records.py<br>tests/unit/test_latency_regression_observability.py<br>tests/unit/test_launcher_paper_boundary_bug212.py<br>tests/unit/test_ld1_acc02_empty_exec.py<br>tests/unit/test_ld2_route_registration.py<br>tests/unit/test_ld3_app_build_caching.py<br>tests/unit/test_ld4_worker_kick_timeout.py<br>tests/unit/test_learn_exit_policy_artifact.py<br>tests/unit/test_learnfix1_provenance_binding.py<br>tests/unit/test_learning_live_handoff.py<br>tests/unit/test_learning_loop_closure.py<br>tests/unit/test_learning_restart_recovery.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-021.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-021.xml` |
| fast_unit | fast_unit-022 | COMPLETED | 325 / 307 / 3 / 0 / 15 | 102.86 | tests/unit/test_legacy_db_error_boundary.py<br>tests/unit/test_lifecycle_bug140.py<br>tests/unit/test_lifecycle_chaos.py<br>tests/unit/test_lifecycle_e2e_v3.py<br>tests/unit/test_lifecycle_event_projection.py<br>tests/unit/test_lifecycle_verdict_mapping.py<br>tests/unit/test_liquidity_engine_causality.py<br>tests/unit/test_liquidity_engine_contract.py<br>tests/unit/test_liquidity_engine_features.py<br>tests/unit/test_liquidity_optimization_phase19.py<br>tests/unit/test_liquidity_runtime_integration_phase18.py<br>tests/unit/test_liquidity_task02_integration.py<br>tests/unit/test_live_engine_regime_state_freshness.py<br>tests/unit/test_live_freshness_characterization.py<br>tests/unit/test_live_log_remediation_news_telemetry.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-022.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-022.xml` |
| fast_unit | fast_unit-023 | COMPLETED | 234 / 225 / 9 / 0 / 0 | 105.90 | tests/unit/test_live_reactivity_bug169.py<br>tests/unit/test_live_sequence_characterization.py<br>tests/unit/test_live_shadow_outcome_resolution.py<br>tests/unit/test_live_state_contract.py<br>tests/unit/test_live_workers_characterization.py<br>tests/unit/test_liveengine_init_order_bug130.py<br>tests/unit/test_log_autopsy_fixes.py<br>tests/unit/test_log_spam_regressions.py<br>tests/unit/test_log_stdout_purity.py<br>tests/unit/test_logging.py<br>tests/unit/test_logging_correlation_ids.py<br>tests/unit/test_logging_redaction.py<br>tests/unit/test_logging_retention_runtime.py<br>tests/unit/test_loss_functions.py<br>tests/unit/test_maintenance_dispatch_guard.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-023.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-023.xml` |
| fast_unit | fast_unit-024 | COMPLETED | 329 / 308 / 4 / 0 / 17 | 80.49 | tests/unit/test_maintenance_swap_policy.py<br>tests/unit/test_market_calendar_bug134.py<br>tests/unit/test_market_context_calendar_drift.py<br>tests/unit/test_market_entry_gate.py<br>tests/unit/test_market_radar_integration.py<br>tests/unit/test_marketplace_backend.py<br>tests/unit/test_mcp_adapter_contract.py<br>tests/unit/test_merge_marker_residue.py<br>tests/unit/test_missing_outcome_backfill_bug174.py<br>tests/unit/test_ml_contract_drift.py<br>tests/unit/test_ml_phase1_census_consistency.py<br>tests/unit/test_ml_phase1_data_contract.py<br>tests/unit/test_ml_phase1_labeling_identity.py<br>tests/unit/test_ml_phase1_serving_contract.py<br>tests/unit/test_ml_qa_004_determinism_remediation.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-024.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-024.xml` |
| fast_unit | fast_unit-025 | COMPLETED | 242 / 240 / 2 / 0 / 0 | 102.55 | tests/unit/test_ml_qa_007_parity_latency_determinism.py<br>tests/unit/test_ml_qa_008_registry_cpu_budget.py<br>tests/unit/test_ml_qa_009_audit_flush_cpu_budget.py<br>tests/unit/test_ml_qa_010_clock_determinism.py<br>tests/unit/test_ml_qa_011_shadow70_clock_determinism.py<br>tests/unit/test_ml_qa_012_outcome_flush_clock_determinism.py<br>tests/unit/test_ml_qa_013_overflow_drain_clock_determinism.py<br>tests/unit/test_ml_qa_014_causal_conv_cpu_budget.py<br>tests/unit/test_ml_qa_015_hygiene_cadence_clock_determinism.py<br>tests/unit/test_ml_qa_016_hot_reload_identity_determinism.py<br>tests/unit/test_ml_qa_017_worker_identity_determinism.py<br>tests/unit/test_ml_qa_018_benchmark_cpu_budget.py<br>tests/unit/test_ml_qa_019_parity_coverage_cpu_budget.py<br>tests/unit/test_ml_runtime_truth_route_scope.py<br>tests/unit/test_ml_runtime_truth_shadow70_runstate.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-025.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-025.xml` |
| fast_unit | fast_unit-026 | COMPLETED | 270 / 270 / 0 / 0 / 0 | 80.60 | tests/unit/test_mlfix_data_audit_lineage.py<br>tests/unit/test_mslie_phase22.py<br>tests/unit/test_mslie_sweep_window_pins_bug227.py<br>tests/unit/test_mutation_contract_guard.py<br>tests/unit/test_neural_studio_contracts.py<br>tests/unit/test_neural_studio_endpoints.py<br>tests/unit/test_news_admission_gate.py<br>tests/unit/test_news_bridge_contract_phase13b.py<br>tests/unit/test_news_bridge_finalize_phase13b.py<br>tests/unit/test_news_bridge_phase13b.py<br>tests/unit/test_news_budget.py<br>tests/unit/test_news_db_truncation_honesty.py<br>tests/unit/test_news_keywords_dataset.py<br>tests/unit/test_news_phase12.py<br>tests/unit/test_news_pro_auto_console.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-026.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-026.xml` |
| fast_unit | fast_unit-027 | COMPLETED | 270 / 267 / 3 / 0 / 0 | 110.13 | tests/unit/test_no_trade_default_reason_codes.py<br>tests/unit/test_node_runtime_role.py<br>tests/unit/test_nse_lifecycle_regression_matrix.py<br>tests/unit/test_obs_trace_and_correlation.py<br>tests/unit/test_obs_trace_chain.py<br>tests/unit/test_obs_trace_chain2.py<br>tests/unit/test_observability_contract_freeze.py<br>tests/unit/test_observability_guardrails.py<br>tests/unit/test_observability_log_store.py<br>tests/unit/test_operational_log_hygiene.py<br>tests/unit/test_operator_routes.py<br>tests/unit/test_optimizers_schedulers.py<br>tests/unit/test_order_lifecycle.py<br>tests/unit/test_order_manager_exit_bugs.py<br>tests/unit/test_order_write_uncertainty.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-027.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-027.xml` |
| fast_unit | fast_unit-028 | COMPLETED | 179 / 174 / 4 / 0 / 1 | 144.07 | tests/unit/test_outcome_flush_race_bug140.py<br>tests/unit/test_outcome_recovery_sweep_bug140.py<br>tests/unit/test_oversample_determinism.py<br>tests/unit/test_p0_outcome_execution_id_index.py<br>tests/unit/test_p0_producer_regression.py<br>tests/unit/test_p1_audit_scan_amplification.py<br>tests/unit/test_p2b_console_ring.py<br>tests/unit/test_packaged_db_and_mode_bug146_149.py<br>tests/unit/test_paper_broker_honesty.py<br>tests/unit/test_paper_parity.py<br>tests/unit/test_paper_replay_mode.py<br>tests/unit/test_pending_recovery_cause_aware.py<br>tests/unit/test_perf01_chart_snapshot_cache.py<br>tests/unit/test_perf02_account_refresh_throttle.py<br>tests/unit/test_perf_deadletter_skeleton_repro.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-028.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-028.xml` |
| fast_unit | fast_unit-029 | COMPLETED | 210 / 210 / 0 / 0 / 0 | 56.88 | tests/unit/test_perf_exec_trace_throttle.py<br>tests/unit/test_perf_health_probe_cache.py<br>tests/unit/test_perf_r1_blocking_put_bound.py<br>tests/unit/test_perf_r4_runtime_loop_offload.py<br>tests/unit/test_perf_safety_contract_pins.py<br>tests/unit/test_performance_metric_truth.py<br>tests/unit/test_performance_report_intelligence.py<br>tests/unit/test_phase27_consistency.py<br>tests/unit/test_platform_lifecycle.py<br>tests/unit/test_platform_link.py<br>tests/unit/test_platform_link_web.py<br>tests/unit/test_policy.py<br>tests/unit/test_policy_build_nt.py<br>tests/unit/test_policy_exposure_limits.py<br>tests/unit/test_policy_flip_protection_pins_bug227.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-029.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-029.xml` |
| fast_unit | fast_unit-030 | COMPLETED | 240 / 226 / 6 / 6 / 2 | 49.04 | tests/unit/test_policy_predictive_limit.py<br>tests/unit/test_policy_threshold_ownership.py<br>tests/unit/test_policy_throttle_pins_bug227.py<br>tests/unit/test_policy_warmup_range_seam_bug230.py<br>tests/unit/test_portfolio_guard.py<br>tests/unit/test_position_adviser.py<br>tests/unit/test_position_adviser_324d_regression.py<br>tests/unit/test_position_adviser_api.py<br>tests/unit/test_position_adviser_e2e.py<br>tests/unit/test_position_adviser_forensics.py<br>tests/unit/test_position_adviser_path_containment.py<br>tests/unit/test_position_adviser_runtime.py<br>tests/unit/test_position_adviser_store.py<br>tests/unit/test_position_adviser_ui_contract.py<br>tests/unit/test_position_ml_control_plane.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-030.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-030.xml` |
| fast_unit | fast_unit-031 | COMPLETED | 245 / 245 / 0 / 0 / 0 | 44.83 | tests/unit/test_position_ml_routes_cwe209.py<br>tests/unit/test_position_replay_pipeline.py<br>tests/unit/test_pr_evidence_artifact_collector.py<br>tests/unit/test_pr_evidence_finding_dedupe.py<br>tests/unit/test_pr_evidence_job_logs.py<br>tests/unit/test_pr_evidence_locations.py<br>tests/unit/test_pr_evidence_merge_verdict.py<br>tests/unit/test_pr_evidence_normalization.py<br>tests/unit/test_pr_evidence_parsers.py<br>tests/unit/test_pr_evidence_renderer.py<br>tests/unit/test_pr_evidence_reporter.py<br>tests/unit/test_pr_evidence_unknown_paths.py<br>tests/unit/test_predictive_limit_explainability_bug226.py<br>tests/unit/test_predictive_limit_stops_floor.py<br>tests/unit/test_promotion_economic_integrity.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-031.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-031.xml` |
| fast_unit | fast_unit-032 | COMPLETED | 183 / 182 / 1 / 0 / 0 | 55.55 | tests/unit/test_protection_ledger_invariants.py<br>tests/unit/test_provider_gate_hardening.py<br>tests/unit/test_provider_read_guard_observability_chg0067.py<br>tests/unit/test_provisioning_control_plane.py<br>tests/unit/test_provisioning_datasets_endpoint.py<br>tests/unit/test_purge_embargo_monotonicity.py<br>tests/unit/test_qa_deep_bug194_zero_trained_mass.py<br>tests/unit/test_qa_deep_confidence_adversarial.py<br>tests/unit/test_qa_deep_execution_safety.py<br>tests/unit/test_qa_deep_metamorphic_replay.py<br>tests/unit/test_qa_deep_observability_evidence.py<br>tests/unit/test_qa_deep_provider_gate_chaos.py<br>tests/unit/test_qa_deep_state_machines.py<br>tests/unit/test_quality_tier_pins_bug227.py<br>tests/unit/test_r1_health_domain_hot_path_memo.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-032.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-032.xml` |
| fast_unit | fast_unit-033 | COMPLETED | 184 / 183 / 1 / 0 / 0 | 111.61 | tests/unit/test_r3_no_trade_bounded_tail.py<br>tests/unit/test_r3_v1_decision_count_bounded.py<br>tests/unit/test_r9_backup_retention.py<br>tests/unit/test_recon_batch_atomicity_real_failure.py<br>tests/unit/test_recon_dead_letter_store_contracts.py<br>tests/unit/test_recon_duplicate_deal_across_restart.py<br>tests/unit/test_recon_requote_and_reconcile.py<br>tests/unit/test_recon_risk_boundary_battery.py<br>tests/unit/test_recon_wal_crash_durability.py<br>tests/unit/test_regime_hysteresis_pins_bug227.py<br>tests/unit/test_rejected_candidate_not_persisted.py<br>tests/unit/test_release_artifacts_contract.py<br>tests/unit/test_release_full_sha_identity.py<br>tests/unit/test_release_system.py<br>tests/unit/test_release_update_phase17.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-033.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-033.xml` |
| fast_unit | fast_unit-034 | COMPLETED | 155 / 143 / 8 / 0 / 4 | 150.45 | tests/unit/test_remote_gateway.py<br>tests/unit/test_replay_api_routes.py<br>tests/unit/test_replay_candidate_benchmark.py<br>tests/unit/test_replay_routes_contract.py<br>tests/unit/test_replay_toggle_guard.py<br>tests/unit/test_resample_utc_bug309.py<br>tests/unit/test_research_archive_bootstrap.py<br>tests/unit/test_research_archive_round3.py<br>tests/unit/test_research_edge_hardening_20260909.py<br>tests/unit/test_research_gate_shortcircuit_bug233.py<br>tests/unit/test_research_history_surface.py<br>tests/unit/test_research_loop_smoke.py<br>tests/unit/test_research_observability_phase21.py<br>tests/unit/test_research_phase09b.py<br>tests/unit/test_research_provenance_immutable.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-034.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-034.xml` |
| fast_unit | fast_unit-035 | COMPLETED | 166 / 165 / 1 / 0 / 0 | 32.28 | tests/unit/test_research_purge_defaults_bug183.py<br>tests/unit/test_research_regime_report.py<br>tests/unit/test_research_registry_null_score_bug075.py<br>tests/unit/test_research_selection_bias_20260909.py<br>tests/unit/test_research_task4_dataset.py<br>tests/unit/test_research_task4_validation.py<br>tests/unit/test_research_walkforward_gate_agent5.py<br>tests/unit/test_research_worker_multiplicity.py<br>tests/unit/test_retention_payload_archival.py<br>tests/unit/test_review_lock_read_only.py<br>tests/unit/test_risk_circuit_breakers.py<br>tests/unit/test_risk_engine.py<br>tests/unit/test_risk_live_metrics.py<br>tests/unit/test_risk_rejection_diagnostics.py<br>tests/unit/test_robustness_stress_scenarios.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-035.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-035.xml` |
| fast_unit | fast_unit-036 | COMPLETED | 225 / 218 / 6 / 0 / 1 | 235.45 | tests/unit/test_root_serving_runtime_contract.py<br>tests/unit/test_rt003_guard_telemetry_counter.py<br>tests/unit/test_rt008_watchdog_reconnect_backoff.py<br>tests/unit/test_rt009_boot_safety_state.py<br>tests/unit/test_rtf002_deadletter_sink_lazy_resolution.py<br>tests/unit/test_rule_matrix.py<br>tests/unit/test_runtime_bars_normalize.py<br>tests/unit/test_runtime_config_hot_reload.py<br>tests/unit/test_runtime_config_partial_edit.py<br>tests/unit/test_runtime_dependency_closure.py<br>tests/unit/test_runtime_engine_hot_reload.py<br>tests/unit/test_runtime_gate.py<br>tests/unit/test_runtime_health_frozen_bundle.py<br>tests/unit/test_runtime_integrity_observability.py<br>tests/unit/test_runtime_safety_mission.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-036.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-036.xml` |
| fast_unit | fast_unit-037 | COMPLETED | 196 / 188 / 8 / 0 / 0 | 91.35 | tests/unit/test_runtime_truth_hardening.py<br>tests/unit/test_s2_state_machine_golden.py<br>tests/unit/test_s3_recovery_budget_golden.py<br>tests/unit/test_s4_position_intelligence_golden.py<br>tests/unit/test_s6_dispatch_parity_golden.py<br>tests/unit/test_s6_hold_score_ownership_golden.py<br>tests/unit/test_s6_telemetry_throttle_golden.py<br>tests/unit/test_s6_tracker_ownership_golden.py<br>tests/unit/test_sample_weights.py<br>tests/unit/test_scalp_features_forensic_bug082.py<br>tests/unit/test_session_semantics_revalidation.py<br>tests/unit/test_session_time_dst.py<br>tests/unit/test_settings_api_bug072.py<br>tests/unit/test_settings_subsystem_bug072.py<br>tests/unit/test_shadow70_health_drift.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-037.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-037.xml` |
| fast_unit | fast_unit-038 | COMPLETED | 226 / 222 / 4 / 0 / 0 | 75.49 | tests/unit/test_shadow70_news_family.py<br>tests/unit/test_shadow70_runtime.py<br>tests/unit/test_shadow70_safety.py<br>tests/unit/test_shadow_hardening_chg0046.py<br>tests/unit/test_shadow_phase11.py<br>tests/unit/test_shadow_replay_evidence_chg0047.py<br>tests/unit/test_signed_manifest_fetch_s1.py<br>tests/unit/test_signed_update_manifest.py<br>tests/unit/test_silent_pass_observability_lanes_a.py<br>tests/unit/test_silent_pass_observability_lanes_b.py<br>tests/unit/test_silent_pass_observability_lanes_c.py<br>tests/unit/test_smoke_self.py<br>tests/unit/test_spatial_layout.py<br>tests/unit/test_spread_gates_c3.py<br>tests/unit/test_sse_first_frame.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-038.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-038.xml` |
| fast_unit | fast_unit-039 | COMPLETED | 192 / 186 / 2 / 0 / 4 | 111.60 | tests/unit/test_state_contradiction_forensics.py<br>tests/unit/test_state_truth_matrix.py<br>tests/unit/test_state_truth_parity.py<br>tests/unit/test_statistical_gate_policy_pins.py<br>tests/unit/test_storage_lifecycle_wiring.py<br>tests/unit/test_storage_policy.py<br>tests/unit/test_strategies_ichimili_phase15c.py<br>tests/unit/test_strategies_seeder_phase15c.py<br>tests/unit/test_strategy_factory_ai_phase22.py<br>tests/unit/test_strategy_factory_discovery_phase25.py<br>tests/unit/test_strategy_factory_g28_clone_and_stats.py<br>tests/unit/test_strategy_factory_phase22.py<br>tests/unit/test_strategy_factory_registry_invariant.py<br>tests/unit/test_strategy_lifecycle_snapshot.py<br>tests/unit/test_strategy_research_store.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-039.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-039.xml` |
| fast_unit | fast_unit-040 | COMPLETED | 224 / 223 / 1 / 0 / 0 | 65.60 | tests/unit/test_survival_drawdown_runtime_bug132.py<br>tests/unit/test_symbol_whitelist_w3.py<br>tests/unit/test_telegram_control_surface.py<br>tests/unit/test_telegram_dedup_health.py<br>tests/unit/test_telegram_notifier.py<br>tests/unit/test_temporal_liquidity_phase20.py<br>tests/unit/test_temporal_sequence_contract.py<br>tests/unit/test_test_inventory_contract.py<br>tests/unit/test_time_machine.py<br>tests/unit/test_trade_lifecycle_task3.py<br>tests/unit/test_trading_metrics.py<br>tests/unit/test_triple_barrier_parameters.py<br>tests/unit/test_trust_anchor_provider_portability.py<br>tests/unit/test_ui_deploy_drift_forensics.py<br>tests/unit/test_update_lifecycle_logging.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-040.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-040.xml` |
| fast_unit | fast_unit-041 | COMPLETED | 142 / 141 / 1 / 0 / 0 | 61.08 | tests/unit/test_update_lifecycle_scenarios.py<br>tests/unit/test_update_retry_discipline.py<br>tests/unit/test_user_hunt_bug170_171.py<br>tests/unit/test_wave_gate.py<br>tests/unit/test_wave_gate_pending.py<br>tests/unit/test_web_marketplace_contract.py<br>tests/unit/test_web_perf_app_integration.py<br>tests/unit/test_web_performance_middleware.py<br>tests/unit/test_web_ux_safety.py<br>tests/unit/test_wf_oos_context_aware_phase26.py<br>tests/unit/test_wft_expanding_mode.py<br>tests/unit/test_wft_fold_economics.py<br>tests/unit/test_wft_time_based_purge.py<br>tests/unit/test_winner_protection_geometry_sprint.py<br>tests/unit/test_wsl2_platform_registry.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-041.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-041.xml` |
| fast_unit | fast_unit-042 | COMPLETED | 16 / 16 / 0 / 0 / 0 | 3.03 | tests/unit/test_zero_friction_guard_e1.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-042.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-042.xml` |
| integration | integration-001 | COMPLETED | 90 / 87 / 0 / 0 / 3 | 107.29 | tests/e2e/test_download_ready_hotswitch_hotreload.py<br>tests/e2e/test_smoke_chain.py<br>tests/integration/test_accounting_api.py<br>tests/integration/test_api_v1_platform.py<br>tests/integration/test_bug193_bug196_remediation.py<br>tests/integration/test_database_execution_audit.py<br>tests/integration/test_decision_trace_e2e.py<br>tests/integration/test_end_to_end_closed_loop_bug140.py<br>tests/integration/test_experience_execution_boundary.py<br>tests/integration/test_intelligence_api.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/integration/integration-001.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/integration/integration-001.xml` |
| integration | integration-002 | COMPLETED | 138 / 86 / 0 / 0 / 52 | 81.70 | tests/integration/test_liquidity_api.py<br>tests/integration/test_live_freshness_g29.py<br>tests/integration/test_mcp_adapter_live_readonly.py<br>tests/integration/test_mslie_api.py<br>tests/integration/test_news_api.py<br>tests/integration/test_platform_contract.py<br>tests/integration/test_pr247_semantic_reconciliation.py<br>tests/integration/test_replay_certification_e2e.py<br>tests/integration/test_research_api.py<br>tests/integration/test_research_execution_stack.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/integration/integration-002.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/integration/integration-002.xml` |
| integration | integration-003 | COMPLETED | 52 / 50 / 0 / 0 / 2 | 388.58 | tests/integration/test_runtime_config_api.py<br>tests/integration/test_runtime_gate_e2e.py<br>tests/integration/test_signal_pipeline_health.py<br>tests/integration/test_system_integration_boundaries.py<br>tests/integration/test_trace_causal_core.py<br>tests/integration/test_trace_causal_routes.py<br>tests/manual/test_playwright_e2e.py<br>tests/performance/test_inference_latency_sla.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/integration/integration-003.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/integration/integration-003.xml` |
| database | database-001 | COMPLETED | 105 / 74 / 2 / 0 / 29 | 63.80 | tests/contracts/phase2/test_backtest_persistence.py<br>tests/contracts/phase2/test_data_persistence.py<br>tests/contracts/phase2/test_deep_opt_l4_evidence_body_pg.py<br>tests/contracts/phase2/test_model_persistence.py<br>tests/contracts/phase2/test_promotion_persistence.py<br>tests/contracts/phase2/test_strategy_persistence.py<br>tests/contracts/phase2/test_validation_persistence.py<br>tests/integration/test_observability_log_store_pg.py<br>tests/unit/database/test_lane_b_silent_pass_records.py<br>tests/unit/database/test_maintenance_gate.py<br>tests/unit/database/test_migrate_validation_query_contract.py<br>tests/unit/shadow/test_sqlite_mirror_reclaim.py<br>tests/unit/test_accounting_core_pg_read_plane.py<br>tests/unit/test_acid_pg_write_rollback.py<br>tests/unit/test_acid_postgresql_arm.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-001.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-001.xml` |
| database | database-002 | COMPLETED | 158 / 147 / 0 / 0 / 11 | 33.54 | tests/unit/test_ai_provider_registry_driver_migration_chg0067.py<br>tests/unit/test_ai_providers_persistence.py<br>tests/unit/test_ai_providers_routes_persistence.py<br>tests/unit/test_audit_db_default_isolation_bug223.py<br>tests/unit/test_audit_db_growth_bug054.py<br>tests/unit/test_audit_guard_telemetry_pg.py<br>tests/unit/test_audit_pg_arity.py<br>tests/unit/test_audit_pg_read_plane.py<br>tests/unit/test_bug232_launcher_mode_persistence.py<br>tests/unit/test_bug254_executions_idempotency_migration.py<br>tests/unit/test_bug544_audit_pg_bootstrap.py<br>tests/unit/test_candle_intel_pg_persistence.py<br>tests/unit/test_database_log_persistence.py<br>tests/unit/test_database_migrations_phase18.py<br>tests/unit/test_db_pg_env_overlay_doctor.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-002.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-002.xml` |
| database | database-003 | COMPLETED | 146 / 121 / 1 / 0 / 24 | 50.35 | tests/unit/test_health_pg_first_boot.py<br>tests/unit/test_hunter_metadata_persistence.py<br>tests/unit/test_incident_store_pg_write_path.py<br>tests/unit/test_model_contract_migration.py<br>tests/unit/test_model_load_gate_pg_path.py<br>tests/unit/test_news_candle_pg_provisioning_chg0067.py<br>tests/unit/test_news_pg_persistence.py<br>tests/unit/test_news_pg_portability.py<br>tests/unit/test_paper_persistence.py<br>tests/unit/test_persistence_boot_trust.py<br>tests/unit/test_persistence_durability_guarantees.py<br>tests/unit/test_pg_audit_read_plane_routing.py<br>tests/unit/test_pg_bundled_packaging.py<br>tests/unit/test_pg_dba_console_objects.py<br>tests/unit/test_pg_dba_migrations.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-003.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-003.xml` |
| database | database-004 | COMPLETED | 338 / 284 / 6 / 0 / 48 | 39.67 | tests/unit/test_pg_log_sink.py<br>tests/unit/test_pg_pool_config_reaches_pool.py<br>tests/unit/test_pg_provision_read_plane.py<br>tests/unit/test_pg_query_logging.py<br>tests/unit/test_pg_safety_persistence.py<br>tests/unit/test_pg_schema_bootstrap.py<br>tests/unit/test_pg_schema_convergence.py<br>tests/unit/test_pg_schema_snapshot_learning.py<br>tests/unit/test_pg_store_paths.py<br>tests/unit/test_pg_store_upsert_parity.py<br>tests/unit/test_pg_translate_sql_upsert.py<br>tests/unit/test_postgres_failure_isolation.py<br>tests/unit/test_provider_options_persistence.py<br>tests/unit/test_qa_deep_db_migration_adversarial.py<br>tests/unit/test_reporting_queries_pg_read_plane.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-004.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-004.xml` |
| database | database-005 | COMPLETED | 102 / 67 / 1 / 0 / 34 | 43.32 | tests/unit/test_research_archive_pg_write_plane.py<br>tests/unit/test_research_pg_neutrality.py<br>tests/unit/test_research_read_plane_pg.py<br>tests/unit/test_rt004_incident_store_postgres_construction.py<br>tests/unit/test_rt005_debug_snapshot_postgres_probe.py<br>tests/unit/test_rt007_learning_cycle_persistence.py<br>tests/unit/test_rt008_pg_dsn_path_resolution.py<br>tests/unit/test_rtf001_real_postgresql_schema.py<br>tests/unit/test_sqlite_runtime_trap.py<br>tests/unit/test_sqlite_to_pg_migration.py<br>tests/unit/test_wizard_pg_config_clobber.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-005.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-005.xml` |
| ml_torch | ml_torch-001 | COMPLETED | 37 / 37 / 0 / 0 / 0 | 56.06 | tests/integration/test_model_generation.py<br>tests/integration/test_model_lifecycle_api.py<br>tests/integration/test_model_promotion_pipeline_e2e.py<br>tests/integration/test_official_model_distribution_e2e.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-001.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-001.xml` |
| ml_torch | ml_torch-002 | COMPLETED | 25 / 22 / 0 / 0 / 3 | 50.64 | tests/integration/test_runtime_70d_contract_probe.py<br>tests/integration/test_runtime_70d_warmup.py<br>tests/integration/test_walk_forward_pipeline_real.py<br>tests/unit/test_50d_normalization_parity.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-002.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-002.xml` |
| ml_torch | ml_torch-003 | COMPLETED | 38 / 38 / 0 / 0 / 0 | 53.68 | tests/unit/test_70d_bug106_incremental_phase19.py<br>tests/unit/test_70d_contract_parity_task3.py<br>tests/unit/test_70d_dataset_parity_task3.py<br>tests/unit/test_70d_feature_contract.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-003.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-003.xml` |
| ml_torch | ml_torch-004 | COMPLETED | 32 / 32 / 0 / 0 / 0 | 44.45 | tests/unit/test_70d_incremental_contracts_synthetic.py<br>tests/unit/test_70d_inference_validator_task3.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-004.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-004.xml` |
| ml_torch | ml_torch-005 | COMPLETED | 34 / 18 / 0 / 0 / 16 | 105.06 | tests/unit/test_70d_model_validation_task4.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-005.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-005.xml` |
| ml_torch | ml_torch-006 | COMPLETED | 47 / 47 / 0 / 0 / 0 | 40.78 | tests/unit/test_70d_parity_task3.py<br>tests/unit/test_70d_replay_parity_task3.py<br>tests/unit/test_70d_runtime_hook_task3.py<br>tests/unit/test_agent10_model_pipeline_red.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-006.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-006.xml` |
| ml_torch | ml_torch-007 | COMPLETED | 121 / 114 / 0 / 0 / 7 | 52.80 | tests/unit/test_attention_ablation.py<br>tests/unit/test_behavioral_model_health_gate_chg0057.py<br>tests/unit/test_bug125_70d_live_tensor.py<br>tests/unit/test_bug175_model_validate_probs.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-007.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-007.xml` |
| ml_torch | ml_torch-008 | COMPLETED | 50 / 50 / 0 / 0 / 0 | 56.68 | tests/unit/test_bug281_chop_boundary_recalibration.py<br>tests/unit/test_bug296_repair_model.py<br>tests/unit/test_bug298_model_provisioning.py<br>tests/unit/test_calibration_collection.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-008.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-008.xml` |
| ml_torch | ml_torch-009 | COMPLETED | 85 / 85 / 0 / 0 / 0 | 42.88 | tests/unit/test_calibration_degradation_gate.py<br>tests/unit/test_calibration_identity.py<br>tests/unit/test_calibration_monitor.py<br>tests/unit/test_calibration_research.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-009.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-009.xml` |
| ml_torch | ml_torch-010 | COMPLETED | 46 / 46 / 0 / 0 / 0 | 28.83 | tests/unit/test_certification_model_id_confinement.py<br>tests/unit/test_confidence_calibration.py<br>tests/unit/test_debug_features_70d_truth.py<br>tests/unit/test_domain_models.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-010.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-010.xml` |
| ml_torch | ml_torch-011 | COMPLETED | 56 / 51 / 2 / 0 / 3 | 34.40 | tests/unit/test_model_artifact_contract_bug141.py<br>tests/unit/test_model_benchmark_phase13b.py<br>tests/unit/test_model_calibration.py<br>tests/unit/test_model_class_contract.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-011.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-011.xml` |
| ml_torch | ml_torch-012 | COMPLETED | 48 / 48 / 0 / 0 / 0 | 53.80 | tests/unit/test_model_cli_ghost_inputs_bug164.py<br>tests/unit/test_model_dataset_build_cli.py<br>tests/unit/test_model_factory_e2e_lifecycle.py<br>tests/unit/test_model_factory_negative_battery.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-012.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-012.xml` |
| ml_torch | ml_torch-013 | COMPLETED | 179 / 178 / 0 / 0 / 1 | 88.40 | tests/unit/test_model_factory_quality_gates.py<br>tests/unit/test_model_generation_phase13.py<br>tests/unit/test_model_governance_phase16.py<br>tests/unit/test_model_health.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-013.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-013.xml` |
| ml_torch | ml_torch-014 | COMPLETED | 78 / 78 / 0 / 0 / 0 | 76.36 | tests/unit/test_model_lab.py<br>tests/unit/test_model_lifecycle_phase10.py<br>tests/unit/test_model_load_integrity.py<br>tests/unit/test_model_registry_hot_load.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-014.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-014.xml` |
| ml_torch | ml_torch-015 | COMPLETED | 89 / 80 / 6 / 0 / 3 | 55.78 | tests/unit/test_model_studio.py<br>tests/unit/test_model_studio_dataset_order.py<br>tests/unit/test_model_studio_pipeline.py<br>tests/unit/test_official_model_contract.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-015.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-015.xml` |
| ml_torch | ml_torch-016 | COMPLETED | 65 / 64 / 1 / 0 / 0 | 38.71 | tests/unit/test_official_model_install.py<br>tests/unit/test_official_model_publication.py<br>tests/unit/test_official_model_setup.py<br>tests/unit/test_paper_live_training_lineage.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-016.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-016.xml` |
| ml_torch | ml_torch-017 | COMPLETED | 85 / 78 / 0 / 0 / 7 | 27.28 | tests/unit/test_post70d_monitoring_activation.py<br>tests/unit/test_promotion_rejects_degenerate_model.py<br>tests/unit/test_qa_deep_70d_contract_properties.py<br>tests/unit/test_regime_calibration_bug132.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-017.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-017.xml` |
| ml_torch | ml_torch-018 | COMPLETED | 44 / 31 / 5 / 0 / 8 | 50.40 | tests/unit/test_runtime_70d_observability.py<br>tests/unit/test_runtime_70d_p2_observability.py<br>tests/unit/test_schema_70d_reconciliation.py<br>tests/unit/test_three_model_pipeline.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-018.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-018.xml` |
| ml_torch | ml_torch-019 | COMPLETED | 45 / 45 / 0 / 0 / 0 | 50.35 | tests/unit/test_three_model_resume.py<br>tests/unit/test_train_model_cli.py<br>tests/unit/test_training_dataset_replay.py<br>tests/unit/test_training_dataset_source.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-019.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-019.xml` |
| ml_torch | ml_torch-020 | COMPLETED | 109 / 109 / 0 / 0 / 0 | 135.61 | tests/unit/test_training_decay_separation.py<br>tests/unit/test_training_determinism.py<br>tests/unit/test_training_env_exact.py<br>tests/unit/test_training_env_web.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-020.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-020.xml` |
| ml_torch | ml_torch-021 | COMPLETED | 49 / 49 / 0 / 0 / 0 | 79.20 | tests/unit/test_training_env_worker.py<br>tests/unit/test_training_seed_reproducibility.py<br>tests/unit/test_training_stage_progress.py<br>tests/unit/test_walk_forward_trainer.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-021.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-021.xml` |
| cli_subprocess | cli_subprocess-001 | COMPLETED | 13 / 13 / 0 / 0 / 0 | 30.44 | tests/cli/test_cli_enduser_journey.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-001.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-001.xml` |
| cli_subprocess | cli_subprocess-002 | COMPLETED | 38 / 37 / 0 / 0 / 1 | 93.64 | tests/cli/test_cli_subprocess.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-002.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-002.xml` |
| cli_subprocess | cli_subprocess-003 | COMPLETED | 1 / 1 / 0 / 0 / 0 | 2.12 | tests/cli/test_docs_consistency.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-003.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-003.xml` |
| cli_subprocess | cli_subprocess-004 | COMPLETED | 6 / 0 / 0 / 0 / 6 | 1.67 | tests/e2e_client/test_client_journeys.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-004.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-004.xml` |
| cli_subprocess | cli_subprocess-005 | COMPLETED | 4 / 4 / 0 / 0 / 0 | 76.43 | tests/unit/test_bug162_forensic_cli_gate.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-005.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-005.xml` |
| cli_subprocess | cli_subprocess-006 | COMPLETED | 5 / 5 / 0 / 0 / 0 | 2.99 | tests/unit/test_bug289_telegram_notify_cli.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-006.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-006.xml` |
| cli_subprocess | cli_subprocess-007 | COMPLETED | 3 / 3 / 0 / 0 / 0 | 2.38 | tests/unit/test_bug307c_cli_logging_disable_leak.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-007.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-007.xml` |
| cli_subprocess | cli_subprocess-008 | COMPLETED | 10 / 10 / 0 / 0 / 0 | 905.17 | tests/unit/test_check_local_gate.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-008.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-008.xml` |
| cli_subprocess | cli_subprocess-009 | COMPLETED | 65 / 65 / 0 / 0 / 0 | 80.25 | tests/unit/test_cli_end_to_end.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-009.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-009.xml` |
| cli_subprocess | cli_subprocess-010 | COMPLETED | 11 / 11 / 0 / 0 / 0 | 2.43 | tests/unit/test_cli_handshake.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-010.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-010.xml` |
| cli_subprocess | cli_subprocess-011 | COMPLETED | 6 / 6 / 0 / 0 / 0 | 10.06 | tests/unit/test_cli_lazy_imports.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-011.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-011.xml` |
| cli_subprocess | cli_subprocess-012 | COMPLETED | 10 / 0 / 0 / 0 / 10 | 1.62 | tests/unit/test_cli_onboarding_ux.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-012.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-012.xml` |
| cli_subprocess | cli_subprocess-013 | COMPLETED | 6 / 6 / 0 / 0 / 0 | 8.85 | tests/unit/test_cli_pro_ux.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-013.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-013.xml` |
| cli_subprocess | cli_subprocess-014 | COMPLETED | 11 / 11 / 0 / 0 / 0 | 846.14 | tests/unit/test_gate_bypass_detection.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-014.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-014.xml` |
| cli_subprocess | cli_subprocess-015 | COMPLETED | 3 / 3 / 0 / 0 / 0 | 4.49 | tests/unit/test_pr_commands_cli.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-015.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-015.xml` |
| cli_subprocess | cli_subprocess-016 | COMPLETED | 6 / 6 / 0 / 0 / 0 | 1.77 | tests/unit/test_task_spawner.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-016.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-016.xml` |
| cli_subprocess | cli_subprocess-017 | COMPLETED | 6 / 6 / 0 / 0 / 0 | 9.40 | tests/unit/test_update_cli_contract.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-017.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/cli_subprocess/cli_subprocess-017.xml` |
| security | security-001 | COMPLETED | 122 / 117 / 5 / 0 / 0 | 88.40 | tests/integration/test_live_portfolio_authority.py<br>tests/unit/test_auth_boot_bug267.py<br>tests/unit/test_auth_session_isolation.py<br>tests/unit/test_cors_security.py<br>tests/unit/test_fault_injection_observability.py<br>tests/unit/test_gateway_secrets_contract.py<br>tests/unit/test_local_execution_authorization.py<br>tests/unit/test_pr_evidence_security_detail.py<br>tests/unit/test_qa_deep_security_surfaces.py<br>tests/unit/test_release_auth_gate.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/security/security-001.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/security/security-001.xml` |
| security | security-002 | COMPLETED | 125 / 122 / 3 / 0 / 0 | 84.97 | tests/unit/test_rt006_dotenv_token_authority.py<br>tests/unit/test_runtime_failure_injection.py<br>tests/unit/test_sec_codeql_secret_remediation.py<br>tests/unit/test_security_remediations_phase22.py<br>tests/unit/test_sizing_policy_failclosed.py<br>tests/unit/test_update_helpers_secrets_scan.py<br>tests/unit/test_web_auth.py<br>tests/unit/test_web_auth_bootstrap_bug267.py<br>tests/unit/test_web_auth_token_handoff_to_go_child.py<br>tests/unit/test_web_security.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/security/security-002.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/security/security-002.xml` |
| windows_mt5 | windows_mt5-001 | COMPLETED | 127 / 106 / 0 / 0 / 21 | 87.55 | tests/ci/test_mt5_native_cert_contract.py<br>tests/integration/test_mt5_accounting_api_contract.py<br>tests/integration/test_mt5_adapter_parity.py<br>tests/integration/test_mt5_api_probes.py<br>tests/integration/test_official_model_tamper_proofing.py<br>tests/integration/test_replay_e2e_reconciliation.py<br>tests/unit/test_alt_ui_runtime_contract.py<br>tests/unit/test_ci_ruff_repair_and_blocked_taxonomy.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-001.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-001.xml` |
| windows_mt5 | windows_mt5-002 | COMPLETED | 72 / 71 / 0 / 0 / 1 | 49.46 | tests/unit/test_data_restore_cmd.py<br>tests/unit/test_disk_safety_guards.py<br>tests/unit/test_linux_mt5_platform.py<br>tests/unit/test_mt5_accounting_from_history.py<br>tests/unit/test_mt5_chunked_history.py<br>tests/unit/test_mt5_demo_profile.py<br>tests/unit/test_mt5_diag_throttle.py<br>tests/unit/test_mt5_history_reconstruction.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-002.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-002.xml` |
| windows_mt5 | windows_mt5-003 | COMPLETED | 111 / 109 / 0 / 2 / 0 | 59.23 | tests/unit/test_mt5_local_bridge_protocol.py<br>tests/unit/test_mt5_memory_bounds.py<br>tests/unit/test_mt5_parity_fix1.py<br>tests/unit/test_mt5_parity_fix2.py<br>tests/unit/test_mt5_providers_phase14.py<br>tests/unit/test_mt5_readonly_evidence.py<br>tests/unit/test_mt5_reconnect_bug310.py<br>tests/unit/test_mt5_status_endpoint.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-003.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-003.xml` |
| windows_mt5 | windows_mt5-004 | COMPLETED | 209 / 198 / 6 / 0 / 5 | 119.07 | tests/unit/test_mt5_tick_boundary_bug188.py<br>tests/unit/test_replay_session_controller.py<br>tests/unit/test_sec_wave_security.py<br>tests/unit/test_trace_mt5_emit.py<br>tests/unit/test_windows_proactor_disconnect.py<br>tests/unit/test_windows_taskbar_identity.py<br>tests/unit/test_wizard_crash_guard.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-004.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-004.xml` |
| external_data | external_data-001 | COMPLETED | 34 / 34 / 0 / 0 / 0 | 187.92 | tests/unit/test_a2_data_lineage_bounded.py<br>tests/unit/test_broker_history_sync_watermark_bug133.py<br>tests/unit/test_bug260_tick_domain_hold_age.py<br>tests/unit/test_bug261_terminal_outcome_tick_domain.py<br>tests/unit/test_data_ingest.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/external_data/external_data-001.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/external_data/external_data-001.xml` |
| external_data | external_data-002 | COMPLETED | 65 / 65 / 0 / 0 / 0 | 50.46 | tests/unit/test_database_provider_lifecycle.py<br>tests/unit/test_inv001_tick_path_ledger_enrichment.py<br>tests/unit/test_market_data_integrity_ag13.py<br>tests/unit/test_provider_lifecycle_hardening.py<br>tests/unit/test_provider_routing_fail_closed.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/external_data/external_data-002.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/external_data/external_data-002.xml` |
| external_data | external_data-003 | COMPLETED | 9 / 8 / 1 / 0 / 0 | 26.41 | tests/unit/test_s6_dead_ticket_trace_golden.py<br>tests/unit/test_s6_tickets_cache_golden.py | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/external_data/external_data-003.log` | `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/external_data/external_data-003.xml` |

## Failure / blocker details

- **fast_unit-015 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-017 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-018 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-019 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-020 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-021 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-022 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-023 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-024 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-025 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-027 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-028 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-030 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-032 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-033 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-034 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-035 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-036 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-037 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-038 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-039 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-040 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **fast_unit-041 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **database-001 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **database-003 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **database-004 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **database-005 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **ml_torch-011 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **ml_torch-015 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **ml_torch-016 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **ml_torch-018 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **security-001 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **security-002 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **windows_mt5-003 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **windows_mt5-004 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.
- **external_data-003 / FAIL_OR_BLOCKED** (::): Nonzero pytest return; inspect batch log and JUnit.

### Per-test failures and errors, raw JUnit detail (149)

- **database-001** `tests/unit/test_accounting_core_pg_read_plane.py::TestAccountingCoreReadsProviderStore::test_all_period_reports_covers_every_granularity` — assert False
 +  where False = all(<generator object TestAccountingCoreReadsProviderStore.test_all_period_reports_covers_every_granularity.<locals>.<genexpr> at 0x7f321678b850>) self = <tests.unit.test_accounting_core_pg_read_plane.TestAccountingCoreReadsProviderStore object at 0x7f32173aedd0>
pg_repo = <nexus_scalp.adapters.database.audit_repository.AuditRepository object at 0x7f32167eee50>

    def test_all_period_reports_covers_every_granularity(self, pg_repo: Any) -> None:
        """The tab renders DAY/WEEK/MONTH/YEAR cards; all four must be live."""
        core = AccountingCore(audit_repo=pg_repo)
        reports = core.all_period_reports()
        assert set(reports.keys()) == {k.value for k in PeriodKind}
>       assert all(r.has_data for r in reports.values())
E       assert False
E        +  where False = all(<generator object TestAccountingCoreReadsProviderStore.test_all_period_reports_covers_every_granularity.<locals>.<genexpr> at 0x7f321678b850>)

tests/unit/test_accounting_core_pg_read_plane.py:257: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-001.xml`)
- **database-001** `tests/unit/test_accounting_core_pg_read_plane.py::TestAccountingCoreReadsProviderStore::test_period_reports_report_real_data_under_postgresql` — AssertionError: assert False is True
[+1 more line; full report in element text] self = <tests.unit.test_accounting_core_pg_read_plane.TestAccountingCoreReadsProviderStore object at 0x7f32173af210>
pg_repo = <nexus_scalp.adapters.database.audit_repository.AuditRepository object at 0x7f32167e5f90>

    def test_period_reports_report_real_data_under_postgresql(self, pg_repo: Any) -> None:
        """The Accounting tab's period cards said has_data=False / 0 trades
        while the ledger had rows. The report must now see them."""
        core = AccountingCore(audit_repo=pg_repo)
        report = core.period_report(PeriodKind.DAY)
>       assert report.has_data is True
E       AssertionError: assert False is True
E        +  where False = PeriodReport(kind=<PeriodKind.DAY: 'DAY'>, key='2026-12-14', label='2026-12-14', period_start=datetime.datetime(2026, 12, 14, 0, 0, tzinfo=datetime.timezone.utc), period_end=datetime.datetime(2026, 12, 15, 0, 0, tzinfo=datetime.timezone.utc), total_trades=0, win_count=0, loss_count=0, breakeven_count=0, gross_profit=0.0, gross_loss=0.0, net_pnl=0.0, commission_total=0.0, swap_total=0.0, starting_balance=None, ending_balance=None, starting_equity=None (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-001.xml`)
- **fast_unit-015** `tests/unit/test_db_ddl_extraction_parity_chg0067.py::test_extraction_covers_every_reference_index` — AssertionError: indexes in the canonical schema the extraction cannot provision: ['idx_model_comp_candidate', 'idx_train_runs_dataset', 'idx_train_runs_status']
assert not ['idx_model_comp_candidate', 'idx_train_runs_dataset', 'idx_train_runs_status'] reference = Reference(tables=frozenset({'research_worker_state', 'schema_migrations', 'audit_experience_corrections', 'audit_broke..., 'idx_gates_run', 'idx_lifecycle_type', 'idx_factory_fail_gen', 'idx_executions_order_status'}), from_live_probe=True)
extracted = (frozenset({'anomaly_events', 'audit_account_snapshots', 'audit_broker_deals', 'audit_broker_history_meta', 'audit_bro...idx_audit_ledger_close_time', 'idx_audit_signals_dedup', 'idx_audit_signals_request_id', 'idx_autopsy_strategy', ...}))

    def test_extraction_covers_every_reference_index(
        reference: Reference, extracted: tuple[frozenset[str], frozenset[str]]
    ) -> None:
        _, indexes = extracted
        missing = sorted(reference.indexes - indexes)
>       assert not missing, (
            f"indexes in the canonical schema the extraction cannot provision: {missing}"
        )
E       AssertionError: indexes in the canonical schema the extraction cannot  (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.xml`)
- **fast_unit-015** `tests/unit/test_db_ddl_extraction_parity_chg0067.py::test_extraction_covers_every_reference_table` — AssertionError: tables in the canonical schema the extraction cannot provision: ['model_comparisons', 'training_runs']
assert not ['model_comparisons', 'training_runs'] reference = Reference(tables=frozenset({'research_worker_state', 'schema_migrations', 'audit_experience_corrections', 'audit_broke..., 'idx_gates_run', 'idx_lifecycle_type', 'idx_factory_fail_gen', 'idx_executions_order_status'}), from_live_probe=True)
extracted = (frozenset({'anomaly_events', 'audit_account_snapshots', 'audit_broker_deals', 'audit_broker_history_meta', 'audit_bro...idx_audit_ledger_close_time', 'idx_audit_signals_dedup', 'idx_audit_signals_request_id', 'idx_autopsy_strategy', ...}))

    def test_extraction_covers_every_reference_table(
        reference: Reference, extracted: tuple[frozenset[str], frozenset[str]]
    ) -> None:
        tables, _ = extracted
        missing = sorted(reference.tables - tables)
>       assert not missing, f"tables in the canonical schema the extraction cannot provision: {missing}"
E       AssertionError: tables in the canonical schema the extraction cannot provision: ['model_comparisons', 'training_runs']
E       assert not ['model_comparisons', 'training_runs']

tes (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.xml`)
- **fast_unit-015** `tests/unit/test_db_hygiene_cleanup.py::test_dry_run_writes_nothing` — failed on setup with "psycopg.OperationalError: connection failed: connection to server at "127.0.0.1", port 55432 failed: Connection refused
	Is the server running on that host and accepting TCP/IP connections?" @pytest.fixture(scope="module")
    def pg_url() -> str:
        """Provision an empty test database for the duration of the module."""
        if _is_live_db(_TEST_DSN):
            pytest.fail(f"refusing to run hygiene tests against a live database: {_TEST_DSN}")
        # split off the db name and recreate it on the admin connection
        base, _, dbname = _TEST_DSN.rpartition("/")
>       admin = psycopg.connect(f"{base}/postgres")
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_db_hygiene_cleanup.py:60: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

cls = <class 'psycopg.Connection'>
conninfo = 'user=nse_hygiene password=hygiene_pw dbname=postgres host=127.0.0.1 port=55432 hostaddr=127.0.0.1'
autocommit = False, prepare_threshold = 5, context = None, row_factory = None
cursor_factory = None, kwargs = {}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: b (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.xml`)
- **fast_unit-015** `tests/unit/test_db_hygiene_cleanup.py::test_idempotent_second_run_deletes_nothing` — failed on setup with "psycopg.OperationalError: connection failed: connection to server at "127.0.0.1", port 55432 failed: Connection refused
	Is the server running on that host and accepting TCP/IP connections?" @pytest.fixture(scope="module")
    def pg_url() -> str:
        """Provision an empty test database for the duration of the module."""
        if _is_live_db(_TEST_DSN):
            pytest.fail(f"refusing to run hygiene tests against a live database: {_TEST_DSN}")
        # split off the db name and recreate it on the admin connection
        base, _, dbname = _TEST_DSN.rpartition("/")
>       admin = psycopg.connect(f"{base}/postgres")
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_db_hygiene_cleanup.py:60: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

cls = <class 'psycopg.Connection'>
conninfo = 'user=nse_hygiene password=hygiene_pw dbname=postgres host=127.0.0.1 port=55432 hostaddr=127.0.0.1'
autocommit = False, prepare_threshold = 5, context = None, row_factory = None
cursor_factory = None, kwargs = {}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: b (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.xml`)
- **fast_unit-015** `tests/unit/test_db_hygiene_cleanup.py::test_money_rows_never_touched` — failed on setup with "psycopg.OperationalError: connection failed: connection to server at "127.0.0.1", port 55432 failed: Connection refused
	Is the server running on that host and accepting TCP/IP connections?" @pytest.fixture(scope="module")
    def pg_url() -> str:
        """Provision an empty test database for the duration of the module."""
        if _is_live_db(_TEST_DSN):
            pytest.fail(f"refusing to run hygiene tests against a live database: {_TEST_DSN}")
        # split off the db name and recreate it on the admin connection
        base, _, dbname = _TEST_DSN.rpartition("/")
>       admin = psycopg.connect(f"{base}/postgres")
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_db_hygiene_cleanup.py:60: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

cls = <class 'psycopg.Connection'>
conninfo = 'user=nse_hygiene password=hygiene_pw dbname=postgres host=127.0.0.1 port=55432 hostaddr=127.0.0.1'
autocommit = False, prepare_threshold = 5, context = None, row_factory = None
cursor_factory = None, kwargs = {}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: b (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.xml`)
- **fast_unit-015** `tests/unit/test_db_hygiene_cleanup.py::test_news_children_reconcile_after_cleanup` — failed on setup with "psycopg.OperationalError: connection failed: connection to server at "127.0.0.1", port 55432 failed: Connection refused
	Is the server running on that host and accepting TCP/IP connections?" @pytest.fixture(scope="module")
    def pg_url() -> str:
        """Provision an empty test database for the duration of the module."""
        if _is_live_db(_TEST_DSN):
            pytest.fail(f"refusing to run hygiene tests against a live database: {_TEST_DSN}")
        # split off the db name and recreate it on the admin connection
        base, _, dbname = _TEST_DSN.rpartition("/")
>       admin = psycopg.connect(f"{base}/postgres")
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_db_hygiene_cleanup.py:60: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

cls = <class 'psycopg.Connection'>
conninfo = 'user=nse_hygiene password=hygiene_pw dbname=postgres host=127.0.0.1 port=55432 hostaddr=127.0.0.1'
autocommit = False, prepare_threshold = 5, context = None, row_factory = None
cursor_factory = None, kwargs = {}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: b (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.xml`)
- **fast_unit-015** `tests/unit/test_db_hygiene_cleanup.py::test_postcondition_failure_rolls_back` — failed on setup with "psycopg.OperationalError: connection failed: connection to server at "127.0.0.1", port 55432 failed: Connection refused
	Is the server running on that host and accepting TCP/IP connections?" @pytest.fixture(scope="module")
    def pg_url() -> str:
        """Provision an empty test database for the duration of the module."""
        if _is_live_db(_TEST_DSN):
            pytest.fail(f"refusing to run hygiene tests against a live database: {_TEST_DSN}")
        # split off the db name and recreate it on the admin connection
        base, _, dbname = _TEST_DSN.rpartition("/")
>       admin = psycopg.connect(f"{base}/postgres")
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_db_hygiene_cleanup.py:60: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

cls = <class 'psycopg.Connection'>
conninfo = 'user=nse_hygiene password=hygiene_pw dbname=postgres host=127.0.0.1 port=55432 hostaddr=127.0.0.1'
autocommit = False, prepare_threshold = 5, context = None, row_factory = None
cursor_factory = None, kwargs = {}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: b (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.xml`)
- **fast_unit-015** `tests/unit/test_db_hygiene_cleanup.py::test_r1a_byte_identical_duplicates` — failed on setup with "psycopg.OperationalError: connection failed: connection to server at "127.0.0.1", port 55432 failed: Connection refused
	Is the server running on that host and accepting TCP/IP connections?" @pytest.fixture(scope="module")
    def pg_url() -> str:
        """Provision an empty test database for the duration of the module."""
        if _is_live_db(_TEST_DSN):
            pytest.fail(f"refusing to run hygiene tests against a live database: {_TEST_DSN}")
        # split off the db name and recreate it on the admin connection
        base, _, dbname = _TEST_DSN.rpartition("/")
>       admin = psycopg.connect(f"{base}/postgres")
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_db_hygiene_cleanup.py:60: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

cls = <class 'psycopg.Connection'>
conninfo = 'user=nse_hygiene password=hygiene_pw dbname=postgres host=127.0.0.1 port=55432 hostaddr=127.0.0.1'
autocommit = False, prepare_threshold = 5, context = None, row_factory = None
cursor_factory = None, kwargs = {}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: b (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.xml`)
- **fast_unit-015** `tests/unit/test_db_hygiene_cleanup.py::test_r1b_retry_storm_collapse` — failed on setup with "psycopg.OperationalError: connection failed: connection to server at "127.0.0.1", port 55432 failed: Connection refused
	Is the server running on that host and accepting TCP/IP connections?" @pytest.fixture(scope="module")
    def pg_url() -> str:
        """Provision an empty test database for the duration of the module."""
        if _is_live_db(_TEST_DSN):
            pytest.fail(f"refusing to run hygiene tests against a live database: {_TEST_DSN}")
        # split off the db name and recreate it on the admin connection
        base, _, dbname = _TEST_DSN.rpartition("/")
>       admin = psycopg.connect(f"{base}/postgres")
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_db_hygiene_cleanup.py:60: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

cls = <class 'psycopg.Connection'>
conninfo = 'user=nse_hygiene password=hygiene_pw dbname=postgres host=127.0.0.1 port=55432 hostaddr=127.0.0.1'
autocommit = False, prepare_threshold = 5, context = None, row_factory = None
cursor_factory = None, kwargs = {}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: b (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.xml`)
- **fast_unit-015** `tests/unit/test_db_hygiene_cleanup.py::test_r2_reanalysis_duplicates` — failed on setup with "psycopg.OperationalError: connection failed: connection to server at "127.0.0.1", port 55432 failed: Connection refused
	Is the server running on that host and accepting TCP/IP connections?" @pytest.fixture(scope="module")
    def pg_url() -> str:
        """Provision an empty test database for the duration of the module."""
        if _is_live_db(_TEST_DSN):
            pytest.fail(f"refusing to run hygiene tests against a live database: {_TEST_DSN}")
        # split off the db name and recreate it on the admin connection
        base, _, dbname = _TEST_DSN.rpartition("/")
>       admin = psycopg.connect(f"{base}/postgres")
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_db_hygiene_cleanup.py:60: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

cls = <class 'psycopg.Connection'>
conninfo = 'user=nse_hygiene password=hygiene_pw dbname=postgres host=127.0.0.1 port=55432 hostaddr=127.0.0.1'
autocommit = False, prepare_threshold = 5, context = None, row_factory = None
cursor_factory = None, kwargs = {}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: b (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.xml`)
- **fast_unit-015** `tests/unit/test_db_hygiene_cleanup.py::test_r3_r7_tombstone_disjoint` — failed on setup with "psycopg.OperationalError: connection failed: connection to server at "127.0.0.1", port 55432 failed: Connection refused
	Is the server running on that host and accepting TCP/IP connections?" @pytest.fixture(scope="module")
    def pg_url() -> str:
        """Provision an empty test database for the duration of the module."""
        if _is_live_db(_TEST_DSN):
            pytest.fail(f"refusing to run hygiene tests against a live database: {_TEST_DSN}")
        # split off the db name and recreate it on the admin connection
        base, _, dbname = _TEST_DSN.rpartition("/")
>       admin = psycopg.connect(f"{base}/postgres")
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_db_hygiene_cleanup.py:60: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

cls = <class 'psycopg.Connection'>
conninfo = 'user=nse_hygiene password=hygiene_pw dbname=postgres host=127.0.0.1 port=55432 hostaddr=127.0.0.1'
autocommit = False, prepare_threshold = 5, context = None, row_factory = None
cursor_factory = None, kwargs = {}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: b (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.xml`)
- **fast_unit-015** `tests/unit/test_db_hygiene_cleanup.py::test_r4_runs_duplicates_and_empty` — failed on setup with "psycopg.OperationalError: connection failed: connection to server at "127.0.0.1", port 55432 failed: Connection refused
	Is the server running on that host and accepting TCP/IP connections?" @pytest.fixture(scope="module")
    def pg_url() -> str:
        """Provision an empty test database for the duration of the module."""
        if _is_live_db(_TEST_DSN):
            pytest.fail(f"refusing to run hygiene tests against a live database: {_TEST_DSN}")
        # split off the db name and recreate it on the admin connection
        base, _, dbname = _TEST_DSN.rpartition("/")
>       admin = psycopg.connect(f"{base}/postgres")
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_db_hygiene_cleanup.py:60: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

cls = <class 'psycopg.Connection'>
conninfo = 'user=nse_hygiene password=hygiene_pw dbname=postgres host=127.0.0.1 port=55432 hostaddr=127.0.0.1'
autocommit = False, prepare_threshold = 5, context = None, row_factory = None
cursor_factory = None, kwargs = {}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: b (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.xml`)
- **fast_unit-015** `tests/unit/test_db_hygiene_cleanup.py::test_r5_orphan_children` — failed on setup with "psycopg.OperationalError: connection failed: connection to server at "127.0.0.1", port 55432 failed: Connection refused
	Is the server running on that host and accepting TCP/IP connections?" @pytest.fixture(scope="module")
    def pg_url() -> str:
        """Provision an empty test database for the duration of the module."""
        if _is_live_db(_TEST_DSN):
            pytest.fail(f"refusing to run hygiene tests against a live database: {_TEST_DSN}")
        # split off the db name and recreate it on the admin connection
        base, _, dbname = _TEST_DSN.rpartition("/")
>       admin = psycopg.connect(f"{base}/postgres")
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_db_hygiene_cleanup.py:60: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

cls = <class 'psycopg.Connection'>
conninfo = 'user=nse_hygiene password=hygiene_pw dbname=postgres host=127.0.0.1 port=55432 hostaddr=127.0.0.1'
autocommit = False, prepare_threshold = 5, context = None, row_factory = None
cursor_factory = None, kwargs = {}

    @classmethod
    def connect(
        cls,
        conninfo: str = "",
        *,
        autocommit: b (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-015.xml`)
- **fast_unit-017** `tests/unit/test_experiment_registry.py::test_capture_git_revision_outside_repo_is_unresolved_not_crash` — AssertionError: assert '5bc2a0034ac9...68d9ddbe1bdb0' == 'UNRESOLVED'
  
  - UNRESOLVED
  + 5bc2a0034ac9758f6486e531bda68d9ddbe1bdb0 tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-017/test_capture_git_revision_outs0')

    def test_capture_git_revision_outside_repo_is_unresolved_not_crash(tmp_path: Path) -> None:
        sha, dirty, tree_hash = capture_git_revision(cwd=tmp_path)
>       assert sha == "UNRESOLVED"
E       AssertionError: assert '5bc2a0034ac9...68d9ddbe1bdb0' == 'UNRESOLVED'
E         
E         - UNRESOLVED
E         + 5bc2a0034ac9758f6486e531bda68d9ddbe1bdb0

tests/unit/test_experiment_registry.py:414: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-017.xml`)
- **fast_unit-017** `tests/unit/test_fabric_guards.py::test_guard_no_direct_sqlite3_in_domain_code[py_file609]` — AssertionError: NEW sqlite3 import in previously-portable module risk/portfolio_guard.py — domain code must not depend on sqlite3 (Phase 32). Migrate the consumer to the fabric instead.
assert 'risk/portfolio_guard.py' in frozenset({'accounting/core.py', 'adapters/database/audit_repository.py', 'adapters/database/broker_history.py', 'adapters/database/dead_letter_store.py', 'adapters/database/executions_idempotency.py', 'adapters/database/provider_store.py', ...}) py_file = PosixPath('/var/tmp/dar-quant-local/src/nexus_scalp/risk/portfolio_guard.py')

    @pytest.mark.parametrize("py_file", _production_python_files())
    def test_guard_no_direct_sqlite3_in_domain_code(py_file: Path) -> None:
        """Guard 1 / Phase 32: no NEW sqlite3 import appears in domain code.
    
        The baseline (tests/fixtures/fabric_sqlite3_baseline.txt) holds the 80
        pre-existing offenders until PRs 2-4 migrate them; the set must only
        shrink.  A module absent from the baseline that imports sqlite3 is a
        regression and fails here.
        """
        text = py_file.read_text(encoding="utf-8", errors="replace")
        hits = re.findall(r"^\s*(?:import\s+sqlite3|from\s+sqlite3\ (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-017.xml`)
- **fast_unit-017** `tests/unit/test_fabric_guards.py::test_guard_no_pragma_outside_sqlite_infra` — AssertionError: NEW PRAGMA outside SQLite infra: ['risk/portfolio_guard.py: PRAGMA', 'risk/portfolio_guard.py: PRAGMA', 'risk/portfolio_guard.py: PRAGMA', 'risk/portfolio_guard.py: PRAGMA']
assert not ['risk/portfolio_guard.py: PRAGMA', 'risk/portfolio_guard.py: PRAGMA', 'risk/portfolio_guard.py: PRAGMA', 'risk/portfolio_guard.py: PRAGMA'] def test_guard_no_pragma_outside_sqlite_infra() -> None:
        """Guard 2: no NEW PRAGMA appears outside the SQLite infrastructure."""
        offenders: list[str] = []
        baseline = _baseline_offenders()
        for p in sorted((SRC_ROOT).rglob("*.py")):
            rel = p.relative_to(SRC_ROOT).as_posix()
            # The whole database/ package IS the infrastructure layer: drivers,
            # fabric, migration engine, manifests, health and app_columns are
            # where SQLite-specific behavior is allowed to live.
            if rel.startswith("database/") or rel.startswith("adapters/database/"):
                continue
            text = _code_without_docstrings_comments(p, needle="PRAGMA")
            offenders.extend([f"{rel}: PRAGMA"] * len(re.findall(r"PRAGMA", text)))
        # Pre-existing violations are tracked in the  (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-017.xml`)
- **fast_unit-017** `tests/unit/test_fabric_guards.py::test_guard_no_raw_connect_outside_infra` — AssertionError: NEW raw sqlite3.connect outside infra: ['risk/portfolio_guard.py: raw sqlite3.connect']
assert not ['risk/portfolio_guard.py: raw sqlite3.connect'] def test_guard_no_raw_connect_outside_infra() -> None:
        """Guard 3: no NEW raw sqlite3.connect outside the fabric/driver layer."""
        offenders: list[str] = []
        baseline = _baseline_offenders()
        for p in sorted((SRC_ROOT).rglob("*.py")):
            rel = p.relative_to(SRC_ROOT).as_posix()
            if rel.startswith("database/") or rel.startswith("adapters/database/"):
                continue
            text = _code_without_docstrings_comments(p, needle="sqlite3")
            offenders.extend(
                [f"{rel}: raw sqlite3.connect"] * len(re.findall(r"sqlite3\.connect\s*\(", text))
            )
        new_offenders = [o for o in offenders if o.split(":")[0] not in baseline]
>       assert not new_offenders, f"NEW raw sqlite3.connect outside infra: {new_offenders[:5]}"
E       AssertionError: NEW raw sqlite3.connect outside infra: ['risk/portfolio_guard.py: raw sqlite3.connect']
E       assert not ['risk/portfolio_guard.py: raw sqlite3.connect']

tests/unit/test_fabric_guards.py:24 (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-017.xml`)
- **security-001** `tests/unit/test_fault_injection_observability.py::test_f3_corrupted_scaler_artifact_is_loud_not_silent` — AssertionError: corrupted scaler must log [SCALER_DEGRADED], never load silently
assert False
 +  where False = any(<generator object test_f3_corrupted_scaler_artifact_is_loud_not_silent.<locals>.<genexpr> at 0x7fcb6a337b40>) tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/security-001/test_f3_corrupted_scaler_artif0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7fcb6a323b90>

    def test_f3_corrupted_scaler_artifact_is_loud_not_silent(tmp_path, monkeypatch) -> None:
        from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter
        from nexus_scalp.application.live_engine import LiveEngine
        from nexus_scalp.configuration.config import AppConfig
    
        model_path = tmp_path / "model.pt"
        np.savez(
            model_path.with_suffix(".scaler.npz"),
            mean=np.zeros(50, dtype=np.float32),
            std=np.zeros(50, dtype=np.float32),
        )
        config = AppConfig.model_validate(
            {
                "execution": {"symbol": "XAUUSD", "mode": "PAPER", "magic_number": 888201},
                "model": {"model_artifact_path": str(model_path)},
                "telegram": {"enabled": False, "bot_to (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/security/security-001.xml`)
- **fast_unit-018** `tests/unit/test_frontend_release_validation.py::test_build_scripts_parse_in_windows_powershell_and_pwsh` — FileNotFoundError: [Errno 2] No such file or directory: 'powershell.exe' def test_build_scripts_parse_in_windows_powershell_and_pwsh() -> None:
        """A script that does not PARSE cannot gate anything. Windows PowerShell
        5.1 decodes BOM-less UTF-8 .ps1 with the system ANSI codepage, and an em
        dash inside a double-quoted literal then terminates the string early —
        so both edited scripts are required to parse clean on BOTH shells."""
        import subprocess
    
        for script in (BUILD_PS1, CLEAN_INSTALL_PS1):
            for shell in ("powershell.exe", "pwsh.exe"):
                probe = (
                    "$e = $null; [void][System.Management.Automation.Language.Parser]"
                    f'::ParseFile("{script}", [ref]$null, [ref]$e); "@($e).Count"'
                )
>               proc = subprocess.run(
                    [shell, "-NoProfile", "-Command", probe],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )

tests/unit/test_frontend_release_validation.py:415: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-018.xml`)
- **fast_unit-019** `tests/unit/test_go_direct_serving_parity.py::test_config_schema_parity` — AssertionError: assert ['enabled_sym..., 'timeframe'] == ['authorizati..., 'mode', ...]
  
  At index 0 diff: 'enabled_symbols' != 'authorization_mandate_digest'
  Right contains 3 more items, first extra item: 'require_local_authorization'
  
  Full diff: (-: missing in left side, +: extra in left side)
    [
  -     'authorization_mandate_digest',...
  
  ...Full output truncated, use '-vv' to show go_direct_server = 'http://127.0.0.1:46489'
py_client = <starlette.testclient.TestClient object at 0x7fbf128cf790>

    def test_config_schema_parity(go_direct_server: str, py_client: TestClient) -> None:
        path = "/api/v1/config/schema"
        py_resp = py_client.get(path)
        assert py_resp.status_code == 200
        py_body = py_resp.json()
    
        go_status, go_headers, go_body = _get_go(go_direct_server, path)
        assert go_status == 200
        assert go_headers.get("x-nse-routing-target") == "go-direct"
    
        # Envelope
        assert set(go_body.keys()) == set(py_body.keys()) == {"data", "meta"}
    
        go_data, py_data = go_body["data"], py_body["data"]
        assert set(go_data.keys()) == set(py_data.keys()) == {"sections", "count", "at"}
     (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-019.xml`)
- **fast_unit-020** `tests/unit/test_htf_warmup_gate.py::test_11_warmup_state_transitions_emit_expected_log_events` — AssertionError: assert '[WARMUP] START' in '' base_config = AppConfig(execution=ExecutionConfig(symbol='XAUUSD', mode=<ExecutionMode.PAPER: 'PAPER'>, timeframe='M1', magic_number...rt=None, database_hygiene=None, storage=None, freshness=FreshnessConfig(enabled=True, max_age_sec=30.0), learning=None)

    @pytest.mark.asyncio
    async def test_11_warmup_state_transitions_emit_expected_log_events(base_config):
        adapter = FakeMT5Adapter(h1_count=14, h4_count=14, m1_count=3500)
        audit = MagicMock()
        engine = LiveEngine(
            config=base_config, adapter=adapter, audit_repo=audit, force_fresh_model=True
        )
    
        with patch("nexus_scalp.application.live_engine.logger.info") as mock_log_info:
            await engine._cold_start_warmup("XAUUSD")
            log_msgs = " ".join([str(call[0][0]) for call in mock_log_info.call_args_list])
>           assert "[WARMUP] START" in log_msgs
E           AssertionError: assert '[WARMUP] START' in ''

tests/unit/test_htf_warmup_gate.py:314: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-020.xml`)
- **fast_unit-020** `tests/unit/test_htf_warmup_gate.py::test_12_feature_status_labels_are_scope_honest` — nexus_scalp.model_lifecycle.load_integrity.ArtifactIntegrityError: LOAD_REJECTED: artifact missing or empty (model.pt) base_config = AppConfig(execution=ExecutionConfig(symbol='XAUUSD', mode=<ExecutionMode.PAPER: 'PAPER'>, timeframe='M1', magic_number...rt=None, database_hygiene=None, storage=None, freshness=FreshnessConfig(enabled=True, max_age_sec=30.0), learning=None)
capsys = <_pytest.capture.CaptureFixture object at 0x7fef2ad2bb10>

    @pytest.mark.asyncio
    async def test_12_feature_status_labels_are_scope_honest(base_config, capsys):
        """[FEATURE_STATUS] must never claim total_features=50 while a 70D bundle
        defines the model input; counters must be base_fallbacks/htf_fallbacks."""
        adapter = FakeMT5Adapter(h1_count=14, h4_count=14, m1_count=3500)
>       engine = LiveEngine(config=base_config, adapter=adapter, audit_repo=MagicMock())
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_htf_warmup_gate.py:332: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <nexus_scalp.application.live_engine.LiveEngine object at 0x7fef6002b950>
config = AppConfig(execution (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-020.xml`)
- **fast_unit-020** `tests/unit/test_htf_warmup_gate.py::test_13_warmup_complete_never_contradicts_feature_status` — nexus_scalp.model_lifecycle.load_integrity.ArtifactIntegrityError: LOAD_REJECTED: artifact missing or empty (model.pt) base_config = AppConfig(execution=ExecutionConfig(symbol='XAUUSD', mode=<ExecutionMode.PAPER: 'PAPER'>, timeframe='M1', magic_number...rt=None, database_hygiene=None, storage=None, freshness=FreshnessConfig(enabled=True, max_age_sec=30.0), learning=None)
capsys = <_pytest.capture.CaptureFixture object at 0x7fef2a82d790>

    @pytest.mark.asyncio
    async def test_13_warmup_complete_never_contradicts_feature_status(base_config, capsys):
        """[WARMUP] COMPLETE must not report fallback_features=0 when
        [FEATURE_STATUS] counted nonzero base fallbacks (BUG-070-5 class)."""
        adapter = FakeMT5Adapter(h1_count=14, h4_count=14, m1_count=3500)
>       engine = LiveEngine(config=base_config, adapter=adapter, audit_repo=MagicMock())
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_htf_warmup_gate.py:352: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <nexus_scalp.application.live_engine.LiveEngine object at 0x7fef2124ccd0>
config = AppConfig(execution=Execut (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-020.xml`)
- **fast_unit-020** `tests/unit/test_htf_warmup_gate.py::test_4_normal_inference_blocked_while_warmup_incomplete` — AssertionError: Expected '_infer_probabilities' to not have been called. Called 1 times.
[+6 more lines; full report in element text] base_config = AppConfig(execution=ExecutionConfig(symbol='XAUUSD', mode=<ExecutionMode.PAPER: 'PAPER'>, timeframe='M1', magic_number...rt=None, database_hygiene=None, storage=None, freshness=FreshnessConfig(enabled=True, max_age_sec=30.0), learning=None)

    def test_4_normal_inference_blocked_while_warmup_incomplete(base_config):
        adapter = FakeMT5Adapter(h1_count=5, h4_count=14)
        audit = MagicMock()
        engine = LiveEngine(
            config=base_config, adapter=adapter, audit_repo=audit, force_fresh_model=True
        )
    
        engine.warmup_state = "SAFE_NOT_READY"
        engine._inference_enabled = False
    
        tick = adapter.get_last_tick("XAUUSD")
        account = adapter.get_account_info()
    
        with patch.object(engine, "_infer_probabilities") as mock_infer:
            engine._process_tick_pipeline(tick, account)
>           mock_infer.assert_not_called()

tests/unit/test_htf_warmup_gate.py:175: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <MagicMock name=' (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-020.xml`)
- **fast_unit-020** `tests/unit/test_htf_warmup_gate.py::test_5_htf_fallback_caused_by_insufficient_history_is_detectable` — AssertionError: assert 'READY' == 'SAFE_NOT_READY'
  
  - SAFE_NOT_READY
  + READY base_config = AppConfig(execution=ExecutionConfig(symbol='XAUUSD', mode=<ExecutionMode.PAPER: 'PAPER'>, timeframe='M1', magic_number...rt=None, database_hygiene=None, storage=None, freshness=FreshnessConfig(enabled=True, max_age_sec=30.0), learning=None)

    @pytest.mark.asyncio
    async def test_5_htf_fallback_caused_by_insufficient_history_is_detectable(base_config):
        adapter = FakeMT5Adapter(
            h1_count=14, h4_count=14, m1_count=50
        )  # m1_count=50 means aggregated H1/H4 bars will be empty
        audit = MagicMock()
        engine = LiveEngine(
            config=base_config, adapter=adapter, audit_repo=audit, force_fresh_model=True
        )
    
        await engine._cold_start_warmup("XAUUSD")
    
>       assert engine.warmup_state == "SAFE_NOT_READY"
E       AssertionError: assert 'READY' == 'SAFE_NOT_READY'
E         
E         - SAFE_NOT_READY
E         + READY

tests/unit/test_htf_warmup_gate.py:196: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-020.xml`)
- **fast_unit-020** `tests/unit/test_htf_warmup_gate.py::test_9_warmup_failure_remains_fail_safe` — AssertionError: assert 'READY' == 'SAFE_NOT_READY'
  
  - SAFE_NOT_READY
  + READY base_config = AppConfig(execution=ExecutionConfig(symbol='XAUUSD', mode=<ExecutionMode.PAPER: 'PAPER'>, timeframe='M1', magic_number...rt=None, database_hygiene=None, storage=None, freshness=FreshnessConfig(enabled=True, max_age_sec=30.0), learning=None)

    @pytest.mark.asyncio
    async def test_9_warmup_failure_remains_fail_safe(base_config):
        adapter = FakeMT5Adapter(h1_count=0, h4_count=0, m1_count=0)
        audit = MagicMock()
        engine = LiveEngine(
            config=base_config, adapter=adapter, audit_repo=audit, force_fresh_model=True
        )
    
        await engine._cold_start_warmup("XAUUSD")
    
>       assert engine.warmup_state == "SAFE_NOT_READY"
E       AssertionError: assert 'READY' == 'SAFE_NOT_READY'
E         
E         - SAFE_NOT_READY
E         + READY

tests/unit/test_htf_warmup_gate.py:267: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-020.xml`)
- **fast_unit-020** `tests/unit/test_htf_warmup_gate.py::test_insufficient_history_results_in_not_ready[insufficient_h1]` — AssertionError: assert 'READY' == 'SAFE_NOT_READY'
  
  - SAFE_NOT_READY
  + READY base_config = AppConfig(execution=ExecutionConfig(symbol='XAUUSD', mode=<ExecutionMode.PAPER: 'PAPER'>, timeframe='M1', magic_number...rt=None, database_hygiene=None, storage=None, freshness=FreshnessConfig(enabled=True, max_age_sec=30.0), learning=None)
h1_count = 5, h4_count = 14

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("h1_count", "h4_count"),
        [(5, 14), (14, 2)],
        ids=["insufficient_h1", "insufficient_h4"],
    )
    async def test_insufficient_history_results_in_not_ready(base_config, h1_count, h4_count):
        adapter = FakeMT5Adapter(h1_count=h1_count, h4_count=h4_count, m1_count=3500)
        audit = MagicMock()
        engine = LiveEngine(
            config=base_config, adapter=adapter, audit_repo=audit, force_fresh_model=True
        )
    
        await engine._cold_start_warmup("XAUUSD")
    
>       assert engine.warmup_state == "SAFE_NOT_READY"
E       AssertionError: assert 'READY' == 'SAFE_NOT_READY'
E         
E         - SAFE_NOT_READY
E         + READY

tests/unit/test_htf_warmup_gate.py:140: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-020.xml`)
- **fast_unit-020** `tests/unit/test_htf_warmup_gate.py::test_insufficient_history_results_in_not_ready[insufficient_h4]` — AssertionError: assert 'READY' == 'SAFE_NOT_READY'
  
  - SAFE_NOT_READY
  + READY base_config = AppConfig(execution=ExecutionConfig(symbol='XAUUSD', mode=<ExecutionMode.PAPER: 'PAPER'>, timeframe='M1', magic_number...rt=None, database_hygiene=None, storage=None, freshness=FreshnessConfig(enabled=True, max_age_sec=30.0), learning=None)
h1_count = 14, h4_count = 2

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("h1_count", "h4_count"),
        [(5, 14), (14, 2)],
        ids=["insufficient_h1", "insufficient_h4"],
    )
    async def test_insufficient_history_results_in_not_ready(base_config, h1_count, h4_count):
        adapter = FakeMT5Adapter(h1_count=h1_count, h4_count=h4_count, m1_count=3500)
        audit = MagicMock()
        engine = LiveEngine(
            config=base_config, adapter=adapter, audit_repo=audit, force_fresh_model=True
        )
    
        await engine._cold_start_warmup("XAUUSD")
    
>       assert engine.warmup_state == "SAFE_NOT_READY"
E       AssertionError: assert 'READY' == 'SAFE_NOT_READY'
E         
E         - SAFE_NOT_READY
E         + READY

tests/unit/test_htf_warmup_gate.py:140: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-020.xml`)
- **fast_unit-020** `tests/unit/test_incidents.py::TestMt5LedgerDivergence::test_divergence_detected` — assert 0 >= 1 self = <tests.unit.test_incidents.TestMt5LedgerDivergence object at 0x7fef70b2bbd0>
tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-020/test_divergence_detected0')

    def test_divergence_detected(self, tmp_path: Path) -> None:
        db = _audit_db(tmp_path)
        res = broker_ledger_divergence(db)
        # 1 zero-PnL ledger row against real broker PnL
>       assert res["divergence_count"] >= 1
E       assert 0 >= 1

tests/unit/test_incidents.py:628: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-020.xml`)
- **fast_unit-021** `tests/unit/test_lane_c_new_log_records.py::test_f1_runtime_mode_trade_allowed_probe_failure_is_loud` — AssertionError: assert 'LIVE / TRADE_BLOCKED' == 'LIVE'
  
  - LIVE
  + LIVE / TRADE_BLOCKED cap_capture = <_CaptureHandler (DEBUG)>

    def test_f1_runtime_mode_trade_allowed_probe_failure_is_loud(cap_capture):
        from nexus_scalp.application import live_engine as le
    
        class _Snap:
            def __getattr__(self, name):
                if name == "trade_allowed":
                    raise ValueError("runtime-config probe raised")
                raise AttributeError(name)
    
        class _Mode:
            value = "LIVE"
    
        eng = SimpleNamespace()
        eng.config = SimpleNamespace(execution=SimpleNamespace(mode=_Mode()))
        eng.adapter = SimpleNamespace(is_connected=lambda: True)
        eng._account_snapshot = _Snap()
        eng._runtime_mode = None
    
        result = le.LiveEngine._update_runtime_mode(eng)
        assert result is None
>       assert eng._runtime_mode == "LIVE"  # legacy outcome: permissive default
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       AssertionError: assert 'LIVE / TRADE_BLOCKED' == 'LIVE'
E         
E         - LIVE
E         + LIVE / TRADE_BLOCKED

tests/unit/test_lane_c_new_log_records.py:130: Assertio (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-021.xml`)
- **fast_unit-021** `tests/unit/test_lane_c_new_log_records.py::test_f3_mode_swap_broker_identity_failure_is_loud` — assert False is True cap_capture = <_CaptureHandler (DEBUG)>

    def test_f3_mode_swap_broker_identity_failure_is_loud(cap_capture):
        """PAPER->LIVE hot-swap must log MODE_CONFIGURE_BROKER_IDENTITY_FAILED when
        the fresh adapter identity re-stamp raises, and still succeed (isolated)."""
        from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter
        from nexus_scalp.application.live.runtime_mode import RuntimeModeService
    
        class _BoomIdentMT5:
            current_account_source = None
    
            def __init__(self, account=None, password=None, server=None, timeout=5000, retries=3):
                pass
    
            def configure_broker_identity(self, magic=None, bot_symbol=None):
                raise RuntimeError("identity stamp boom")
    
            def connect(self):
                return False
    
            def disconnect(self):
                pass
    
        class _Exec:
            mode = ExecutionMode.PAPER
            symbol = "XAUUSD"
            magic_number = 999101
    
        class _OM:
            adapter = None
            mt5_adapter = None
    
        eng = SimpleNamespace()
        eng.config = Sim (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-021.xml`)
- **fast_unit-021** `tests/unit/test_launcher_paper_boundary_bug212.py::test_boot_alignment_live_keeps_real_adapter` — nexus_scalp.model_lifecycle.serving_contract.IncompatibleArtifactError: CLASS_HEAD_MISMATCH: model.pt tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-021/test_boot_alignment_live_keeps0')

    def test_boot_alignment_live_keeps_real_adapter(tmp_path) -> None:
        """LIVE boots are untouched by the alignment (no LIVE behavior change)."""
        from nexus_scalp.adapters.mt5.mt5_adapter import DirectMT5Adapter
    
        real = DirectMT5Adapter()
>       engine = _make_engine(ExecutionMode.LIVE, real, tmp_path=tmp_path)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_launcher_paper_boundary_bug212.py:181: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

mode = <ExecutionMode.LIVE: 'LIVE'>
adapter = <nexus_scalp.adapters.mt5.mt5_adapter.DirectMT5Adapter object at 0x7f670a390510>
tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-021/test_boot_alignment_live_keeps0')

    def _make_engine(mode: ExecutionMode, adapter: object, tmp_path=None) -> LiveEngine:
        from nexus_scalp.configuration.config import AppConfig
    
        cfg = AppConfig()
        cfg.exec (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-021.xml`)
- **fast_unit-021** `tests/unit/test_launcher_paper_boundary_bug212.py::test_boot_alignment_paper_keeps_paper_adapter` — nexus_scalp.model_lifecycle.serving_contract.IncompatibleArtifactError: CLASS_HEAD_MISMATCH: model.pt tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-021/test_boot_alignment_paper_keep0')

    def test_boot_alignment_paper_keeps_paper_adapter(tmp_path) -> None:
        """A PaperMT5Adapter on a PAPER boot is returned unchanged (no churn)."""
        from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter
    
        paper = PaperMT5Adapter(symbol="XAUUSD")
>       engine = _make_engine(ExecutionMode.PAPER, paper, tmp_path=tmp_path)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_launcher_paper_boundary_bug212.py:156: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

mode = <ExecutionMode.PAPER: 'PAPER'>
adapter = <nexus_scalp.adapters.paper.paper_adapter.PaperMT5Adapter object at 0x7f670a439710>
tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-021/test_boot_alignment_paper_keep0')

    def _make_engine(mode: ExecutionMode, adapter: object, tmp_path=None) -> LiveEngine:
        from nexus_scalp.configuration.config import AppConfig
    
        cfg =  (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-021.xml`)
- **fast_unit-021** `tests/unit/test_launcher_paper_boundary_bug212.py::test_boot_alignment_paper_replaces_real_adapter` — nexus_scalp.model_lifecycle.serving_contract.IncompatibleArtifactError: CLASS_HEAD_MISMATCH: model.pt tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-021/test_boot_alignment_paper_repl0')

    def test_boot_alignment_paper_replaces_real_adapter(tmp_path) -> None:
        """BUG-212 core regression: a PAPER boot must never keep DirectMT5Adapter."""
        from nexus_scalp.adapters.mt5.mt5_adapter import DirectMT5Adapter
        from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter
    
        real = DirectMT5Adapter()
>       engine = _make_engine(ExecutionMode.PAPER, real, tmp_path=tmp_path)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_launcher_paper_boundary_bug212.py:143: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

mode = <ExecutionMode.PAPER: 'PAPER'>
adapter = <nexus_scalp.adapters.mt5.mt5_adapter.DirectMT5Adapter object at 0x7f670a41dd90>
tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-021/test_boot_alignment_paper_repl0')

    def _make_engine(mode: ExecutionMode, adapter: object, tmp_path=None) -> LiveEngine:
        from nexus_sca (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-021.xml`)
- **fast_unit-021** `tests/unit/test_launcher_paper_boundary_bug212.py::test_boot_alignment_shadow_keeps_live_data_adapter` — nexus_scalp.model_lifecycle.serving_contract.IncompatibleArtifactError: CLASS_HEAD_MISMATCH: model.pt tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-021/test_boot_alignment_shadow_kee0')

    def test_boot_alignment_shadow_keeps_live_data_adapter(tmp_path) -> None:
        """SHADOW keeps its live-data adapter (observation contract, not identity).
    
        The shadow-observation contract needs the REAL feed/positions to record
        evidence; the no-mutation guarantee is enforced by the decision-path
        boundary (SHADOW_BOUNDARY), tested below.
        """
        from nexus_scalp.adapters.mt5.mt5_adapter import DirectMT5Adapter
    
        real = DirectMT5Adapter()
>       engine = _make_engine(ExecutionMode.SHADOW, real, tmp_path=tmp_path)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_launcher_paper_boundary_bug212.py:171: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

mode = <ExecutionMode.SHADOW: 'SHADOW'>
adapter = <nexus_scalp.adapters.mt5.mt5_adapter.DirectMT5Adapter object at 0x7f670a79a610>
tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_uni (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-021.xml`)
- **fast_unit-021** `tests/unit/test_launcher_paper_boundary_bug212.py::test_engine_constructor_aligns_adapter_at_boot` — nexus_scalp.model_lifecycle.serving_contract.IncompatibleArtifactError: CLASS_HEAD_MISMATCH: model.pt tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-021/test_engine_constructor_aligns0')

    def test_engine_constructor_aligns_adapter_at_boot(tmp_path) -> None:
        """The __init__ defense-in-depth: constructing LiveEngine with a real
        adapter under PAPER must leave engine.adapter as the simulation adapter
        BEFORE any downstream wiring (OrderLifecycleManager sees the boundary)."""
        from nexus_scalp.adapters.mt5.mt5_adapter import DirectMT5Adapter
        from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter
    
        real = DirectMT5Adapter()
>       engine = _make_engine(ExecutionMode.PAPER, real, tmp_path=tmp_path)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_launcher_paper_boundary_bug212.py:194: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

mode = <ExecutionMode.PAPER: 'PAPER'>
adapter = <nexus_scalp.adapters.mt5.mt5_adapter.DirectMT5Adapter object at 0x7f671a143790>
tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_u (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-021.xml`)
- **fast_unit-021** `tests/unit/test_launcher_paper_boundary_bug212.py::test_hot_mode_switch_contract_unchanged` — nexus_scalp.model_lifecycle.serving_contract.IncompatibleArtifactError: CLASS_HEAD_MISMATCH: model.pt tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-021/test_hot_mode_switch_contract_0')

    def test_hot_mode_switch_contract_unchanged(tmp_path) -> None:
        """set_execution_mode keeps its BUG-148 hot-swap behavior (PAPER+SHADOW
        swap to simulation on a mode CHANGE) — the boot alignment must not have
        altered the hot path."""
        from nexus_scalp.adapters.mt5.mt5_adapter import DirectMT5Adapter
        from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter
    
        real = DirectMT5Adapter()
>       engine = _make_engine(ExecutionMode.LIVE, real, tmp_path=tmp_path)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_launcher_paper_boundary_bug212.py:361: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

mode = <ExecutionMode.LIVE: 'LIVE'>
adapter = <nexus_scalp.adapters.mt5.mt5_adapter.DirectMT5Adapter object at 0x7f670b141190>
tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-021/test_hot_mode_switch_contract_0')

    def _make_en (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-021.xml`)
- **fast_unit-021** `tests/unit/test_ld4_worker_kick_timeout.py::TestTimeoutLogVisibility::test_timeout_log_includes_last_cycle_duration` — AssertionError: a hung call must still log TIMEOUT and be detached
assert [] self = <tests.unit.test_ld4_worker_kick_timeout.TestTimeoutLogVisibility object at 0x7f6728b5fc10>
capsys = <_pytest.capture.CaptureFixture object at 0x7f66f829b090>

    @pytest.mark.asyncio
    async def test_timeout_log_includes_last_cycle_duration(self, capsys):
        """LD-4 part 2: the line must say how long healthy cycles take."""
        inflight: set[str] = set()
        background: set = set()
        # A worker whose previous healthy cycle took 132s — the operator needs
        # to see that next to a 45s budget to read the log correctly.
        worker = _SlowWorker(cycle_sec=0.4, last_cycle_duration=132.0)
    
        await _await_kick("RESEARCH", worker.tick, inflight, background, timeout_sec=0.1)
    
        timeout_lines = _collect_timeout_lines(capsys)
>       assert timeout_lines, "a hung call must still log TIMEOUT and be detached"
E       AssertionError: a hung call must still log TIMEOUT and be detached
E       assert []

tests/unit/test_ld4_worker_kick_timeout.py:167: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-021.xml`)
- **fast_unit-021** `tests/unit/test_ld4_worker_kick_timeout.py::TestTimeoutLogVisibility::test_timeout_log_unknown_when_worker_has_no_duration` — assert [] self = <tests.unit.test_ld4_worker_kick_timeout.TestTimeoutLogVisibility object at 0x7f6728b5f7d0>
capsys = <_pytest.capture.CaptureFixture object at 0x7f66e20ee590>

    @pytest.mark.asyncio
    async def test_timeout_log_unknown_when_worker_has_no_duration(self, capsys):
        """No duration attribute -> an explicit `unknown`, never an exception."""
        inflight: set[str] = set()
        background: set = set()
    
        class _Bare:
            def tick(self):
                time.sleep(0.3)
    
        await _await_kick("CAL", _Bare().tick, inflight, background, timeout_sec=0.1)
    
        lines = _collect_timeout_lines(capsys)
>       assert lines
E       assert []

tests/unit/test_ld4_worker_kick_timeout.py:204: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-021.xml`)
- **fast_unit-022** `tests/unit/test_liquidity_task02_integration.py::test_task02_01_default_liquidity_off` — AssertionError: assert True is False
 +  where True = ModelConfig(confidence_threshold=0.35, feature_schema_version='v1.0', model_artifact_path='artifacts/models/scalp/XAUUSD/70d_liquidity/model.pt', liquidity_features_enabled=True).liquidity_features_enabled
[+1 more line; full report in element text] def test_task02_01_default_liquidity_off() -> None:
        """Fresh AppConfig -> liquidity_features_enabled defaults to False."""
        cfg = AppConfig()
>       assert cfg.model.liquidity_features_enabled is False
E       AssertionError: assert True is False
E        +  where True = ModelConfig(confidence_threshold=0.35, feature_schema_version='v1.0', model_artifact_path='artifacts/models/scalp/XAUUSD/70d_liquidity/model.pt', liquidity_features_enabled=True).liquidity_features_enabled
E        +    where ModelConfig(confidence_threshold=0.35, feature_schema_version='v1.0', model_artifact_path='artifacts/models/scalp/XAUUSD/70d_liquidity/model.pt', liquidity_features_enabled=True) = AppConfig(execution=ExecutionConfig(symbol='XAUUSD', mode=<ExecutionMode.PAPER: 'PAPER'>, timeframe='M1', magic_number=888101, max_slippage_points=30, enabled_symbols=['XAUUSD'], require_local_authoriz (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-022.xml`)
- **fast_unit-022** `tests/unit/test_liquidity_task02_integration.py::test_task02_02_missing_setting_resolves_off` — AssertionError: assert True is False
 +  where True = ModelConfig(confidence_threshold=0.35, feature_schema_version='v1.0', model_artifact_path='artifacts/models/scalp/XAUUSD/70d_liquidity/model.pt', liquidity_features_enabled=True).liquidity_features_enabled
[+1 more line; full report in element text] tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-022/test_task02_02_missing_setting0')

    def test_task02_02_missing_setting_resolves_off(tmp_path) -> None:
        """An existing installation WITHOUT the setting resolves OFF (no
        'feature code exists' inference)."""
        db = SettingsDatabase(db_path=tmp_path / "settings.db")
        svc = SettingsService(db=db)
        row = svc.db.get("model.liquidity_features_enabled")
        assert row is None  # genuinely absent
        # the effective value resolves via the config default
        cfg = AppConfig()
>       assert cfg.model.liquidity_features_enabled is False
E       AssertionError: assert True is False
E        +  where True = ModelConfig(confidence_threshold=0.35, feature_schema_version='v1.0', model_artifact_path='artifacts/models/scalp/XAUUSD/70d_liquidity/model.pt', liquidity_features_enable (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-022.xml`)
- **fast_unit-022** `tests/unit/test_liquidity_task02_integration.py::test_task02_15_golden_snapshot_parity` — AssertionError: golden mismatch at trending_up
assert [0.25, 0.75, ...464, 3.0, ...] == [1.41751, 1.1...0.108398, ...]
  
  At index 0 diff: 0.25 != 1.41751
  
  Full diff: (-: missing in left side, +: extra in left side)
    [
  -     1.41751,
  +     0.25,...
  
  ...Full output truncated, use '-vv' to show tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-022/test_task02_15_golden_snapshot0')

    def test_task02_15_golden_snapshot_parity(tmp_path) -> None:
        """The tests/golden/liquidity_70d_reference.json samples must recompute
        identically from their input context (determinism + permanent regression
        reference)."""
        import json
        from datetime import datetime
    
        import polars as pl
    
        from nexus_scalp.features.liquidity_engine import compute_liquidity_features
        from nexus_scalp.market_data.bar_aggregator import BarData
    
        golden_path = (
            Path(__file__).resolve().parents[2] / "tests" / "golden" / "liquidity_70d_reference.json"
        )
        if not golden_path.exists():
            pytest.skip("golden liquidity reference not generated")
        # The reference recomputation  (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-022.xml`)
- **fast_unit-023** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[10.0]` — KeyError: 'risk_usd' live_client = <starlette.testclient.TestClient object at 0x7efcde03e610>
equity = 10.0

    @pytest.mark.parametrize(
        "equity",
        [10.0, 25.0, 50.0, 100.0, 500.0, 1000.0, 10000.0, 100000.0, 1000000.0],
    )
    def test_accounting_plan_scales_across_account_sizes(live_client, equity):
        """No NaN/Inf/negative numbers for $10 .. $1M+ accounts."""
        body = _accounting_plan(live_client, equity)
        assert body["available"] is True
        plan = body["plan"]
        assert plan is not None
        for key, val in plan.items():
            if key in (
                "note",
                "entry",
                "stop_loss",
                "sl_distance",
                "lot_size",
                "lot_step",
                "min_lot",
                "max_lot",
                "margin_required",
                "exposure_pct",
            ):
                if val is not None and isinstance(val, (int, float)):
                    import math
    
                    assert math.isfinite(val), f"{key}={val} not finite at equity={equity}"
                    assert val >= 0, f"{key}={val} negative at equity={equity}"
>       assert (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-023.xml`)
- **fast_unit-023** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[100.0]` — KeyError: 'risk_usd' live_client = <starlette.testclient.TestClient object at 0x7efcde03e610>
equity = 100.0

    @pytest.mark.parametrize(
        "equity",
        [10.0, 25.0, 50.0, 100.0, 500.0, 1000.0, 10000.0, 100000.0, 1000000.0],
    )
    def test_accounting_plan_scales_across_account_sizes(live_client, equity):
        """No NaN/Inf/negative numbers for $10 .. $1M+ accounts."""
        body = _accounting_plan(live_client, equity)
        assert body["available"] is True
        plan = body["plan"]
        assert plan is not None
        for key, val in plan.items():
            if key in (
                "note",
                "entry",
                "stop_loss",
                "sl_distance",
                "lot_size",
                "lot_step",
                "min_lot",
                "max_lot",
                "margin_required",
                "exposure_pct",
            ):
                if val is not None and isinstance(val, (int, float)):
                    import math
    
                    assert math.isfinite(val), f"{key}={val} not finite at equity={equity}"
                    assert val >= 0, f"{key}={val} negative at equity={equity}"
>       asser (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-023.xml`)
- **fast_unit-023** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[1000.0]` — KeyError: 'risk_usd' live_client = <starlette.testclient.TestClient object at 0x7efcde03e610>
equity = 1000.0

    @pytest.mark.parametrize(
        "equity",
        [10.0, 25.0, 50.0, 100.0, 500.0, 1000.0, 10000.0, 100000.0, 1000000.0],
    )
    def test_accounting_plan_scales_across_account_sizes(live_client, equity):
        """No NaN/Inf/negative numbers for $10 .. $1M+ accounts."""
        body = _accounting_plan(live_client, equity)
        assert body["available"] is True
        plan = body["plan"]
        assert plan is not None
        for key, val in plan.items():
            if key in (
                "note",
                "entry",
                "stop_loss",
                "sl_distance",
                "lot_size",
                "lot_step",
                "min_lot",
                "max_lot",
                "margin_required",
                "exposure_pct",
            ):
                if val is not None and isinstance(val, (int, float)):
                    import math
    
                    assert math.isfinite(val), f"{key}={val} not finite at equity={equity}"
                    assert val >= 0, f"{key}={val} negative at equity={equity}"
>       asse (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-023.xml`)
- **fast_unit-023** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[10000.0]` — KeyError: 'risk_usd' live_client = <starlette.testclient.TestClient object at 0x7efcde03e610>
equity = 10000.0

    @pytest.mark.parametrize(
        "equity",
        [10.0, 25.0, 50.0, 100.0, 500.0, 1000.0, 10000.0, 100000.0, 1000000.0],
    )
    def test_accounting_plan_scales_across_account_sizes(live_client, equity):
        """No NaN/Inf/negative numbers for $10 .. $1M+ accounts."""
        body = _accounting_plan(live_client, equity)
        assert body["available"] is True
        plan = body["plan"]
        assert plan is not None
        for key, val in plan.items():
            if key in (
                "note",
                "entry",
                "stop_loss",
                "sl_distance",
                "lot_size",
                "lot_step",
                "min_lot",
                "max_lot",
                "margin_required",
                "exposure_pct",
            ):
                if val is not None and isinstance(val, (int, float)):
                    import math
    
                    assert math.isfinite(val), f"{key}={val} not finite at equity={equity}"
                    assert val >= 0, f"{key}={val} negative at equity={equity}"
>       ass (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-023.xml`)
- **fast_unit-023** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[100000.0]` — KeyError: 'risk_usd' live_client = <starlette.testclient.TestClient object at 0x7efcde03e610>
equity = 100000.0

    @pytest.mark.parametrize(
        "equity",
        [10.0, 25.0, 50.0, 100.0, 500.0, 1000.0, 10000.0, 100000.0, 1000000.0],
    )
    def test_accounting_plan_scales_across_account_sizes(live_client, equity):
        """No NaN/Inf/negative numbers for $10 .. $1M+ accounts."""
        body = _accounting_plan(live_client, equity)
        assert body["available"] is True
        plan = body["plan"]
        assert plan is not None
        for key, val in plan.items():
            if key in (
                "note",
                "entry",
                "stop_loss",
                "sl_distance",
                "lot_size",
                "lot_step",
                "min_lot",
                "max_lot",
                "margin_required",
                "exposure_pct",
            ):
                if val is not None and isinstance(val, (int, float)):
                    import math
    
                    assert math.isfinite(val), f"{key}={val} not finite at equity={equity}"
                    assert val >= 0, f"{key}={val} negative at equity={equity}"
>       as (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-023.xml`)
- **fast_unit-023** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[1000000.0]` — KeyError: 'risk_usd' live_client = <starlette.testclient.TestClient object at 0x7efcde03e610>
equity = 1000000.0

    @pytest.mark.parametrize(
        "equity",
        [10.0, 25.0, 50.0, 100.0, 500.0, 1000.0, 10000.0, 100000.0, 1000000.0],
    )
    def test_accounting_plan_scales_across_account_sizes(live_client, equity):
        """No NaN/Inf/negative numbers for $10 .. $1M+ accounts."""
        body = _accounting_plan(live_client, equity)
        assert body["available"] is True
        plan = body["plan"]
        assert plan is not None
        for key, val in plan.items():
            if key in (
                "note",
                "entry",
                "stop_loss",
                "sl_distance",
                "lot_size",
                "lot_step",
                "min_lot",
                "max_lot",
                "margin_required",
                "exposure_pct",
            ):
                if val is not None and isinstance(val, (int, float)):
                    import math
    
                    assert math.isfinite(val), f"{key}={val} not finite at equity={equity}"
                    assert val >= 0, f"{key}={val} negative at equity={equity}"
>       a (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-023.xml`)
- **fast_unit-023** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[25.0]` — KeyError: 'risk_usd' live_client = <starlette.testclient.TestClient object at 0x7efcde03e610>
equity = 25.0

    @pytest.mark.parametrize(
        "equity",
        [10.0, 25.0, 50.0, 100.0, 500.0, 1000.0, 10000.0, 100000.0, 1000000.0],
    )
    def test_accounting_plan_scales_across_account_sizes(live_client, equity):
        """No NaN/Inf/negative numbers for $10 .. $1M+ accounts."""
        body = _accounting_plan(live_client, equity)
        assert body["available"] is True
        plan = body["plan"]
        assert plan is not None
        for key, val in plan.items():
            if key in (
                "note",
                "entry",
                "stop_loss",
                "sl_distance",
                "lot_size",
                "lot_step",
                "min_lot",
                "max_lot",
                "margin_required",
                "exposure_pct",
            ):
                if val is not None and isinstance(val, (int, float)):
                    import math
    
                    assert math.isfinite(val), f"{key}={val} not finite at equity={equity}"
                    assert val >= 0, f"{key}={val} negative at equity={equity}"
>       assert (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-023.xml`)
- **fast_unit-023** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[50.0]` — KeyError: 'risk_usd' live_client = <starlette.testclient.TestClient object at 0x7efcde03e610>
equity = 50.0

    @pytest.mark.parametrize(
        "equity",
        [10.0, 25.0, 50.0, 100.0, 500.0, 1000.0, 10000.0, 100000.0, 1000000.0],
    )
    def test_accounting_plan_scales_across_account_sizes(live_client, equity):
        """No NaN/Inf/negative numbers for $10 .. $1M+ accounts."""
        body = _accounting_plan(live_client, equity)
        assert body["available"] is True
        plan = body["plan"]
        assert plan is not None
        for key, val in plan.items():
            if key in (
                "note",
                "entry",
                "stop_loss",
                "sl_distance",
                "lot_size",
                "lot_step",
                "min_lot",
                "max_lot",
                "margin_required",
                "exposure_pct",
            ):
                if val is not None and isinstance(val, (int, float)):
                    import math
    
                    assert math.isfinite(val), f"{key}={val} not finite at equity={equity}"
                    assert val >= 0, f"{key}={val} negative at equity={equity}"
>       assert (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-023.xml`)
- **fast_unit-023** `tests/unit/test_live_state_contract.py::test_accounting_plan_scales_across_account_sizes[500.0]` — KeyError: 'risk_usd' live_client = <starlette.testclient.TestClient object at 0x7efcde03e610>
equity = 500.0

    @pytest.mark.parametrize(
        "equity",
        [10.0, 25.0, 50.0, 100.0, 500.0, 1000.0, 10000.0, 100000.0, 1000000.0],
    )
    def test_accounting_plan_scales_across_account_sizes(live_client, equity):
        """No NaN/Inf/negative numbers for $10 .. $1M+ accounts."""
        body = _accounting_plan(live_client, equity)
        assert body["available"] is True
        plan = body["plan"]
        assert plan is not None
        for key, val in plan.items():
            if key in (
                "note",
                "entry",
                "stop_loss",
                "sl_distance",
                "lot_size",
                "lot_step",
                "min_lot",
                "max_lot",
                "margin_required",
                "exposure_pct",
            ):
                if val is not None and isinstance(val, (int, float)):
                    import math
    
                    assert math.isfinite(val), f"{key}={val} not finite at equity={equity}"
                    assert val >= 0, f"{key}={val} negative at equity={equity}"
>       asser (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-023.xml`)
- **fast_unit-024** `tests/unit/test_missing_outcome_backfill_bug174.py::test_dry_run_writes_nothing` — RuntimeError: SQLite repository has no _connect_sqlite seam — the repository owns the sqlite3 surface; a domain module opening sqlite3 directly is the Phase 32 portability violation this module exists not to be sweep_db = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-024/test_dry_run_writes_nothing0/audit.db')

    def test_dry_run_writes_nothing(sweep_db):
        ledger = _FakeLedger(existing_keys=set())
        sweep = HistoricalOutcomeRecoverySweep(ledger=ledger)
        sweep.repo = _FakeRepo(sweep_db)
    
>       result = sweep.run(dry_run=True)
                 ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_missing_outcome_backfill_bug174.py:159: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <nexus_scalp.experience.outcome_recovery_sweep.HistoricalOutcomeRecoverySweep object at 0x7fbd18a32790>
dry_run = True

    def run(self, dry_run: bool = False) -> RecoverySweepResult:
        result = RecoverySweepResult()
>       decisions = self._missing_outcome_decisions()
                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

src/nexus_scalp/experience/outcome_recovery_sweep.py:317: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-024.xml`)
- **fast_unit-024** `tests/unit/test_missing_outcome_backfill_bug174.py::test_gate_rejection_orphan_gets_not_dispatched_outcome` — RuntimeError: SQLite repository has no _connect_sqlite seam — the repository owns the sqlite3 surface; a domain module opening sqlite3 directly is the Phase 32 portability violation this module exists not to be sweep_db = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-024/test_gate_rejection_orphan_get0/audit.db')

    def test_gate_rejection_orphan_gets_not_dispatched_outcome(sweep_db):
        """An orphan with a gate-rejection signal row is POSITIVE pre-dispatch
        evidence -> backfilled as NOT_DISPATCHED (not skipped as unknown)."""
        ledger = _FakeLedger(existing_keys=set())
        sweep = HistoricalOutcomeRecoverySweep(ledger=ledger)
        sweep.repo = _FakeRepo(sweep_db)
    
>       result = sweep.run(dry_run=False)
                 ^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_missing_outcome_backfill_bug174.py:129: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <nexus_scalp.experience.outcome_recovery_sweep.HistoricalOutcomeRecoverySweep object at 0x7fbd19c59990>
dry_run = False

    def run(self, dry_run: bool = False) -> RecoverySweepResult:
        result = RecoverySweepResult()
>       decisions = self._m (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-024.xml`)
- **fast_unit-024** `tests/unit/test_missing_outcome_backfill_bug174.py::test_recovery_sweep_is_idempotent` — RuntimeError: SQLite repository has no _connect_sqlite seam — the repository owns the sqlite3 surface; a domain module opening sqlite3 directly is the Phase 32 portability violation this module exists not to be sweep_db = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-024/test_recovery_sweep_is_idempot0/audit.db')

    def test_recovery_sweep_is_idempotent(sweep_db):
        """Re-running the sweep must not duplicate outcomes (UNIQUE key contract)."""
        ledger = _FakeLedger(existing_keys=set())
        sweep = HistoricalOutcomeRecoverySweep(ledger=ledger)
        sweep.repo = _FakeRepo(sweep_db)
    
>       sweep.run(dry_run=False)

tests/unit/test_missing_outcome_backfill_bug174.py:144: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <nexus_scalp.experience.outcome_recovery_sweep.HistoricalOutcomeRecoverySweep object at 0x7fbd18bb0350>
dry_run = False

    def run(self, dry_run: bool = False) -> RecoverySweepResult:
        result = RecoverySweepResult()
>       decisions = self._missing_outcome_decisions()
                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

src/nexus_scalp/experience/outcome_recovery_sweep.py:317: 
_  (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-024.xml`)
- **fast_unit-024** `tests/unit/test_ml_qa_004_determinism_remediation.py::TestClockHelperIsNotAFlakySource::test_chain_clock_source_uses_no_wall_clock` — assert 6 == 2
 +  where 6 = <built-in method count of str object at 0x56544f5d6770>('process_time')
[+1 more line; full report in element text] self = <tests.unit.test_ml_qa_004_determinism_remediation.TestClockHelperIsNotAFlakySource object at 0x7fbe1927c1d0>

    def test_chain_clock_source_uses_no_wall_clock(self):
        helper = _REPO_ROOT / "tests/e2e/chain_clock.py"
        src = helper.read_text(encoding="utf-8")
        code = re.sub(r"#.*$", "", src, flags=re.M)
        code = re.sub(r'""".*?"""', "", code, flags=re.S)
        code = re.sub(r"'''.*?'''", "", code, flags=re.S)
        assert "monotonic" not in code, "instrumentation clock must not read a wall clock"
        assert "perf_counter" not in code, "instrumentation clock must not read a wall clock"
        # the only permitted real clock is process_time inside the budget ctx
>       assert code.count("process_time") == 2  # enter + exit
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       assert 6 == 2
E        +  where 6 = <built-in method count of str object at 0x56544f5d6770>('process_time')
E        +    where <built-in method count of str object at 0x56544f5d6770> = '\n\nfrom __future__ import annotations (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-024.xml`)
- **fast_unit-025** `tests/unit/test_ml_qa_007_parity_latency_determinism.py::TestLoadIndependentInvariantsStayHard::test_round_trip_bound_is_asserted_on_cpu_time` — AssertionError: loopback round-trip bound must be asserted on the CPU-time budget
assert None
[+2 more lines; full report in element text] self = <tests.unit.test_ml_qa_007_parity_latency_determinism.TestLoadIndependentInvariantsStayHard object at 0x7f0f61031350>

    def test_round_trip_bound_is_asserted_on_cpu_time(self):
        body = _extract_test_body(_module_text(), "test_round_trip_through_local_bridge_is_bounded")
        assert body is not None
>       assert re.search(r"consumed_ms\s*<\s*500\.0", body), (
            "loopback round-trip bound must be asserted on the CPU-time budget"
        )
E       AssertionError: loopback round-trip bound must be asserted on the CPU-time budget
E       assert None
E        +  where None = <function search at 0x7f0f695df920>('consumed_ms\\s*<\\s*500\\.0', 'def test_round_trip_through_local_bridge_is_bounded(gateway):\n    """A loopback RPC round-trip completes well inside the adapter\'s 3s timeout."""\n    adapter, _ = gateway\n    adapter.connect()\n    # Warm up loopback socket before timing loop\n    adapter.get_last_tick(SYMBOL)\n\n    with budget_cpu_ms(limit_ms=1000.0) as sw:\n        for _ in range(100):\n            adapter.ge (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-025.xml`)
- **fast_unit-025** `tests/unit/test_ml_qa_019_parity_coverage_cpu_budget.py::test_no_ml_qa_target_production_file_changed` — AssertionError: ML-QA-019 target production files changed: ['src/nexus_scalp/model_generation/models.py']
assert not ['src/nexus_scalp/model_generation/models.py'] def test_no_ml_qa_target_production_file_changed() -> None:
        """The ML-QA battery may not modify the production builder it audits.
    
        This test is scoped to the ML-QA-019 target module. Repository CI
        infrastructure and unrelated runtime fixes are legitimate production
        changes in other PRs and must not make this ML-specific contract fail.
        """
        # NOTE: working-tree diff, not `origin/main..HEAD` — the analysed module
        # and the battery are unstaged edits on a branch that sits at origin/main's
        # own sha (the worktree was created from it), so a revision range is empty
        # here. `git diff` (working tree vs HEAD) sees the real changes.
        proc = subprocess.run(
            ["git", "diff", "--name-only", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
            cwd=str(_BATTERY_DIR.parents[1]),
        )
        changed = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        forbidden = [
            p
   (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-025.xml`)
- **ml_torch-011** `tests/unit/test_model_artifact_contract_bug141.py::TestDeclaredContractDim::test_141_01_declared_from_meta_70d` — AssertionError: assert None == 70
 +  where None = <function LiveEngine._declared_contract_dim_for_path at 0x7f1276dfb2e0>(None, ((PosixPath('/var/tmp/dar-quant-local/artifacts/models/scalp/XAUUSD') / '70d_liquidity') / 'model.pt'))
 +    where <function LiveEngine._declared_contract_dim_for_path at 0x7f1276dfb2e0> = LiveEngine._declared_contract_dim_for_path self = <tests.unit.test_model_artifact_contract_bug141.TestDeclaredContractDim object at 0x7f1276e00610>

    def test_141_01_declared_from_meta_70d(self) -> None:
>       assert (
            LiveEngine._declared_contract_dim_for_path(None, ART / "70d_liquidity" / "model.pt")
            == 70
        )
E       AssertionError: assert None == 70
E        +  where None = <function LiveEngine._declared_contract_dim_for_path at 0x7f1276dfb2e0>(None, ((PosixPath('/var/tmp/dar-quant-local/artifacts/models/scalp/XAUUSD') / '70d_liquidity') / 'model.pt'))
E        +    where <function LiveEngine._declared_contract_dim_for_path at 0x7f1276dfb2e0> = LiveEngine._declared_contract_dim_for_path

tests/unit/test_model_artifact_contract_bug141.py:77: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-011.xml`)
- **ml_torch-011** `tests/unit/test_model_artifact_contract_bug141.py::TestDeclaredContractDim::test_141_02_declared_from_meta_50d` — AssertionError: assert None == 50
 +  where None = <function LiveEngine._declared_contract_dim_for_path at 0x7f1276dfb2e0>(None, ((PosixPath('/var/tmp/dar-quant-local/artifacts/models/scalp/XAUUSD') / 'v1.0.0') / 'model.pt'))
 +    where <function LiveEngine._declared_contract_dim_for_path at 0x7f1276dfb2e0> = LiveEngine._declared_contract_dim_for_path self = <tests.unit.test_model_artifact_contract_bug141.TestDeclaredContractDim object at 0x7f1276e01610>

    def test_141_02_declared_from_meta_50d(self) -> None:
>       assert LiveEngine._declared_contract_dim_for_path(None, ART / "v1.0.0" / "model.pt") == 50
E       AssertionError: assert None == 50
E        +  where None = <function LiveEngine._declared_contract_dim_for_path at 0x7f1276dfb2e0>(None, ((PosixPath('/var/tmp/dar-quant-local/artifacts/models/scalp/XAUUSD') / 'v1.0.0') / 'model.pt'))
E        +    where <function LiveEngine._declared_contract_dim_for_path at 0x7f1276dfb2e0> = LiveEngine._declared_contract_dim_for_path

tests/unit/test_model_artifact_contract_bug141.py:83: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-011.xml`)
- **windows_mt5-003** `tests/unit/test_mt5_status_endpoint.py::TestMt5StatusEndpoint::test_live_configured_but_mt5_disconnected` — failed on setup with "RuntimeError: GATEWAY SECRETS REQUIRED: set NSE_GATEWAY_API_KEY and NSE_GATEWAY_SECRET (env or secure secret store), or pass them explicitly. Client-side defaults are refused without the explicit NSE_GATEWAY_ALLOW_DEFAULTS=1 demo opt-in (mirrors gateway/server._expected_keys, audit B2)." tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/windows_mt5-003/test_live_configured_but_mt5_d0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7f95e261bb10>

    @pytest.fixture()
    def offline_engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setenv("NSE_WEB_AUTH_TOKEN", "paper-engine-test-token")
        cfg = _make_config(tmp_path, mode="LIVE")
        adapter = _FakeShadowAdapter(symbol="XAUUSD", initial_balance=10000.0)
>       engine = LiveEngine(config=cfg, adapter=adapter, force_fresh_model=True)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_mt5_status_endpoint.py:107: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <nexus_scalp.application.live_engine.LiveEngine object at 0x7f95e2f4eb10>
config = AppConfig(execution=Execut (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-003.xml`)
- **windows_mt5-003** `tests/unit/test_mt5_status_endpoint.py::TestMt5StatusEndpoint::test_mt5_disconnect_surfaces_in_live_state` — failed on setup with "RuntimeError: GATEWAY SECRETS REQUIRED: set NSE_GATEWAY_API_KEY and NSE_GATEWAY_SECRET (env or secure secret store), or pass them explicitly. Client-side defaults are refused without the explicit NSE_GATEWAY_ALLOW_DEFAULTS=1 demo opt-in (mirrors gateway/server._expected_keys, audit B2)." tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/windows_mt5-003/test_mt5_disconnect_surfaces_i0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7f95e0f61d10>

    @pytest.fixture()
    def offline_engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setenv("NSE_WEB_AUTH_TOKEN", "paper-engine-test-token")
        cfg = _make_config(tmp_path, mode="LIVE")
        adapter = _FakeShadowAdapter(symbol="XAUUSD", initial_balance=10000.0)
>       engine = LiveEngine(config=cfg, adapter=adapter, force_fresh_model=True)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_mt5_status_endpoint.py:107: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <nexus_scalp.application.live_engine.LiveEngine object at 0x7f95e9d9ed10>
config = AppConfig(execution=Execut (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-003.xml`)
- **windows_mt5-004** `tests/unit/test_mt5_tick_boundary_bug188.py::test_epoch_seconds_input_window_normalized` — KeyError: 'call' harness = <tests.unit.test_mt5_tick_boundary_bug188._Harness object at 0x7fd3632a7a50>

    def test_epoch_seconds_input_window_normalized(harness: _Harness) -> None:
        rows = [_raw_tick_row(1_000_000)]
        harness.set_range_result(rows)
        start = datetime(2026, 9, 1, 18, 0, tzinfo=UTC)
        start_epoch = start.timestamp()  # float epoch seconds
        end_epoch = (start + timedelta(minutes=5)).timestamp()
        harness.adapter.get_tick_history("XAUUSD", count=100, from_utc=start_epoch, to_utc=end_epoch)
>       call = harness.captured["call"]
               ^^^^^^^^^^^^^^^^^^^^^^^^
E       KeyError: 'call'

tests/unit/test_mt5_tick_boundary_bug188.py:135: KeyError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-004.xml`)
- **windows_mt5-004** `tests/unit/test_mt5_tick_boundary_bug188.py::test_input_window_shifted_by_broker_offset` — KeyError: 'call' harness = <tests.unit.test_mt5_tick_boundary_bug188._Harness object at 0x7fd3632a6290>

    def test_input_window_shifted_by_broker_offset(harness: _Harness) -> None:
        rows = [_raw_tick_row(1_000_000)]
        harness.set_range_result(rows)
        start = datetime(2026, 9, 1, 18, 0, tzinfo=UTC)
        end = start + timedelta(minutes=5)
        harness.adapter.get_tick_history("XAUUSD", count=100, from_utc=start, to_utc=end)
>       call = harness.captured["call"]
               ^^^^^^^^^^^^^^^^^^^^^^^^
E       KeyError: 'call'

tests/unit/test_mt5_tick_boundary_bug188.py:111: KeyError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-004.xml`)
- **windows_mt5-004** `tests/unit/test_mt5_tick_boundary_bug188.py::test_naive_datetime_treated_as_utc_then_shifted` — KeyError: 'call' harness = <tests.unit.test_mt5_tick_boundary_bug188._Harness object at 0x7fd363314410>

    def test_naive_datetime_treated_as_utc_then_shifted(harness: _Harness) -> None:
        rows = [_raw_tick_row(1_000_000)]
        harness.set_range_result(rows)
        naive = datetime(2026, 9, 1, 18, 0)  # naive -> UTC per normalize_utc
        end = naive + timedelta(minutes=5)
        harness.adapter.get_tick_history("XAUUSD", count=100, from_utc=naive, to_utc=end)
>       call = harness.captured["call"]
               ^^^^^^^^^^^^^^^^^^^^^^^^
E       KeyError: 'call'

tests/unit/test_mt5_tick_boundary_bug188.py:123: KeyError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-004.xml`)
- **windows_mt5-004** `tests/unit/test_mt5_tick_boundary_bug188.py::test_shifted_boundary_cannot_invert` — KeyError: 'call' harness = <tests.unit.test_mt5_tick_boundary_bug188._Harness object at 0x7fd3632a5f90>

    def test_shifted_boundary_cannot_invert(harness: _Harness) -> None:
        # equal boundaries shift equally (to == from is a legal 1-sided window,
        # NOT an inversion); the adapter must call through, not drop the window.
        rows = [_raw_tick_row(1_000_000)]
        harness.set_range_result(rows)
        t = datetime(2026, 9, 1, 18, 0, tzinfo=UTC)
        result = harness.adapter.get_tick_history("XAUUSD", count=10, from_utc=t, to_utc=t)
>       call = harness.captured["call"]
               ^^^^^^^^^^^^^^^^^^^^^^^^
E       KeyError: 'call'

tests/unit/test_mt5_tick_boundary_bug188.py:147: KeyError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-004.xml`)
- **fast_unit-027** `tests/unit/test_node_runtime_role.py::test_js_tests_workflow_declares_buildless` — assert 'buildless' in 'name: js tests\n\n# frontend gate — both console habitats:\n#   * legacy web/ vanilla-js dashboard: syntax gate + tests/js/*.test.js\n#     (node, tiny window/document shim)\n#   * react control center (frontend/): npm ci + tsc -b + vite build +\n#     scripts/build/validate_frontend_dist.py — the production bundle this\n#     workflow\'s build validates is the artifact the release exe ships\n#     (eur-wave contract #11), so a broken build/asset set blocks merge.\n# ci.ym...
[+2 more lines; full report in element text] def test_js_tests_workflow_declares_buildless() -> None:
        """The CI JS workflow must document the buildless contract."""
        wf = REPO_ROOT / ".github" / "workflows" / "js-tests.yml"
        assert wf.exists()
        text = wf.read_text(encoding="utf-8")
>       assert "buildless" in text.lower()
E       assert 'buildless' in 'name: js tests\n\n# frontend gate — both console habitats:\n#   * legacy web/ vanilla-js dashboard: syntax gate + tests/js/*.test.js\n#     (node, tiny window/document shim)\n#   * react control center (frontend/): npm ci + tsc -b + vite build +\n#     scripts/build/validate_frontend_dist.py — the production  (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-027.xml`)
- **fast_unit-027** `tests/unit/test_node_runtime_role.py::test_node_not_referenced_by_engine_runtime` — AssertionError: engine runtime must not depend on Node tooling:
  invitations.py: vite
  server.py: vite
assert not ['invitations.py: vite', 'server.py: vite'] def test_node_not_referenced_by_engine_runtime() -> None:
        """No Python source may spawn node/npm/npx/vite as a runtime subprocess."""
    
        hits: list[str] = []
        for py in (REPO_ROOT / "src").rglob("*.py"):
            text = py.read_text(encoding="utf-8", errors="replace")
            low = text.lower()
            for token in ("node.exe", "npx ", "npm run", "vite", "webpack", "esbuild"):
                if token in low:
                    # ignore incidental words (e.g. 'nodes' contains 'node' -> skip)
                    if token == "node.exe" or token in (
                        "npx ",
                        "npm run",
                        "vite",
                        "webpack",
                        "esbuild",
                    ):
                        hits.append(f"{py.name}: {token}")
>       assert not hits, "engine runtime must not depend on Node tooling:\n" + "\n".join(hits)
E       AssertionError: engine runtime must not depend on Node tooling:
E         invitations.py: vite
 (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-027.xml`)
- **fast_unit-027** `tests/unit/test_obs_trace_chain.py::test_market_dispatch_banner_gated_on_ticket` — AssertionError: ticket>0 verification missing on market dispatch
assert -1 != -1 def test_market_dispatch_banner_gated_on_ticket():
        src = open("src/nexus_scalp/execution/lifecycle/dispatch.py", encoding="utf-8").read()
        idx = src.find("ticket = int(")
        assert idx != -1
        window = src[idx : idx + 900]
        # search the f-string banner (not the OBS-TRACE comment mentioning it)
        banner = window.find('f"*** REAL ORDER/EXECUTION EXECUTED')
        ticket_if = window.find("if ticket > 0:")
>       assert ticket_if != -1, "ticket>0 verification missing on market dispatch"
E       AssertionError: ticket>0 verification missing on market dispatch
E       assert -1 != -1

tests/unit/test_obs_trace_chain.py:255: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-027.xml`)
- **ml_torch-015** `tests/unit/test_official_model_contract.py::test_actual_runtime_loader_accepts_test_trained_fixture` — nexus_scalp.model_provisioning.official.OfficialBundleError: RUNTIME_UNSUPPORTED: current Python/PyTorch/platform not in tested consumer constraints tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/ml_torch-015/test_actual_runtime_loader_acc0')
signing_key = <nacl.signing.SigningKey object at 0x7fd2e64a1cd0>

    def test_actual_runtime_loader_accepts_test_trained_fixture(tmp_path, signing_key):
        """Tiny synthetic classifier is test-only; never an official release artifact."""
        import torch
    
        from nexus_scalp.models.scalp_net import ScalpNet
    
        m = stage_tensors(tmp_path, signing_key)
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(42)
            model = ScalpNet(**m["architecture_parameters"])
            optimizer = torch.optim.Adam(model.parameters(), lr=0.01)
            generator = torch.Generator().manual_seed(901)
            x = torch.randn(96, DIMENSION, generator=generator)
            y = torch.where(x.mean(dim=1) > 0, 1, 2)
            for _ in range(24):
                optimizer.zero_grad()
                loss = torch.nn.functional.cross_entropy(model(x, return_logits=True), y)
               (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-015.xml`)
- **ml_torch-015** `tests/unit/test_official_model_contract.py::test_behavioral_gate_rejects_other_random_seed` — AssertionError: Regex pattern did not match.
  Expected regex: 'behavioral gate'
  Actual message: 'RUNTIME_UNSUPPORTED: current Python/PyTorch/platform not in tested consumer constraints' tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/ml_torch-015/test_behavioral_gate_rejects_o0')
signing_key = <nacl.signing.SigningKey object at 0x7fd2e64a0c50>

    def test_behavioral_gate_rejects_other_random_seed(tmp_path, signing_key):
        stage_tensors(tmp_path, signing_key, seed=19)
>       with pytest.raises(off.OfficialBundleError, match="behavioral gate"):
E       AssertionError: Regex pattern did not match.
E         Expected regex: 'behavioral gate'
E         Actual message: 'RUNTIME_UNSUPPORTED: current Python/PyTorch/platform not in tested consumer constraints'

tests/unit/test_official_model_contract.py:381: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-015.xml`)
- **ml_torch-015** `tests/unit/test_official_model_contract.py::test_staging_runtime_rejects_incompatible_artifacts[fresh]` — AssertionError: Regex pattern did not match.
  Expected regex: 'ARTIFACT_INTEGRITY_FAILED'
  Actual message: 'RUNTIME_UNSUPPORTED: current Python/PyTorch/platform not in tested consumer constraints' tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/ml_torch-015/test_staging_runtime_rejects_i3')
signing_key = <nacl.signing.SigningKey object at 0x7fd2e648c7d0>
change = 'fresh'

    @pytest.mark.parametrize("change", ["metadata", "scaler", "tensor", "fresh"])
    def test_staging_runtime_rejects_incompatible_artifacts(tmp_path, signing_key, change):
        import numpy as np
        import torch
    
        m = stage_tensors(tmp_path, signing_key)
        if change == "metadata":
            meta_path = tmp_path / "model.meta.json"
            meta = json.loads(meta_path.read_text())
            meta["class_labels"] = ["BUY", "SELL", "NO_TRADE"]
            meta_path.write_text(json.dumps(meta))
        elif change == "scaler":
            np.savez(tmp_path / "model.scaler.npz", mean=np.zeros(DIMENSION), std=np.zeros(DIMENSION))
        elif change == "tensor":
            weights = torch.load(tmp_path / "model.pt", weights_only=True)
            weights.pop("classifier.wei (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-015.xml`)
- **ml_torch-015** `tests/unit/test_official_model_contract.py::test_staging_runtime_rejects_incompatible_artifacts[metadata]` — AssertionError: Regex pattern did not match.
  Expected regex: 'ARTIFACT_INTEGRITY_FAILED'
  Actual message: 'RUNTIME_UNSUPPORTED: current Python/PyTorch/platform not in tested consumer constraints' tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/ml_torch-015/test_staging_runtime_rejects_i0')
signing_key = <nacl.signing.SigningKey object at 0x7fd2e6613a10>
change = 'metadata'

    @pytest.mark.parametrize("change", ["metadata", "scaler", "tensor", "fresh"])
    def test_staging_runtime_rejects_incompatible_artifacts(tmp_path, signing_key, change):
        import numpy as np
        import torch
    
        m = stage_tensors(tmp_path, signing_key)
        if change == "metadata":
            meta_path = tmp_path / "model.meta.json"
            meta = json.loads(meta_path.read_text())
            meta["class_labels"] = ["BUY", "SELL", "NO_TRADE"]
            meta_path.write_text(json.dumps(meta))
        elif change == "scaler":
            np.savez(tmp_path / "model.scaler.npz", mean=np.zeros(DIMENSION), std=np.zeros(DIMENSION))
        elif change == "tensor":
            weights = torch.load(tmp_path / "model.pt", weights_only=True)
            weights.pop("classifier. (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-015.xml`)
- **ml_torch-015** `tests/unit/test_official_model_contract.py::test_staging_runtime_rejects_incompatible_artifacts[scaler]` — AssertionError: Regex pattern did not match.
  Expected regex: 'ARTIFACT_INTEGRITY_FAILED'
  Actual message: 'RUNTIME_UNSUPPORTED: current Python/PyTorch/platform not in tested consumer constraints' tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/ml_torch-015/test_staging_runtime_rejects_i1')
signing_key = <nacl.signing.SigningKey object at 0x7fd2e65d9e50>
change = 'scaler'

    @pytest.mark.parametrize("change", ["metadata", "scaler", "tensor", "fresh"])
    def test_staging_runtime_rejects_incompatible_artifacts(tmp_path, signing_key, change):
        import numpy as np
        import torch
    
        m = stage_tensors(tmp_path, signing_key)
        if change == "metadata":
            meta_path = tmp_path / "model.meta.json"
            meta = json.loads(meta_path.read_text())
            meta["class_labels"] = ["BUY", "SELL", "NO_TRADE"]
            meta_path.write_text(json.dumps(meta))
        elif change == "scaler":
            np.savez(tmp_path / "model.scaler.npz", mean=np.zeros(DIMENSION), std=np.zeros(DIMENSION))
        elif change == "tensor":
            weights = torch.load(tmp_path / "model.pt", weights_only=True)
            weights.pop("classifier.we (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-015.xml`)
- **ml_torch-015** `tests/unit/test_official_model_contract.py::test_staging_runtime_rejects_incompatible_artifacts[tensor]` — AssertionError: Regex pattern did not match.
  Expected regex: 'ARTIFACT_INTEGRITY_FAILED'
  Actual message: 'RUNTIME_UNSUPPORTED: current Python/PyTorch/platform not in tested consumer constraints' tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/ml_torch-015/test_staging_runtime_rejects_i2')
signing_key = <nacl.signing.SigningKey object at 0x7fd2e6612650>
change = 'tensor'

    @pytest.mark.parametrize("change", ["metadata", "scaler", "tensor", "fresh"])
    def test_staging_runtime_rejects_incompatible_artifacts(tmp_path, signing_key, change):
        import numpy as np
        import torch
    
        m = stage_tensors(tmp_path, signing_key)
        if change == "metadata":
            meta_path = tmp_path / "model.meta.json"
            meta = json.loads(meta_path.read_text())
            meta["class_labels"] = ["BUY", "SELL", "NO_TRADE"]
            meta_path.write_text(json.dumps(meta))
        elif change == "scaler":
            np.savez(tmp_path / "model.scaler.npz", mean=np.zeros(DIMENSION), std=np.zeros(DIMENSION))
        elif change == "tensor":
            weights = torch.load(tmp_path / "model.pt", weights_only=True)
            weights.pop("classifier.we (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-015.xml`)
- **ml_torch-016** `tests/unit/test_official_model_publication.py::test_workflow_exists_pins_actions_and_guards_untrusted_input` — assert '5fda3b95a4ea91299a34e894583c3862153e4b97' in 'name: Official model publication\n\n# Model releases are SEPARATE from application releases: this workflow only\n# runs on explicit owner dispatch from main (never on tags), publishes\n# `model-<version>` releases tagged with --latest=false (never `v*`), and\n# only then updates the `official-model-stable` channel manifest.\non:\n  workflow_dispatch:\n    inputs:\n      version:\n        description: "Model version X.Y.Z (no v prefix; must ma...
[truncated; full report in element text] def test_workflow_exists_pins_actions_and_guards_untrusted_input():
        path = ROOT / ".github/workflows/official-model.yml"
        assert path.exists()
        import yaml
    
        def _load(text):
            class StrictLoader(yaml.SafeLoader):
                pass
    
            def construct(loader, node):
                return str(node.value)
    
            StrictLoader.add_constructor("tag:yaml.org,2002:bool", construct)
            StrictLoader.add_constructor("tag:yaml.org,2002:int", construct)
            wf = yaml.load(text, Loader=StrictLoader)
            wf["on"] = wf.get("on", wf.get(True))
            return wf
    
  (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-016.xml`)
- **fast_unit-028** `tests/unit/test_packaged_db_and_mode_bug146_149.py::test_engine_mode_override_beats_persisted_settings` — nexus_scalp.model_lifecycle.load_integrity.ArtifactIntegrityError: LOAD_REJECTED: artifact missing or empty (model.pt) tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-028/test_engine_mode_override_beat0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7f96668a94d0>

    def test_engine_mode_override_beats_persisted_settings(tmp_path, monkeypatch) -> None:
        """BUG-148: LiveEngine(mode_override=PAPER) ignores a persisted LIVE value
        in the settings DB (explicit operator authority at boot)."""
        import os
    
        from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter
        from nexus_scalp.configuration.config import AppConfig
        from nexus_scalp.domain.enums import ExecutionMode
        from nexus_scalp.settings.service import SettingsDatabase, SettingsService
    
        # Isolate the settings DB for this test.
        db_path = tmp_path / "databases" / "app_settings.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)
        monkeypatch.setenv("NEXUS_SETTINGS_DB", str(db_path))
    
        svc = SettingsService(db=SettingsDatabase(db_path))
        svc.db.set("execution.mode", "LIVE", value_t (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-028.xml`)
- **fast_unit-028** `tests/unit/test_packaged_db_and_mode_bug146_149.py::test_set_execution_mode_hot_swaps_adapter_to_paper` — nexus_scalp.model_lifecycle.load_integrity.ArtifactIntegrityError: LOAD_REJECTED: artifact missing or empty (model.pt) def test_set_execution_mode_hot_swaps_adapter_to_paper() -> None:
        """BUG-148: set_execution_mode records the override and swaps a real
        adapter to the simulation boundary in PAPER (order authority unchanged)."""
        from nexus_scalp.adapters.mt5.mt5_adapter import DirectMT5Adapter
        from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter
        from nexus_scalp.configuration.config import AppConfig
        from nexus_scalp.domain.enums import ExecutionMode
    
        LiveEngine = __import__(
            "nexus_scalp.application.live_engine", fromlist=["LiveEngine"]
        ).LiveEngine
    
        cfg = AppConfig()
        cfg.execution.mode = ExecutionMode.LIVE
        real = DirectMT5Adapter()
>       engine = LiveEngine(config=cfg, adapter=real, mode_override=ExecutionMode.LIVE)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_packaged_db_and_mode_bug146_149.py:131: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <nexus_scal (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-028.xml`)
- **fast_unit-028** `tests/unit/test_paper_parity.py::TestPaperParity::test_snapshot_measured_with_both_sides` — AssertionError: assert 'INSUFFICIENT_DATA' == 'MEASURED'
  
  - MEASURED
  + INSUFFICIENT_DATA self = <tests.unit.test_paper_parity.TestPaperParity object at 0x7f96887d2010>
audit_repo = <nexus_scalp.adapters.database.audit_repository.AuditRepository object at 0x7f96668a2190>

    def test_snapshot_measured_with_both_sides(self, audit_repo) -> None:
        adapter = _FakePaperAdapter(_ledger_rows())
        export_paper_ledger(adapter=adapter, audit=audit_repo)
        # seed one broker trade (canonical audit_broker_trades copy)
        with sqlite3.connect(audit_repo._db_path) as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO audit_broker_trades
                    (trade_id, position_id, symbol, direction, entry_time, exit_time,
                     entry_price, exit_price, volume, net_pnl, duration_sec, source)
                VALUES ('T1', 1, 'XAUUSD', 'BUY', ?, ?, 4400.0, 4402.0, 0.1, 20.0, 120.0,
                        'BROKER_DEALS')
                """,
                ("2026-09-07T10:00:00+00:00", "2026-09-07T10:02:00+00:00"),
            )
        snap = build_parity_snapshot(audit=audit_repo, lookback_days=7)
>       assert sn (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-028.xml`)
- **fast_unit-028** `tests/unit/test_paper_parity.py::TestPaperParity::test_stats_are_honest` — assert 0 == 2 self = <tests.unit.test_paper_parity.TestPaperParity object at 0x7f96887d1050>
audit_repo = <nexus_scalp.adapters.database.audit_repository.AuditRepository object at 0x7f9666093ad0>

    def test_stats_are_honest(self, audit_repo) -> None:
        adapter = _FakePaperAdapter(_ledger_rows())
        export_paper_ledger(adapter=adapter, audit=audit_repo)
        stats = audit_repo.paper_execution_stats(days=7)
>       assert stats["attempts"] == 2
E       assert 0 == 2

tests/unit/test_paper_parity.py:112: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-028.xml`)
- **database-003** `tests/unit/test_pg_bundled_packaging.py::test_psycopg_pool_importable_in_dev_env` — ModuleNotFoundError: No module named 'psycopg_pool' def test_psycopg_pool_importable_in_dev_env() -> None:
        """The dev venv the release build runs from must have the pool.
    
        ``build_release.ps1`` now asserts this before it spends an hour on a
        bundle; mirror that here so a dev environment without the postgres extra
        fails loudly at test time rather than at release time.
        """
        import psycopg
>       import psycopg_pool
E       ModuleNotFoundError: No module named 'psycopg_pool'

tests/unit/test_pg_bundled_packaging.py:389: ModuleNotFoundError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-003.xml`)
- **database-004** `tests/unit/test_pg_pool_config_reaches_pool.py::test_build_postgres_url_uses_the_persisted_row` — RuntimeError: PostgreSQL password not found in secret store under 'db.postgresql.password'. Set it via `nexus db postgres set-password`, the DATABASE MANAGEMENT UI, or NSE_DATABASE__PG_PASSWORD for an isolated CI cluster. _isolated_settings = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/database-004/test_build_postgres_url_uses_t0/app_settings.db')

    def test_build_postgres_url_uses_the_persisted_row(_isolated_settings: Path) -> None:
        """Sanity: the URL the pool is handed comes from the same resolved config."""
        _persist_pg_config(
            _isolated_settings,
            {
                "provider": "postgresql",
                "domain": DOMAIN,
                "host": "localhost",
                "port": 5432,
                "database": "nexus_does_not_exist",
                "username": "postgres",
                "password_secret": "db.postgresql.password",
                "command_timeout_sec": 0,
                "migrate_on_startup": True,
                "pooling_enabled": True,
                "connect_timeout_sec": 10,
            },
        )
        cfg = load_database_config(DOMAIN)
>       url = build_postgres_url(cfg)
              ^^^^^^^^^ (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-004.xml`)
- **database-004** `tests/unit/test_pg_query_logging.py::test_pool_failure_classification` — ModuleNotFoundError: No module named 'psycopg_pool' def test_pool_failure_classification() -> None:
        """Site (4): checkout timeout vs server-side vs a dead handle."""
        import psycopg
>       import psycopg_pool
E       ModuleNotFoundError: No module named 'psycopg_pool'

tests/unit/test_pg_query_logging.py:321: ModuleNotFoundError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-004.xml`)
- **database-004** `tests/unit/test_pg_query_logging.py::test_pool_failure_error_carries_stats` — ModuleNotFoundError: No module named 'psycopg_pool' monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7f2aa58cdf50>

    def test_pool_failure_error_carries_stats(monkeypatch: pytest.MonkeyPatch) -> None:
        rec = _Recorder()
        rec.install(monkeypatch)
>       import psycopg_pool
E       ModuleNotFoundError: No module named 'psycopg_pool'

tests/unit/test_pg_query_logging.py:345: ModuleNotFoundError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-004.xml`)
- **database-004** `tests/unit/test_pg_query_logging.py::test_pool_failure_guard_reraises_and_classifies` — ModuleNotFoundError: No module named 'psycopg_pool' monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7f2aa5866610>

    def test_pool_failure_guard_reraises_and_classifies(monkeypatch: pytest.MonkeyPatch) -> None:
        """Observability never changes the failure contract: the error propagates."""
        rec = _Recorder()
        rec.install(monkeypatch)
>       import psycopg_pool
E       ModuleNotFoundError: No module named 'psycopg_pool'

tests/unit/test_pg_query_logging.py:367: ModuleNotFoundError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-004.xml`)
- **fast_unit-030** `tests/unit/test_position_adviser_324d_regression.py::test_advisory_fails_closed_on_missing_feature_key` — failed on setup with "AssertionError: {'status': 'REJECTED', 'reason': 'weights file not found'}
assert 'REJECTED' == 'OK'
  
  - OK
  + REJECTED" artifact_dir = PosixPath('artifacts/position_adviser')

    @pytest.fixture
    def loaded_service(artifact_dir: Path) -> PositionAdviserService:
        pkg = _production_package(artifact_dir)
        svc = PositionAdviserService()
        out = svc.load(
            weights_path=str(pkg) + ".pt",
            scaler_path=str(pkg) + ".scaler.npz",
            model_id=PRODUCTION_MODEL_ID,
        )
>       assert out["status"] == "OK", out
E       AssertionError: {'status': 'REJECTED', 'reason': 'weights file not found'}
E       assert 'REJECTED' == 'OK'
E         
E         - OK
E         + REJECTED

tests/unit/test_position_adviser_324d_regression.py:181: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-030.xml`)
- **fast_unit-030** `tests/unit/test_position_adviser_324d_regression.py::test_advisory_fails_closed_on_stale_snapshot` — failed on setup with "AssertionError: {'status': 'REJECTED', 'reason': 'weights file not found'}
assert 'REJECTED' == 'OK'
  
  - OK
  + REJECTED" artifact_dir = PosixPath('artifacts/position_adviser')

    @pytest.fixture
    def loaded_service(artifact_dir: Path) -> PositionAdviserService:
        pkg = _production_package(artifact_dir)
        svc = PositionAdviserService()
        out = svc.load(
            weights_path=str(pkg) + ".pt",
            scaler_path=str(pkg) + ".scaler.npz",
            model_id=PRODUCTION_MODEL_ID,
        )
>       assert out["status"] == "OK", out
E       AssertionError: {'status': 'REJECTED', 'reason': 'weights file not found'}
E       assert 'REJECTED' == 'OK'
E         
E         - OK
E         + REJECTED

tests/unit/test_position_adviser_324d_regression.py:181: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-030.xml`)
- **fast_unit-030** `tests/unit/test_position_adviser_324d_regression.py::test_disabled_adviser_returns_none` — failed on setup with "AssertionError: {'status': 'REJECTED', 'reason': 'weights file not found'}
assert 'REJECTED' == 'OK'
  
  - OK
  + REJECTED" artifact_dir = PosixPath('artifacts/position_adviser')

    @pytest.fixture
    def loaded_service(artifact_dir: Path) -> PositionAdviserService:
        pkg = _production_package(artifact_dir)
        svc = PositionAdviserService()
        out = svc.load(
            weights_path=str(pkg) + ".pt",
            scaler_path=str(pkg) + ".scaler.npz",
            model_id=PRODUCTION_MODEL_ID,
        )
>       assert out["status"] == "OK", out
E       AssertionError: {'status': 'REJECTED', 'reason': 'weights file not found'}
E       assert 'REJECTED' == 'OK'
E         
E         - OK
E         + REJECTED

tests/unit/test_position_adviser_324d_regression.py:181: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-030.xml`)
- **fast_unit-030** `tests/unit/test_position_adviser_324d_regression.py::test_e2e_model_decision_reaches_hold_score` — failed on setup with "AssertionError: {'status': 'REJECTED', 'reason': 'weights file not found'}
assert 'REJECTED' == 'OK'
  
  - OK
  + REJECTED" artifact_dir = PosixPath('artifacts/position_adviser')

    @pytest.fixture
    def loaded_service(artifact_dir: Path) -> PositionAdviserService:
        pkg = _production_package(artifact_dir)
        svc = PositionAdviserService()
        out = svc.load(
            weights_path=str(pkg) + ".pt",
            scaler_path=str(pkg) + ".scaler.npz",
            model_id=PRODUCTION_MODEL_ID,
        )
>       assert out["status"] == "OK", out
E       AssertionError: {'status': 'REJECTED', 'reason': 'weights file not found'}
E       assert 'REJECTED' == 'OK'
E         
E         - OK
E         + REJECTED

tests/unit/test_position_adviser_324d_regression.py:181: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-030.xml`)
- **fast_unit-030** `tests/unit/test_position_adviser_324d_regression.py::test_keep_verdict_yields_zero_adjustment` — failed on setup with "AssertionError: {'status': 'REJECTED', 'reason': 'weights file not found'}
assert 'REJECTED' == 'OK'
  
  - OK
  + REJECTED" artifact_dir = PosixPath('artifacts/position_adviser')

    @pytest.fixture
    def loaded_service(artifact_dir: Path) -> PositionAdviserService:
        pkg = _production_package(artifact_dir)
        svc = PositionAdviserService()
        out = svc.load(
            weights_path=str(pkg) + ".pt",
            scaler_path=str(pkg) + ".scaler.npz",
            model_id=PRODUCTION_MODEL_ID,
        )
>       assert out["status"] == "OK", out
E       AssertionError: {'status': 'REJECTED', 'reason': 'weights file not found'}
E       assert 'REJECTED' == 'OK'
E         
E         - OK
E         + REJECTED

tests/unit/test_position_adviser_324d_regression.py:181: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-030.xml`)
- **fast_unit-030** `tests/unit/test_position_adviser_324d_regression.py::test_model_output_controls_advisory_action` — failed on setup with "AssertionError: {'status': 'REJECTED', 'reason': 'weights file not found'}
assert 'REJECTED' == 'OK'
  
  - OK
  + REJECTED" artifact_dir = PosixPath('artifacts/position_adviser')

    @pytest.fixture
    def loaded_service(artifact_dir: Path) -> PositionAdviserService:
        pkg = _production_package(artifact_dir)
        svc = PositionAdviserService()
        out = svc.load(
            weights_path=str(pkg) + ".pt",
            scaler_path=str(pkg) + ".scaler.npz",
            model_id=PRODUCTION_MODEL_ID,
        )
>       assert out["status"] == "OK", out
E       AssertionError: {'status': 'REJECTED', 'reason': 'weights file not found'}
E       assert 'REJECTED' == 'OK'
E         
E         - OK
E         + REJECTED

tests/unit/test_position_adviser_324d_regression.py:181: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-030.xml`)
- **fast_unit-030** `tests/unit/test_position_adviser_324d_regression.py::test_persisted_selection_round_trip_is_12d` — AssertionError: assert False
 +  where False = is_file()
 +    where is_file = PosixPath('artifacts/position_adviser/pos_adviser_1790954427.meta.json').is_file artifact_dir = PosixPath('artifacts/position_adviser')

    def test_persisted_selection_round_trip_is_12d(artifact_dir: Path) -> None:
        """A persisted adviser selection must round-trip to a 12D checkpoint.
    
        A restart rehydrates from ``application_settings``. This writes a 12D
        selection into the (test-isolated) settings DB, reads it back, and proves
        the reload path resolves a 12D manifest — so a 324D checkpoint persisted
        there would be caught at the contract, not served silently at runtime.
        """
        from nexus_scalp.position_adviser.settings_store import AdviserSettingsStore
        from nexus_scalp.settings.service import SettingsDatabase
    
        pkg = _production_package(artifact_dir)
        db = SettingsDatabase()
        store = AdviserSettingsStore(db)
    
        store.save_selection(
            model_id=PRODUCTION_MODEL_ID,
            weights_path=str(pkg) + ".pt",
            scaler_path=str(pkg) + ".scaler.npz",
        )
        reloaded = store.load()
 (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-030.xml`)
- **fast_unit-030** `tests/unit/test_position_adviser_324d_regression.py::test_production_checkpoint_is_12d` — FileNotFoundError: [Errno 2] No such file or directory: 'artifacts/position_adviser/pos_adviser_1790954427.meta.json' artifact_dir = PosixPath('artifacts/position_adviser')

    def test_production_checkpoint_is_12d(artifact_dir: Path) -> None:
        """The pinned production checkpoint, scaler and manifest are all 12D."""
        pkg = _production_package(artifact_dir)
>       manifest = json.loads(pkg.with_suffix(".meta.json").read_text(encoding="utf-8"))
                              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_position_adviser_324d_regression.py:190: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = PosixPath('artifacts/position_adviser/pos_adviser_1790954427.meta.json')
encoding = 'utf-8', errors = None

    def read_text(self, encoding=None, errors=None):
        """
        Open the file in text mode, read it, and close the file.
        """
        encoding = io.text_encoding(encoding)
>       with self.open(mode='r', encoding=encoding, errors=errors) as f:
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

/home/user/.local/share/uv/python/cpython-3.11.18-linux-x86_64-g (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-030.xml`)
- **fast_unit-030** `tests/unit/test_position_adviser_e2e.py::test_e2e_full_position_decision_chain` — AssertionError: assert 'REJECTED' == 'OK'
  
  - OK
  + REJECTED e2e_tmp = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-030/test_e2e_full_position_decisio0')

    def test_e2e_full_position_decision_chain(e2e_tmp: Path):
        """The one deterministic scenario the mission requires, traced hop by hop."""
        df = _gen_dataset()
        p = e2e_tmp / "e2e_position_ds.parquet"
        df.write_parquet(p)
    
        # 1. DATA + 2. SPLIT: chronological, purge excluded, no future column in
        # the feature vector (the leakage guard is the contract).
        assert assert_no_label_leakage(list(ADVISER_FEATURE_ORDER)) == []
        counts = df["split"].value_counts()
        by_split = dict(zip(counts["split"].to_list(), counts["count"].to_list(), strict=True))
        assert by_split["purge"] > 0, "purge band missing — split is not quarantine-aware"
        assert by_split["train"] >= 50 and by_split["val"] >= 10 and by_split["oos"] >= 20
    
        # 3/4/5. SCALER (train-only), MODEL, ARTIFACT — the trainer writes the
        # immutable package; training is deterministic for a fixed seed.
        res_a = train_position_adviser(p, epochs=6, seed=42, model_id=" (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-030.xml`)
- **fast_unit-030** `tests/unit/test_position_adviser_path_containment.py::TestContainedArtifactPath::test_absolute_outside_repo_yields_none` — AssertionError: assert PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-030/test_absolute_outside_repo_yie0/outside.pt') is None
 +  where PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-030/test_absolute_outside_repo_yie0/outside.pt') = <function _contained_artifact_path at 0x7f9f309a1f80>((PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-030/test_absolute_outside_repo_yie0') / 'outside.pt')) self = <tests.unit.test_position_adviser_path_containment.TestContainedArtifactPath object at 0x7f9f23df6950>
tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-030/test_absolute_outside_repo_yie0')

    def test_absolute_outside_repo_yields_none(self, tmp_path: Path) -> None:
        from nexus_scalp.position_adviser.service import _contained_artifact_path
    
>       assert _contained_artifact_path(tmp_path / "outside.pt") is None
E       AssertionError: assert PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-030/test_absolute_outside_repo_yie0/outside.pt') is None
E        +  where PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-030/test_absolute_outside_repo_yie0/outside.pt') = <function _contained_artifact_path at 0x7f9f30 (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-030.xml`)
- **fast_unit-030** `tests/unit/test_position_adviser_path_containment.py::TestContainedArtifactPath::test_symlink_payload_yields_none` — AssertionError: assert PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-030/test_symlink_payload_yields_no0/foreign_weights.pt') is None
 +  where PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-030/test_symlink_payload_yields_no0/foreign_weights.pt') = <function _contained_artifact_path at 0x7f9f309a1f80>(PosixPath('/var/tmp/dar-quant-local/artifacts/probe_link_contained.pt')) self = <tests.unit.test_position_adviser_path_containment.TestContainedArtifactPath object at 0x7f9f23df7390>
tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-030/test_symlink_payload_yields_no0')
repo_root = PosixPath('/var/tmp/dar-quant-local')

    def test_symlink_payload_yields_none(self, tmp_path: Path, repo_root: Path) -> None:
        from nexus_scalp.position_adviser.service import (
            _ADVISER_ROOT,
            _contained_artifact_path,
        )
    
        foreign = tmp_path / "foreign_weights.pt"
        foreign.write_bytes(b"stolen")
        link = _ADVISER_ROOT / "artifacts" / "probe_link_contained.pt"
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.exists() or link.is_symlink():
            link.unlink()
        try:
    (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-030.xml`)
- **fast_unit-030** `tests/unit/test_position_adviser_path_containment.py::TestSafeUnderRepo::test_symlink_payload_is_rejected` — Failed: DID NOT RAISE HTTPException self = <tests.unit.test_position_adviser_path_containment.TestSafeUnderRepo object at 0x7f9f23de3fd0>
tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-030/test_symlink_payload_is_reject0')
repo_root = PosixPath('/var/tmp/dar-quant-local')

    def test_symlink_payload_is_rejected(self, tmp_path: Path, repo_root: Path) -> None:
        from fastapi import HTTPException
    
        from nexus_scalp.web.position_adviser_routes import _safe_under_repo
    
        # A symlink INSIDE the repo whose target lives OUTSIDE it. The link
        # name looks in-repo; resolve() must follow it and reject.
        foreign = tmp_path / "foreign_weights.pt"
        foreign.write_bytes(b"stolen")
        link = repo_root / "artifacts" / "probe_link.pt"
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.exists() or link.is_symlink():
            link.unlink()
        try:
            os.symlink(foreign, link)
        except OSError as exc:
            # Windows refuses os.symlink without developer mode / privileges
            # (WinError 1314). Skip rather than silently pass: the probe could
            # not actually run. (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-030.xml`)
- **database-004** `tests/unit/test_postgres_failure_isolation.py::test_audit_repository_write_fails_loudly_without_sqlite_escape` — RuntimeError: AuditRepository configured for a non-SQLite provider, but no pooled write backend is available for the audit domain. Provision the domain via the database fabric (nexus db ...) before switching providers. trap_root = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/database-004/test_audit_repository_write_fa0/s21_trap')
clean_domain_registry = None
log_capture = [<LogRecord: nexus_scalp.adapters.audit_db, 40, /home/user/NexusTradingForexBot/.venv/lib/python3.11/site-packages/str...tgres]'", 'logger': 'nexus_scalp.adapters.audit_db', 'level': 'error', 'timestamp': '2026-12-14T16:10:35.795+03:30'}">]

    @pytest.mark.slow()
    def test_audit_repository_write_fails_loudly_without_sqlite_escape(
        trap_root: Path,
        clean_domain_registry: None,
        log_capture: list[logging.LogRecord],
    ) -> None:
        """A signal written while PostgreSQL is down must not reach SQLite.
    
        ``AuditRepository`` builds its write plane through ``provision_domain``,
        which replays the audit domain's 128 DDL statements — one pooled checkout
        each — against the configured DSN. Every checkout fails after the pool
        timeout, so construction is sl (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-004.xml`)
- **database-004** `tests/unit/test_postgres_failure_isolation.py::test_fabric_provisioning_reports_unreachable_provider` — Failed: provision_domain must surface the failure in the log, not raise: RuntimeError("PostgreSQL pooling requires psycopg_pool. Run: pip install 'nexus[postgres]'") @staticmethod
    def _require_psycopg_pool() -> Any:
        try:
>           import psycopg_pool
E           ModuleNotFoundError: No module named 'psycopg_pool'

src/nexus_scalp/database/fabric/pg_planes.py:363: ModuleNotFoundError

The above exception was the direct cause of the following exception:

clean_domain_registry = None, log_capture = []

    def test_fabric_provisioning_reports_unreachable_provider(
        clean_domain_registry: None,
        log_capture: list[logging.LogRecord],
    ) -> None:
        """``provision_domain`` must fail loudly, never create a SQLite substitute.
    
        Schema bootstrap happens on the pooled write backend; with the DSN dead
        each translated DDL statement fails at checkout. Provisioning records the
        per-statement errors and returns a backend that cannot write — never
        silently swaps in a SQLite file for the domain it was asked to provision.
    
        Uses the small ``ai_provider_decisions`` domain (4 statements) so the
        whole failure resol (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-004.xml`)
- **fast_unit-032** `tests/unit/test_provider_read_guard_observability_chg0067.py::TestProviderReadRouting::test_failed_route_degrades_observably` — nexus_scalp.adapters.database.audit_repository.RuntimeRiskStateReadError: runtime_risk_state read failed on the pooled provider (audit read route failed or no read plane registered for the audit domain) self = <tests.unit.test_provider_read_guard_observability_chg0067.TestProviderReadRouting object at 0x7f500d9f9110>
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7f4f515ccb90>

    def test_failed_route_degrades_observably(self, monkeypatch: pytest.MonkeyPatch) -> None:
        class _BrokenReadPlane(_FakeReadPlane):
            def query(self, sql: str, args: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
                raise RuntimeError("connection refused")
    
            def query_one(self, sql: str, args: tuple[Any, ...] = ()) -> dict[str, Any] | None:
                raise RuntimeError("connection refused")
    
            def scalar(self, sql: str, args: tuple[Any, ...] = ()) -> Any:
                raise RuntimeError("connection refused")
    
        plane = _BrokenReadPlane()
        _register_audit_read_plane(monkeypatch, plane)
        repo = _make_non_sqlite_repo()
>       assert repo.get_runtime_risk_state() is None
               ^^^^^^^^^^^^^^^^^^^^ (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-032.xml`)
- **fast_unit-033** `tests/unit/test_rejected_candidate_not_persisted.py::test_accepted_candidate_still_persists` — AssertionError: assert (PersistDecision(persist=False, reason='ZERO_IMPROVEMENT_BASELINE_KEPT', detail='early stopping restored the baseline unchanged; keeping baseline weights', metrics={'val_acc': 0.316, 'baseline_acc': 0.263, 'epochs_requested': 2}) is not None and False is True)
[+1 more line; full report in element text] tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-033/test_accepted_candidate_still_0')

    def test_accepted_candidate_still_persists(tmp_path):
        """verify_health=False (documented trainer-authoritative accept) must
        still write the checkpoint + scaler and attach persist=True."""
        trainer = WalkForwardTrainer(
            num_folds=3,
            epochs_per_fold=1,
            min_rows_per_train_split=10,
            min_rows_per_test_split=5,
            artifact_save_path=tmp_path / "wf_accept" / "model.pt",
        )
        base_model = ScalpNet(num_features=50, num_classes=4)
        returned = trainer.fine_tune_online(
            live_model=base_model,
            recent_df=_labeled_frame(100, seed=7),
            feature_cols=FEATURE_NAMES,
            epochs=2,
            learning_rate=1e-3,
            max_h (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-033.xml`)
- **security-001** `tests/unit/test_release_auth_gate.py::test_all_required_success_is_authorized` — assert (False) def test_all_required_success_is_authorized() -> None:
        ok, failures, missing = authorize(_all_success())
>       assert ok and not failures and not missing
E       assert (False)

tests/unit/test_release_auth_gate.py:54: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/security/security-001.xml`)
- **security-001** `tests/unit/test_release_auth_gate.py::test_completed_overwrites_pending` — assert False def test_completed_overwrites_pending() -> None:
        name = REQUIRED_MAIN_CI_CHECKS[0]
        runs = [_run(name, None, status="in_progress"), _run(name, "success")]
        ok, _, _ = authorize(
            runs
            + [
                _run(n, "success")
                for n in (*REQUIRED_MAIN_CI_CHECKS[1:], *REQUIRED_RELEASE_RUNTIME_CHECKS)
            ]
        )
>       assert ok
E       assert False

tests/unit/test_release_auth_gate.py:135: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/security/security-001.xml`)
- **security-001** `tests/unit/test_release_auth_gate.py::test_missing_check_blocks` — AssertionError: assert ['DB Fabric C... on this SHA'] == ['DB Fabric C... PostgreSQL)']
  
  Left contains one more item: 'Windows lane evidence (none of: Py Tests (windows-latest, hosted), Py Tests (windows-latest, self-hosted), MetaTrader 5 Native Windows IPC / MetaTrader 5 Native Windows IPC) — run tests-windows.yml on this SHA'
  
  Full diff: (-: missing in left side, +: extra in left side)
    [
        'DB Fabric Certification (SQLite ↔ PostgreSQL)',
[+3 more lines; full report in element text] def test_missing_check_blocks() -> None:
        runs = _all_success()[:-1]  # drop one required check
        ok, _, missing = authorize(runs)
        assert not ok
>       assert missing == [REQUIRED_RELEASE_RUNTIME_CHECKS[-1]]
E       AssertionError: assert ['DB Fabric C... on this SHA'] == ['DB Fabric C... PostgreSQL)']
E         
E         Left contains one more item: 'Windows lane evidence (none of: Py Tests (windows-latest, hosted), Py Tests (windows-latest, self-hosted), MetaTrader 5 Native Windows IPC / MetaTrader 5 Native Windows IPC) — run tests-windows.yml on this SHA'
E         
E         Full diff: (-: missing in left side, +: extra in left side)
E           [
E          (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/security/security-001.xml`)
- **security-001** `tests/unit/test_release_auth_gate.py::test_release_blocked_without_runtime_certification` — AssertionError: assert ['DB Fabric C... on this SHA'] == ['DB Fabric C...rall Verdict']
  
  Left contains one more item: 'Windows lane evidence (none of: Py Tests (windows-latest, hosted), Py Tests (windows-latest, self-hosted), MetaTrader 5 Native Windows IPC / MetaTrader 5 Native Windows IPC) — run tests-windows.yml on this SHA'
  
  Full diff: (-: missing in left side, +: extra in left side)
    [
        'DB Fabric Certification (SQLite ↔ PostgreSQL)',
[+3 more lines; full report in element text] def test_release_blocked_without_runtime_certification() -> None:
        """DevOps audit P4: protection-green evidence WITHOUT the runtime
        certification contexts must NOT authorize a release."""
        runs = [_run(n, "success") for n in REQUIRED_MAIN_CI_CHECKS]
        ok, _, missing = authorize(runs)
        assert not ok
>       assert sorted(missing) == sorted(REQUIRED_RELEASE_RUNTIME_CHECKS)
E       AssertionError: assert ['DB Fabric C... on this SHA'] == ['DB Fabric C...rall Verdict']
E         
E         Left contains one more item: 'Windows lane evidence (none of: Py Tests (windows-latest, hosted), Py Tests (windows-latest, self-hosted), MetaTrader 5 Native Windows I (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/security/security-001.xml`)
- **fast_unit-034** `tests/unit/test_remote_gateway.py::test_verify_request_signature_empty_body` — RuntimeError: GATEWAY SECRETS REQUIRED: set NSE_GATEWAY_API_KEY and NSE_GATEWAY_SECRET (env or secure secret store), or pass them explicitly. Client-side defaults are refused without the explicit NSE_GATEWAY_ALLOW_DEFAULTS=1 demo opt-in (mirrors gateway/server._expected_keys, audit B2). def test_verify_request_signature_empty_body():
        secret = "test_secret_123"
>       adapter = RemoteMT5GatewayAdapter(secret_token=secret)
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_remote_gateway.py:79: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <nexus_scalp.adapters.mt5.remote_gateway.RemoteMT5GatewayAdapter object at 0x7f21287f5390>
gateway_url = None, api_key = None, secret_token = 'test_secret_123'
timeout_seconds = 3.0

    def __init__(
        self,
        gateway_url: str | None = None,
        api_key: str | None = None,
        secret_token: str | None = None,
        timeout_seconds: float = 3.0,
    ) -> None:
        """Constructs the remote gateway client.
    
        MT5-PARITY T4 (H-03): credentials/URL now resolve the SAME chain the
        server resolves (``gateway/server._expected_keys`` (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-034.xml`)
- **fast_unit-034** `tests/unit/test_remote_gateway.py::test_verify_request_signature_invalid` — RuntimeError: GATEWAY SECRETS REQUIRED: set NSE_GATEWAY_API_KEY and NSE_GATEWAY_SECRET (env or secure secret store), or pass them explicitly. Client-side defaults are refused without the explicit NSE_GATEWAY_ALLOW_DEFAULTS=1 demo opt-in (mirrors gateway/server._expected_keys, audit B2). def test_verify_request_signature_invalid():
        secret = "test_secret_123"
>       adapter = RemoteMT5GatewayAdapter(secret_token=secret)
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_remote_gateway.py:31: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <nexus_scalp.adapters.mt5.remote_gateway.RemoteMT5GatewayAdapter object at 0x7f212876da90>
gateway_url = None, api_key = None, secret_token = 'test_secret_123'
timeout_seconds = 3.0

    def __init__(
        self,
        gateway_url: str | None = None,
        api_key: str | None = None,
        secret_token: str | None = None,
        timeout_seconds: float = 3.0,
    ) -> None:
        """Constructs the remote gateway client.
    
        MT5-PARITY T4 (H-03): credentials/URL now resolve the SAME chain the
        server resolves (``gateway/server._expected_keys``):  (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-034.xml`)
- **fast_unit-034** `tests/unit/test_remote_gateway.py::test_verify_request_signature_valid` — RuntimeError: GATEWAY SECRETS REQUIRED: set NSE_GATEWAY_API_KEY and NSE_GATEWAY_SECRET (env or secure secret store), or pass them explicitly. Client-side defaults are refused without the explicit NSE_GATEWAY_ALLOW_DEFAULTS=1 demo opt-in (mirrors gateway/server._expected_keys, audit B2). def test_verify_request_signature_valid():
        secret = "test_secret_123"
>       adapter = RemoteMT5GatewayAdapter(secret_token=secret)
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_remote_gateway.py:13: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <nexus_scalp.adapters.mt5.remote_gateway.RemoteMT5GatewayAdapter object at 0x7f21288dacd0>
gateway_url = None, api_key = None, secret_token = 'test_secret_123'
timeout_seconds = 3.0

    def __init__(
        self,
        gateway_url: str | None = None,
        api_key: str | None = None,
        secret_token: str | None = None,
        timeout_seconds: float = 3.0,
    ) -> None:
        """Constructs the remote gateway client.
    
        MT5-PARITY T4 (H-03): credentials/URL now resolve the SAME chain the
        server resolves (``gateway/server._expected_keys``): ex (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-034.xml`)
- **fast_unit-034** `tests/unit/test_remote_gateway.py::test_verify_request_signature_wrong_body` — RuntimeError: GATEWAY SECRETS REQUIRED: set NSE_GATEWAY_API_KEY and NSE_GATEWAY_SECRET (env or secure secret store), or pass them explicitly. Client-side defaults are refused without the explicit NSE_GATEWAY_ALLOW_DEFAULTS=1 demo opt-in (mirrors gateway/server._expected_keys, audit B2). def test_verify_request_signature_wrong_body():
        secret = "test_secret_123"
>       adapter = RemoteMT5GatewayAdapter(secret_token=secret)
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_remote_gateway.py:41: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <nexus_scalp.adapters.mt5.remote_gateway.RemoteMT5GatewayAdapter object at 0x7f21288db410>
gateway_url = None, api_key = None, secret_token = 'test_secret_123'
timeout_seconds = 3.0

    def __init__(
        self,
        gateway_url: str | None = None,
        api_key: str | None = None,
        secret_token: str | None = None,
        timeout_seconds: float = 3.0,
    ) -> None:
        """Constructs the remote gateway client.
    
        MT5-PARITY T4 (H-03): credentials/URL now resolve the SAME chain the
        server resolves (``gateway/server._expected_keys`` (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-034.xml`)
- **fast_unit-034** `tests/unit/test_remote_gateway.py::test_verify_request_signature_wrong_timestamp` — RuntimeError: GATEWAY SECRETS REQUIRED: set NSE_GATEWAY_API_KEY and NSE_GATEWAY_SECRET (env or secure secret store), or pass them explicitly. Client-side defaults are refused without the explicit NSE_GATEWAY_ALLOW_DEFAULTS=1 demo opt-in (mirrors gateway/server._expected_keys, audit B2). def test_verify_request_signature_wrong_timestamp():
        secret = "test_secret_123"
>       adapter = RemoteMT5GatewayAdapter(secret_token=secret)
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_remote_gateway.py:61: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <nexus_scalp.adapters.mt5.remote_gateway.RemoteMT5GatewayAdapter object at 0x7f2128926e90>
gateway_url = None, api_key = None, secret_token = 'test_secret_123'
timeout_seconds = 3.0

    def __init__(
        self,
        gateway_url: str | None = None,
        api_key: str | None = None,
        secret_token: str | None = None,
        timeout_seconds: float = 3.0,
    ) -> None:
        """Constructs the remote gateway client.
    
        MT5-PARITY T4 (H-03): credentials/URL now resolve the SAME chain the
        server resolves (``gateway/server._expected_k (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-034.xml`)
- **fast_unit-034** `tests/unit/test_replay_api_routes.py::test_control_step_play_state` — KeyError: 'replay_id' client = <starlette.testclient.TestClient object at 0x7f21286bb710>

    def test_control_step_play_state(client: TestClient) -> None:
>       s = client.post("/api/replay/session", json=_session_payload()).json()["replay_id"]
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       KeyError: 'replay_id'

tests/unit/test_replay_api_routes.py:115: KeyError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-034.xml`)
- **fast_unit-034** `tests/unit/test_replay_api_routes.py::test_report_endpoint` — KeyError: 'replay_id' client = <starlette.testclient.TestClient object at 0x7f21286bb710>

    def test_report_endpoint(client: TestClient) -> None:
>       s = client.post("/api/replay/session", json=_session_payload()).json()["replay_id"]
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       KeyError: 'replay_id'

tests/unit/test_replay_api_routes.py:147: KeyError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-034.xml`)
- **fast_unit-034** `tests/unit/test_replay_api_routes.py::test_session_create_and_identity` — assert 500 == 200
 +  where 500 = <Response [500 Internal Server Error]>.status_code client = <starlette.testclient.TestClient object at 0x7f21286bb710>

    def test_session_create_and_identity(client: TestClient) -> None:
        r = client.post("/api/replay/session", json=_session_payload())
>       assert r.status_code == 200
E       assert 500 == 200
E        +  where 500 = <Response [500 Internal Server Error]>.status_code

tests/unit/test_replay_api_routes.py:96: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-034.xml`)
- **fast_unit-035** `tests/unit/test_research_task4_validation.py::test_rs21_audit_exposes_rejection_reasons` — AssertionError: assert 0 == 1
 +  where 0 = <built-in method get of dict object at 0x7f982d99bd00>('MISSING_OUTCOME', 0)
 +    where <built-in method get of dict object at 0x7f982d99bd00> = {'UNKNOWN_PROVENANCE': 1, 'MISSING_REALIZED_R': 1}.get repo = <nexus_scalp.adapters.database.audit_repository.AuditRepository object at 0x7f982d9b98d0>

    def test_rs21_audit_exposes_rejection_reasons(repo):
        """TEST-RS-21: dataset audit exposes structured rejection reasons."""
        ledger = ExperienceLedger(repo)
        rec = make_record("audit1", ts=datetime(2024, 1, 1, tzinfo=UTC))
        ledger.record_experience(rec)
        ledger.record_outcome(make_outcome(rec, 0.0, broker_source="NONE"))  # zero-sub
        rec2 = make_record("audit2", ts=datetime(2024, 1, 2, tzinfo=UTC))
        ledger.record_experience(rec2)  # no outcome
        repo._queue.join()
        audit = ResearchDatasetBuilder(ledger).audit()
        assert audit["eligible"] == 0
        assert audit["rejected"] == 2
        reasons = audit["rejection_reasons"]
        assert reasons.get("MISSING_REALIZED_R", 0) == 1
>       assert reasons.get("MISSING_OUTCOME", 0) == 1
E       AssertionError: assert 0 == 1
E    (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-035.xml`)
- **database-005** `tests/unit/test_rt007_learning_cycle_persistence.py::test_rt007_magicmock_double_resolves_to_a_file` — AssertionError: expected ':memory:', got '/tmp/nse_rt007_mock_audit.db'
assert '/tmp/nse_rt007_mock_audit.db' == ':memory:'
  
  - :memory:
  + /tmp/nse_rt007_mock_audit.db def test_rt007_magicmock_double_resolves_to_a_file() -> None:
        # Test doubles (the case the :memory: fallback was originally written for)
        # still resolve, and now to a path whose schema is shared across connects.
        # BUG-RT008: a bare MagicMock auto-vends ``_is_sqlite`` as a truthy child
        # mock and ``_db_path`` as a non-str mock — neither is a real provider
        # signal, so the double must be given explicit attributes like the
        # in-memory audit double does.
        repo = MagicMock()
        repo._is_sqlite = True
        repo._db_path = "/tmp/nse_rt007_mock_audit.db"
        resolved = _resolve_cycle_store_db_path(repo)
        assert isinstance(resolved, str)
        # A bare MagicMock cannot name a provider (its _db_url is itself a mock,
        # not a string), so the resolver must stay honest and fail SAFE to the
        # hermetic in-memory store rather than guessing a real workspace file for
        # a provider it cannot identify. The schema must still be usable e (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/database/database-005.xml`)
- **fast_unit-036** `tests/unit/test_rt008_watchdog_reconnect_backoff.py::test_quiet_feed_reports_stall_without_reconnect_storm` — AssertionError: assert 1 > 1
 +  where 1 = len([{'age': 20.0, 'connected': True, 'at': 1092.0999999999772}])
 +    where [{'age': 20.0, 'connected': True, 'at': 1092.0999999999772}] = <tests.unit.test_rt008_watchdog_reconnect_backoff._Harness object at 0x7f28f0195f10>.stall_notices @pytest.mark.asyncio
    async def test_quiet_feed_reports_stall_without_reconnect_storm() -> None:
        # BUGFIX-G29 path: is_connected() True but no new ticks. The watchdog must
        # report the stall and force a resubscribe — but never hammer connect().
        h = _Harness(_quiet_phases(12.0))
        await h.run(until=12.0)
        _assert_equal(h.adapter.watchdog_connects, [])
        assert h.adapter.resubscribe_calls, "a quiet feed must force a resubscribe"
>       assert len(h.stall_notices) > 1
E       AssertionError: assert 1 > 1
E        +  where 1 = len([{'age': 20.0, 'connected': True, 'at': 1092.0999999999772}])
E        +    where [{'age': 20.0, 'connected': True, 'at': 1092.0999999999772}] = <tests.unit.test_rt008_watchdog_reconnect_backoff._Harness object at 0x7f28f0195f10>.stall_notices

tests/unit/test_rt008_watchdog_reconnect_backoff.py:580: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-036.xml`)
- **ml_torch-018** `tests/unit/test_runtime_70d_observability.py::test_p1_buffer_dim_matches_scaler_dim_on_70d_bundle` — AssertionError: BUFFER_SCALER_DIM_MISMATCH
  buffer_dim=50 (source=LiveEngine._retrain_record_dim)
  scaler_dim=None (source=loaded bundle scaler.npz)
  the buffer builder and the serving scaler resolved different widths
assert 50 == None def test_p1_buffer_dim_matches_scaler_dim_on_70d_bundle():
        """The two SOURCES compared: buffer record width (built from
        _retrain_record_dim over the base producer vector) vs the loaded bundle's
        scaler width. On divergence, name both sides."""
        snap = collect_contract_snapshot()
        stub = build_engine_stub_with_real_methods(snap.scaler_dim)
    
        rec_dim = int(stub._retrain_record_dim())
        scaler_dim = snap.scaler_dim
        print(
            f"[BUFFER_VS_SCALER]\nbuffer_dim(source=_retrain_record_dim)={rec_dim}\n"
            f"scaler_dim(source=loaded bundle {snap.artifact_path})={scaler_dim}"
        )
>       assert rec_dim == scaler_dim, (
            f"BUFFER_SCALER_DIM_MISMATCH\n"
            f"buffer_dim={rec_dim} (source=LiveEngine._retrain_record_dim)\n"
            f"scaler_dim={scaler_dim} (source=loaded bundle scaler.npz)\n"
            "the buffer builder and the serving scaler resolv (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-018.xml`)
- **ml_torch-018** `tests/unit/test_runtime_70d_observability.py::test_p1_online_train_runtime_contract_summary` — Failed: ONLINE_TRAIN_CONTRACT_SPLIT: model_dim=None, scaler_dim=None, record_dim=50, effective_dim=50, meta_dim=None
at least one stage disagrees with the 70D champion contract def test_p1_online_train_runtime_contract_summary():
        snap = collect_contract_snapshot()
        stub = build_engine_stub_with_real_methods(snap.scaler_dim)
        rec_dim = int(stub._retrain_record_dim())
    
        trace = {
            "model_dim": snap.model_dim,
            "scaler_dim": snap.scaler_dim,
            "record_dim": rec_dim,
            "effective_dim": snap.extra.get("engine_effective_dim"),
            "meta_dim": snap.extra.get("meta_dim"),
        }
        print(
            "ONLINE_TRAIN_RUNTIME_CONTRACT\n"
            "-----------------------------\n"
            f"MODEL\nschema={snap.meta_schema_id}\ndim={trace['model_dim']}\n\n"
            f"RETRAIN RECORD\ndim={trace['record_dim']}\n\n"
            f"BUFFER\ndim={trace['record_dim']}\n\n"
            f"SCALER\ndim={trace['scaler_dim']}\n\n"
            f"EFFECTIVE\ndim={trace['effective_dim']}\n"
        )
        vals = {k: v for k, v in trace.items() if v is not None}
        assert vals, "no contract stage measurabl (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-018.xml`)
- **ml_torch-018** `tests/unit/test_runtime_70d_observability.py::test_p1_trainer_rebind_aligns_with_scaler_dim` — AssertionError: TRAINER_CONTRACT_MISMATCH
  scaler_dim=None (loaded bundle)
  trainer_num_features=50 (after real rebind)
  trainer_schema=scalp_v1
assert 50 == None
 +  where 50 = <nexus_scalp.training.walk_forward_trainer.WalkForwardTrainer object at 0x7f9fe3be5c50>.num_features
[+1 more line; full report in element text] def test_p1_trainer_rebind_aligns_with_scaler_dim():
        """The REAL _rebind_trainer_to_bundle must move a WalkForwardTrainer bound
        at 50D onto the loaded bundle's width (70D) — the BUG-185 part2 invariant."""
        from nexus_scalp.application.live_engine import LiveEngine
        from nexus_scalp.features.schema import FEATURE_SCHEMAS
        from nexus_scalp.training.walk_forward_trainer import WalkForwardTrainer
    
        snap = collect_contract_snapshot()
        trainer = WalkForwardTrainer()  # default: active registry schema (50D)
        assert trainer.num_features == 50, f"trainer bootstrap width changed: {trainer.num_features}"
    
        stub = build_engine_stub_with_real_methods(snap.scaler_dim)
        stub._rebind_trainer_to_bundle = LiveEngine._rebind_trainer_to_bundle.__get__(stub)
        stub50_rebind = LiveEngine._rebind_tr (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-018.xml`)
- **ml_torch-018** `tests/unit/test_runtime_70d_p2_observability.py::test_p2_full_contract_snapshot_trace` — AssertionError: model_dim=NOT_PRESENT — cannot verify contract
assert None is not None def test_p2_full_contract_snapshot_trace():
        snap = collect_contract_snapshot()
        print(snap.render("CONTRACT"))
        d = snap.as_dict()
        # Snapshot must be measurable (no NOT_PRESENT on the critical axes)
        for key in ("model_dim", "scaler_dim", "retrain_record_dim"):
>           assert d[key] is not None, f"{key}=NOT_PRESENT — cannot verify contract"
E           AssertionError: model_dim=NOT_PRESENT — cannot verify contract
E           assert None is not None

tests/unit/test_runtime_70d_p2_observability.py:214: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-018.xml`)
- **ml_torch-018** `tests/unit/test_runtime_70d_p2_observability.py::test_p2_legacy_50d_vector_rejection_layers_observed` — FileNotFoundError: [Errno 2] No such file or directory: '/var/tmp/dar-quant-local/artifacts/models/scalp/XAUUSD/70d_liquidity/model.scaler.npz' def test_p2_legacy_50d_vector_rejection_layers_observed():
        """WHERE is legacy-50D rejection actually enforced? Observed layer by layer:
    
        L1 LiveEngine._validate_feature_vector (eff=70, len=50): FALLS THROUGH to
           the 50D gate and ACCEPTS the 50D vector (documented dispatch:
           'if eff == 70 AND len(features) == 70' -> 70D; otherwise 50D gate).
        L2 SSOT validate_70d_vector: explicit SchemaContractError REJECT.
        L3 Loaded 70D scaler.transform on a (1,50) input: broadcast ValueError.
        L4 Rebound 70D trainer width guard: ValueError on 50 feature columns.
    
        Legacy isolation therefore holds ONLY at L2-L4; L1 alone does not block a
        50D vector. Reported as evidence — enforcement downstream is what keeps
        legacy data out of the 70D model."""
        import numpy as np
    
        from nexus_scalp.application.live_engine import LiveEngine
        from nexus_scalp.features.schema_contract import (
            SchemaContractError,
            feature_schema_hash,
      (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/ml_torch/ml_torch-018.xml`)
- **security-002** `tests/unit/test_runtime_failure_injection.py::test_fi5_corrupt_scaler_sidecar_end_to_end` — nexus_scalp.model_lifecycle.serving_contract.IncompatibleArtifactError: MALFORMED_METADATA: m.pt tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/security-002/test_fi5_corrupt_scaler_sideca0')

    def test_fi5_corrupt_scaler_sidecar_end_to_end(tmp_path) -> None:
        """FI-5: unreadable sidecar -> corrupt flag -> infer_probabilities refuses."""
    
        model_path = tmp_path / "m.pt"
        _write_weight_file(model_path)
        model_path.with_suffix(".scaler.npz").write_bytes(b"not-an-npz-file")
    
        from nexus_scalp.application.live.model_bundle_store import ModelBundleStore
        from nexus_scalp.application.live_engine import ModelBundle, ScalerBundle
    
        surface = _EngineSurface()
>       bundle = ModelBundleStore._load_or_create_bundle(
            surface, model_path=model_path, force_fresh=False
        )

tests/unit/test_runtime_failure_injection.py:572: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <tests.unit.test_runtime_failure_injection._EngineSurface object at 0x7fc966cca6d0>
model_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/security-002/test_fi5_corrupt_scaler_sideca0/m.pt' (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/security/security-002.xml`)
- **security-002** `tests/unit/test_runtime_failure_injection.py::test_fi5_wrong_width_scaler_sidecar_is_flagged_corrupt` — nexus_scalp.model_lifecycle.serving_contract.IncompatibleArtifactError: MALFORMED_METADATA: m50.pt tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/security-002/test_fi5_wrong_width_scaler_si0')

    def test_fi5_wrong_width_scaler_sidecar_is_flagged_corrupt(tmp_path) -> None:
        """FI-5b: a width-mismatched sidecar (70 vs 50) is corrupt, not cold-start."""
    
        import numpy as _np
    
        model_path = tmp_path / "m50.pt"
        _write_weight_file(model_path, num_features=50)
        _np.savez(
            model_path.with_suffix(".scaler.npz"),
            mean=_np.zeros(70, dtype=_np.float32),
            std=_np.ones(70, dtype=_np.float32),
        )
    
        from nexus_scalp.application.live.model_bundle_store import ModelBundleStore
    
        surface = _EngineSurface()
>       bundle = ModelBundleStore._load_or_create_bundle(
            surface, model_path=model_path, force_fresh=False
        )

tests/unit/test_runtime_failure_injection.py:616: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <tests.unit.test_runtime_failure_injection._EngineSurface object at 0x7fc965641510>
model_path = PosixPath('/ (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/security/security-002.xml`)
- **security-002** `tests/unit/test_runtime_failure_injection.py::test_fi6_degenerate_std_scaler_is_degraded_not_corrupt` — nexus_scalp.model_lifecycle.serving_contract.IncompatibleArtifactError: MALFORMED_METADATA: m.pt tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/security-002/test_fi6_degenerate_std_scaler0')

    def test_fi6_degenerate_std_scaler_is_degraded_not_corrupt(tmp_path) -> None:
        """FI-6: zero-std sidecar loads but is NOT ready (documented passthrough)."""
    
        import numpy as _np
    
        model_path = tmp_path / "m.pt"
        _write_weight_file(model_path)
        _np.savez(
            model_path.with_suffix(".scaler.npz"),
            mean=_np.zeros(50, dtype=_np.float32),
            std=_np.zeros(50, dtype=_np.float32),
        )
    
        from nexus_scalp.application.live.model_bundle_store import ModelBundleStore
    
        surface = _EngineSurface()
>       bundle = ModelBundleStore._load_or_create_bundle(
            surface, model_path=model_path, force_fresh=False
        )

tests/unit/test_runtime_failure_injection.py:639: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

self = <tests.unit.test_runtime_failure_injection._EngineSurface object at 0x7fc9585c7950>
model_path = PosixPath('/var/tmp/dar-quant-loc (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/security/security-002.xml`)
- **fast_unit-036** `tests/unit/test_runtime_gate.py::TestEndToEndSubprocess::test_evidence_artifact_written` — assert 3 == 0
 +  where 0 = rg.EXIT_CERTIFIED self = <tests.unit.test_runtime_gate.TestEndToEndSubprocess object at 0x7f293c7330d0>
tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-036/test_evidence_artifact_written0')

    def test_evidence_artifact_written(self, tmp_path):
        code, out = _run_gate("--json", "--fast")
>       assert code == rg.EXIT_CERTIFIED
E       assert 3 == 0
E        +  where 0 = rg.EXIT_CERTIFIED

tests/unit/test_runtime_gate.py:507: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-036.xml`)
- **fast_unit-036** `tests/unit/test_runtime_gate.py::TestEndToEndSubprocess::test_fast_gate_certifies` — AssertionError: ertify: /var/tmp/dar-quant-local/artifacts/models/scalp/XAUUSD/70d_liquidity/model.pt
              owner: model/feature-contract owner (schema_contract.py, artifacts)
  2026-12-14 15:50:25 [info     ] Initialized High-Performance SQLite WAL storage db_path=/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-036/runner_home187/tmp/nse_runtime_gate_a_y9p1kp/gate_audit.db
[+6 more lines; full report in element text] self = <tests.unit.test_runtime_gate.TestEndToEndSubprocess object at 0x7f293c732710>

    def test_fast_gate_certifies(self):
        code, out = _run_gate("--fast")
>       assert code == rg.EXIT_CERTIFIED, out[-800:]
E       AssertionError: ertify: /var/tmp/dar-quant-local/artifacts/models/scalp/XAUUSD/70d_liquidity/model.pt
E                     owner: model/feature-contract owner (schema_contract.py, artifacts)
E         2026-12-14 15:50:25 [info     ] Initialized High-Performance SQLite WAL storage db_path=/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-036/runner_home187/tmp/nse_runtime_gate_a_y9p1kp/gate_audit.db
E         2026-12-14 15:50:25 [warning  ] UNKNOWN regime detected - decision context echoed extra={'regime': 'UNKNOWN', 'reason': 'RUNTIME_GATE (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-036.xml`)
- **fast_unit-036** `tests/unit/test_runtime_gate.py::TestEndToEndSubprocess::test_full_gate_certifies_real_runtime` — AssertionError:    (      0 ms)
        skipped: contract layer failed
    L9 INVARIANTS           PASS   (   1890 ms)
  ==============================================
  RUNTIME BLOCKED
  exit_code=3  duration=44.6s
  
    [L4 MODEL/FEATURE] MISSING_ARTIFACT: configured champion artifact absent; runtime gate cannot certify: /var/tmp/dar-quant-local/artifacts/models/scalp/XAUUSD/70d_liquidity/model.pt
              owner: model/feature-contract owner (schema_contract.py, artifacts)
[+10 more lines; full report in element text] self = <tests.unit.test_runtime_gate.TestEndToEndSubprocess object at 0x7f293c731d90>

    def test_full_gate_certifies_real_runtime(self):
        """THE acceptance test: the canonical command certifies this repo."""
        code, out = _run_gate()
>       assert code == rg.EXIT_CERTIFIED, out[-1500:]
E       AssertionError:    (      0 ms)
E               skipped: contract layer failed
E           L9 INVARIANTS           PASS   (   1890 ms)
E         ==============================================
E         RUNTIME BLOCKED
E         exit_code=3  duration=44.6s
E         
E           [L4 MODEL/FEATURE] MISSING_ARTIFACT: configured champion artifact absent; run (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-036.xml`)
- **fast_unit-036** `tests/unit/test_runtime_gate.py::TestFailureInjection::test_missing_model` — AssertionError: assert 'FAIL' == 'SKIP'
  
  - SKIP
  + FAIL self = <tests.unit.test_runtime_gate.TestFailureInjection object at 0x7f293c70a6d0>
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7f28f032fc10>
tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-036/test_missing_model0')

    def test_missing_model(self, monkeypatch, tmp_path):
        """BUG-217 contract: an absent champion artifact is an honest SKIP
        (MISSING_ARTIFACT evidence recorded), never a raised failure - CI
        runners never carry the private model."""
        gate = rg.Gate()
        gate.tmpdir = tmp_path
        monkeypatch.setattr(rg, "REPO_ROOT", tmp_path)  # artifact path resolves under tmp -> absent
        res = rg.StageResult(name="L4 MODEL/FEATURE")
        rg.l4_model_contract(gate, res)
>       assert res.status == "SKIP"
E       AssertionError: assert 'FAIL' == 'SKIP'
E         
E         - SKIP
E         + FAIL

tests/unit/test_runtime_gate.py:342: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-036.xml`)
- **fast_unit-036** `tests/unit/test_runtime_gate.py::TestJsonSchema::test_json_subprocess_output_is_pure_json` — json.decoder.JSONDecodeError: Extra data: line 203 column 1 (char 5805) self = <tests.unit.test_runtime_gate.TestJsonSchema object at 0x7f293c722ad0>

    def test_json_subprocess_output_is_pure_json(self):
        """--json stdout must parse as JSON with zero contamination."""
        code, out = _run_gate("--json", "--fast")
        assert code in (0, 3), out[-500:]  # artifact-absent envs still exit 3
        first = out.find("{")
>       report = json.loads(out[first:])
                 ^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_runtime_gate.py:263: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

s = '{\n  "gate_version": "1.0.0",\n  "timestamp": "2026-12-14T15:49:20.210701+00:00",\n  "git_commit": "5bc2a003",\n  "ap...aceful shutdown of Audit Database. Flushing queues...\n2026-12-14 15:49:19 [info     ] Audit Database safely closed.\n'
cls = None, object_hook = None, parse_float = None, parse_int = None
parse_constant = None, object_pairs_hook = None, kw = {}

    def loads(s, *, cls=None, object_hook=None, parse_float=None,
            parse_int=None, parse_constant=None, object_pairs_hook=None, **kw):
        """Deserialize ``s`` (a ``str``,  (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-036.xml`)
- **fast_unit-037** `tests/unit/test_s3_recovery_budget_golden.py::TestS3RecoveryBudgetCharacterization::test_allocation_once_and_budget_math` — KeyError: 999 self = <tests.unit.test_s3_recovery_budget_golden.TestS3RecoveryBudgetCharacterization object at 0x7fd95ac751d0>
om = <nexus_scalp.execution.order_manager.OrderLifecycleManager object at 0x7fd92191e290>

    def test_allocation_once_and_budget_math(self, om):
        """I1 idempotent allocation; budget = min(0.5*R, remaining risk)."""
        now = datetime.now(UTC)
        # R = $5 price risk * 100 * 1.0 = $500 -> budget = min(250, 490) = 250
        _run_pass(om, [_pos(999, -10.00)], now)
>       assert om._recovery_budget_initial[999] == 250.00
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       KeyError: 999

tests/unit/test_s3_recovery_budget_golden.py:72: KeyError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-037.xml`)
- **fast_unit-037** `tests/unit/test_s3_recovery_budget_golden.py::TestS3RecoveryBudgetCharacterization::test_cleanup_clears_all_six` — assert 999 in {} self = <tests.unit.test_s3_recovery_budget_golden.TestS3RecoveryBudgetCharacterization object at 0x7fd95ac76e90>
om = <nexus_scalp.execution.order_manager.OrderLifecycleManager object at 0x7fd9219e2d90>

    def test_cleanup_clears_all_six(self, om):
        """I6: _cleanup_ticket_state removes every recovery dict entry."""
        now = datetime.now(UTC)
        _run_pass(om, [_pos(999, -10.00)], now)
        for d in (
            om._recovery_budget_initial,
            om._recovery_budget_remaining,
            om._recovery_budget_consumed,
            om._recovery_initial_loss,
            om._recovery_entry_times,
            om._recovery_horizons,
        ):
>           assert 999 in d
E           assert 999 in {}

tests/unit/test_s3_recovery_budget_golden.py:140: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-037.xml`)
- **fast_unit-037** `tests/unit/test_s3_recovery_budget_golden.py::TestS3RecoveryBudgetCharacterization::test_consumption_recomputed_from_absolutes` — KeyError: 999 self = <tests.unit.test_s3_recovery_budget_golden.TestS3RecoveryBudgetCharacterization object at 0x7fd95ac75c50>
om = <nexus_scalp.execution.order_manager.OrderLifecycleManager object at 0x7fd959690690>

    def test_consumption_recomputed_from_absolutes(self, om):
        """I3/I4: consumed = max(0, current_loss - initial_loss); remaining >= 0."""
        now = datetime.now(UTC)
        _run_pass(om, [_pos(999, -10.00)], now)  # initial_loss = 10
    
        om._evaluate_recovery_budget_and_horizon(999, -60.00, now)
>       assert om._recovery_budget_consumed[999] == 50.00
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       KeyError: 999

tests/unit/test_s3_recovery_budget_golden.py:87: KeyError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-037.xml`)
- **fast_unit-037** `tests/unit/test_s3_recovery_budget_golden.py::TestS3RecoveryBudgetCharacterization::test_cross_ticket_isolation` — KeyError: 301 self = <tests.unit.test_s3_recovery_budget_golden.TestS3RecoveryBudgetCharacterization object at 0x7fd95ac76710>
om = <nexus_scalp.execution.order_manager.OrderLifecycleManager object at 0x7fd9219a1b10>

    def test_cross_ticket_isolation(self, om):
        """I5: one ticket's consumption cannot touch another ticket's budget."""
        now = datetime.now(UTC)
        _run_pass(om, [_pos(301, -10.00), _pos(302, -10.00)], now)
        om._evaluate_recovery_budget_and_horizon(301, -260.00, now)
>       assert om._recovery_budget_remaining[301] == 0.0
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       KeyError: 301

tests/unit/test_s3_recovery_budget_golden.py:125: KeyError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-037.xml`)
- **fast_unit-037** `tests/unit/test_s3_recovery_budget_golden.py::TestS3RecoveryBudgetCharacterization::test_time_horizon_exhaustion` — KeyError: 999 self = <tests.unit.test_s3_recovery_budget_golden.TestS3RecoveryBudgetCharacterization object at 0x7fd95ac68790>
om = <nexus_scalp.execution.order_manager.OrderLifecycleManager object at 0x7fd92191cbd0>

    def test_time_horizon_exhaustion(self, om):
        """elapsed > horizon => exhausted even with USD budget intact."""
        now = datetime.now(UTC)
        _run_pass(om, [_pos(999, -10.00)], now)
>       horizon = om._recovery_horizons[999]
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^
E       KeyError: 999

tests/unit/test_s3_recovery_budget_golden.py:104: KeyError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-037.xml`)
- **external_data-003** `tests/unit/test_s6_dead_ticket_trace_golden.py::TestS6DeadTicketAutopsyTrace::test_no_dead_tickets_no_lookup` — assert 301 in <nexus_scalp.execution.order_manager._TicketStateDictView object at 0x7f6209f3a940>
 +  where <nexus_scalp.execution.order_manager._TicketStateDictView object at 0x7f6209f3a940> = <nexus_scalp.execution.order_manager.OrderLifecycleManager object at 0x7f6209d57790>._entry_timestamps self = <tests.unit.test_s6_dead_ticket_trace_golden.TestS6DeadTicketAutopsyTrace object at 0x7f620ad80e50>
om = <nexus_scalp.execution.order_manager.OrderLifecycleManager object at 0x7f6209d57790>

    def test_no_dead_tickets_no_lookup(self, om):
        """All tracked tickets still open -> no deal-history lookup."""
        now = datetime.now(UTC)
        pos = Position(
            ticket=301,
            symbol="XAUUSD",
            type=OrderType.BUY,
            volume=1.0,
            price_open=2000.0,
            sl=1995.0,
            tp=2020.0,
            profit=1.0,
            magic=1,
        )
        _seed_tracked_ticket(om, 301, now)
        om.adapter.positions = [pos]
        [c for c in om.adapter.read_calls if c[0] == "get_closed_deals_history"]
        om.manage_active_positions("XAUUSD", _tick(now))
        # real behavior: the Phase-14 reconcile close-loop ALWAYS pr (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/external_data/external_data-003.xml`)
- **fast_unit-037** `tests/unit/test_s6_dispatch_parity_golden.py::TestDispatchParity::test_close_failure_pops_mechanism` — AttributeError: 'function' object has no attribute 'assert_called_once_with' self = <tests.unit.test_s6_dispatch_parity_golden.TestDispatchParity object at 0x7fd95ac86450>
om_close_failure = <nexus_scalp.execution.order_manager.OrderLifecycleManager object at 0x7fd9219db8d0>

    def test_close_failure_pops_mechanism(self, om_close_failure):
        manager = om_close_failure
        pos = _pos()
        now = datetime.now(UTC)
        manager._forced_exit_mechanisms[201] = None
        manager._execute_position_action(
            plan=_plan(),
            pos=pos,
            ticket=201,
            now=now,
            atr=1.0,
            spread=0.02,
            min_stop_gap=0.25,
            price_current=2001.0,
            rule_target_sl=0.0,
            hold_score=42,
            protection=Mock(),
            symbol_info=None,
            current_tick=TickData(
                symbol="XAUUSD", timestamp=now, bid=1999.9, ask=1999.92, volume=1.0
            ),
            scenario="TEST",
            action="CLOSE",
        )
>       manager.adapter.close_position.assert_called_once_with(ticket=201)
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       Attr (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-037.xml`)
- **fast_unit-037** `tests/unit/test_s6_dispatch_parity_golden.py::TestDispatchParity::test_close_success_trace` — AttributeError: 'function' object has no attribute 'assert_called_once_with' self = <tests.unit.test_s6_dispatch_parity_golden.TestDispatchParity object at 0x7fd95ac85a50>
om = <nexus_scalp.execution.order_manager.OrderLifecycleManager object at 0x7fd920f03590>

    def test_close_success_trace(self, om):
        pos = _pos()
        now = datetime.now(UTC)
        om._forced_exit_mechanisms[201] = None
        om._live_tickets_cache[201] = {"ticket": 201}
        om._closed_tickets.pop(201, None)
    
        om._execute_position_action(
            plan=_plan(),
            pos=pos,
            ticket=201,
            now=now,
            atr=1.0,
            spread=0.02,
            min_stop_gap=0.25,
            price_current=2001.0,
            rule_target_sl=0.0,
            hold_score=42,
            protection=Mock(),
            symbol_info=None,
            current_tick=TickData(
                symbol="XAUUSD", timestamp=now, bid=1999.9, ask=1999.92, volume=1.0
            ),
            scenario="TEST",
            action="CLOSE",
        )
    
>       om.adapter.close_position.assert_called_once_with(ticket=201)
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^ (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-037.xml`)
- **fast_unit-037** `tests/unit/test_s6_dispatch_parity_golden.py::TestDispatchParity::test_modify_sl_parity_and_safety_floor` — AttributeError: 'function' object has no attribute 'assert_not_called' self = <tests.unit.test_s6_dispatch_parity_golden.TestDispatchParity object at 0x7fd95ac86e10>
om = <nexus_scalp.execution.order_manager.OrderLifecycleManager object at 0x7fd921998790>

    def test_modify_sl_parity_and_safety_floor(self, om):
        pos = _pos()
        now = datetime.now(UTC)
        # loosening target (below current SL for BUY) -> zeroed by the monotonic floor
        om._should_modify_sl = Mock(return_value=True)
        om._execute_position_action(
            plan=_plan(action="MODIFY_SL", rule_target_sl=1990.0),
            pos=pos,
            ticket=201,
            now=now,
            atr=1.0,
            spread=0.02,
            min_stop_gap=0.25,
            price_current=2001.0,
            rule_target_sl=1990.0,
            hold_score=42,
            protection=Mock(),
            symbol_info=None,
            current_tick=TickData(
                symbol="XAUUSD", timestamp=now, bid=1999.9, ask=1999.92, volume=1.0
            ),
            scenario="RULE",
            action="MODIFY_SL",
        )
>       om.adapter.modify_position.assert_not_called(), "loosening SL must be zer (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-037.xml`)
- **windows_mt5-004** `tests/unit/test_sec_wave_security.py::TestCheckpointPathConfinement::test_symlink_escape_refused` — Failed: DID NOT RAISE ValueError self = <tests.unit.test_sec_wave_security.TestCheckpointPathConfinement object at 0x7fd363fb6610>
tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/windows_mt5-004/test_symlink_escape_refused1')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7fd34016dc10>

    def test_symlink_escape_refused(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        from nexus_scalp.model_generation import position_replay as pr
    
        artifacts = REPO_ROOT / "artifacts" / "models"
        artifacts.mkdir(parents=True, exist_ok=True)
        outside = tmp_path / "outside.pt"
        outside.write_bytes(b"")
        link = artifacts / "link_symlink_test.pt"
        try:
            link.symlink_to(outside)
        except OSError:
            pytest.skip("symlink creation not permitted on this host")
        try:
>           with pytest.raises(ValueError):
E           Failed: DID NOT RAISE ValueError

tests/unit/test_sec_wave_security.py:610: Failed (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-004.xml`)
- **windows_mt5-004** `tests/unit/test_sec_wave_security.py::TestTrainerSinkContainment::test_sha256_file_rejects_outside_root` — FileNotFoundError: [Errno 2] No such file or directory: '/var/tmp/dar-quant-local/C:/nonexistent_outside_root/evil.pt' self = <tests.unit.test_sec_wave_security.TestTrainerSinkContainment object at 0x7fd363fc1910>

    def test_sha256_file_rejects_outside_root(self) -> None:
        from nexus_scalp.position_adviser.trainer import AdviserFeatureError, _sha256_file
    
        with pytest.raises(AdviserFeatureError):
>           _sha256_file(Path("C:/nonexistent_outside_root/evil.pt"))

tests/unit/test_sec_wave_security.py:661: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

path = PosixPath('C:/nonexistent_outside_root/evil.pt')

    def _sha256_file(path: Path) -> str:
        """Sha256 of a file. Accepts an already-sanitized, contained path.
    
        SEC (py/path-injection #1147): the contract is enforced, not assumed. Every
        caller reaches here from sanitizer output (``_resolve_dataset_path`` /
        ``_resolve_output_dir`` / ``_sha256_trainer_artifact``), so re-asserting
        containment at the read is defense-in-depth that closes the residual taint
        the static analyzer tracks from the request-supplied parameter. The
   (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/windows_mt5/windows_mt5-004.xml`)
- **fast_unit-038** `tests/unit/test_shadow_phase11.py::TestWorkerRestartsNextRun::test_next_run_failure_is_isolated` — AssertionError: the fault must be logged, not swallowed
assert 'NEXT_RUN_FAILED' in '' self = <tests.unit.test_shadow_phase11.TestWorkerRestartsNextRun object at 0x7f8400ee75d0>
temp_audit_repo = <nexus_scalp.adapters.database.audit_repository.AuditRepository object at 0x7f84b1211d50>
capsys = <_pytest.capture.CaptureFixture object at 0x7f83f5435050>

    def test_next_run_failure_is_isolated(self, temp_audit_repo, capsys):
        """A start_run fault logs and never propagates to the worker cycle."""
        store = ShadowStore(audit_repo=temp_audit_repo)
        engine = ShadowEngine(store=store)
        engine.set_champion_ref(make_champion_ref())
    
        class _Boom:
            ref = make_challenger_ref()
    
        engine.active_challenger = _Boom()
        first = engine.start_run(
            None, champion=make_champion_ref(), challenger_ref=make_challenger_ref()
        )
        for d in make_decisions(40, run_id=first):
            engine._decisions.append(d)
    
        # Sabotage start_run so the restart path throws.
        from nexus_scalp.shadow import engine as engine_mod
    
        original = engine_mod.ShadowEngine.start_run
    
        def boom(self, (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-038.xml`)
- **fast_unit-038** `tests/unit/test_silent_pass_observability_lanes_a.py::test_f1_runtime_mode_probe_failure_loud_and_permissive` — AssertionError: assert 'permissive default' in 'RUNTIME_MODE_PROBE_FAILED: trade_allowed probe raised %s — denying live mode because broker trade permission is unknown runtime-config probe raised' monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7f83dde292d0>

    def test_f1_runtime_mode_probe_failure_loud_and_permissive(monkeypatch) -> None:
        """A broken trade_allowed probe must log RUNTIME_MODE_PROBE_FAILED while
        keeping the permissive default (allowed=True -> mode stays LIVE)."""
        from nexus_scalp.application import live_engine as le
    
        class _Snap:
            @property
            def trade_allowed(self) -> bool:
                raise ValueError("runtime-config probe raised")
    
        class _Adapter:
            def is_connected(self) -> bool:
                return True
    
        class _Mode:
            value = "LIVE"
    
        class _Execution:
            mode = _Mode()
    
        class _Cfg:
            execution = _Execution()
    
        engine = object.__new__(le.LiveEngine)
        engine.config = _Cfg()
        engine.adapter = _Adapter()
        engine._account_snapshot = _Snap()
        engine._runtime_mode =  (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-038.xml`)
- **fast_unit-038** `tests/unit/test_silent_pass_observability_lanes_a.py::test_f3_hot_swap_identity_failure_loud_and_swap_completes` — AssertionError: {'success': False, 'reason': 'ADAPTER_SWAP_FAILED', 'detail': "'_Engine' object has no attribute 'bind_order_lifecycle_adapter'", 'mode': 'LIVE'}
assert False is True monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7f83dde23650>

    def test_f3_hot_swap_identity_failure_loud_and_swap_completes(monkeypatch) -> None:
        """configure_broker_identity raising during a PAPER->LIVE hot swap must
        log MODE_CONFIGURE_BROKER_IDENTITY_FAILED, and the swap itself still
        completes (legacy outcome: the identity failure is isolated)."""
        from nexus_scalp.adapters.paper.paper_adapter import PaperMT5Adapter
        from nexus_scalp.application.live import runtime_mode as rm_mod
        from nexus_scalp.domain.enums import ExecutionMode
    
        class _BoomAdapter:
            def __init__(self) -> None:
                self.magic = "ORIGINAL_MAGIC"
                self.connected = False
    
            def configure_broker_identity(self, magic: Any = None, bot_symbol: Any = None) -> None:
                raise ValueError("identity probe raised")
    
            def connect(self) -> bool:
                self.connected = True
               (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-038.xml`)
- **fast_unit-038** `tests/unit/test_smoke_self.py::TestDurationGuard::test_full_smoke_under_budget` — AssertionError: full smoke produced only 37 checks — want ≥40
assert 37 >= 40
[+2 more lines; full report in element text] self = <tests.unit.test_smoke_self.TestDurationGuard object at 0x7f83f5a78c50>

    def test_full_smoke_under_budget(self) -> None:
        # Full tier boots real LiveEngine — guard against hanging
        rpt = run_smoke(tier="full")
        assert rpt.duration_ms < 120_000, (
            f"full smoke took {rpt.duration_ms:.0f} ms — budget 120s exceeded"
        )
        # Must produce the full complement of checks
>       assert len(rpt.checks) >= 40, (
            f"full smoke produced only {len(rpt.checks)} checks — want ≥40"
        )
E       AssertionError: full smoke produced only 37 checks — want ≥40
E       assert 37 >= 40
E        +  where 37 = len([CheckRecord(id='BOOTSTRAP-06', layer='L0', name='required files present', status='PASS', duration_ms=0.07023000216577202, failure_code=None, reason='', expected='all entrypoints present', observed='', evidence={'ok': True}, safe_action='', suggested_investigation=''), CheckRecord(id='BOOTSTRAP-08', layer='L0', name='entrypoints py_compile', status='PASS', duration_ms=6.2552999988838565, failure_code=None, (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-038.xml`)
- **fast_unit-039** `tests/unit/test_state_contradiction_forensics.py::test_c004_mode_log_is_edge_triggered` — nexus_scalp.model_lifecycle.serving_contract.IncompatibleArtifactError: CLASS_HEAD_MISMATCH: model.pt tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-039/test_c004_mode_log_is_edge_tri0')

    def test_c004_mode_log_is_edge_triggered(tmp_path):
        """_update_runtime_mode must not re-log an unchanged truth every 5s."""
>       engine = _make_engine(tmp_path)
                 ^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_state_contradiction_forensics.py:121: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-039/test_c004_mode_log_is_edge_tri0')

    def _make_engine(tmp_path: Path | None = None) -> LiveEngine:
        """Build a LiveEngine for contradiction probes.
    
        S3 ruling (NX-STP0): the engine fixture must be hermetic. The config's
        model_artifact_path is redirected under artifacts/model_generation/models/
        (tmp_path preferred when provided) so tests never touch the real serving
        artifact at artifacts/models/scalp/XAUUSD/70d_liquidity/model.pt and never
        depend on process CWD for repo-relative config resolution.
         (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-039.xml`)
- **fast_unit-039** `tests/unit/test_state_truth_matrix.py::test_matrix_configured_mode_matches_snapshot` — AssertionError: assert 'UNKNOWN' == 'PAPER'
  
  - PAPER
  + UNKNOWN probe_payload = {'identity': {'product': 'NexusScalpEngine', 'product_display': 'Nexus Trading Forex Bot', 'version': '9.0.24', 'commi...roker; PAPER/SIMULATION do not (paper fills are simulated); SHADOW records parallel decisions without execution'}, ...}

    def test_matrix_configured_mode_matches_snapshot(
        probe_payload: dict[str, Any],
    ) -> None:
        status, value = resolve_field("configured_mode")
        assert status == "RESOLVED"
>       assert value == probe_payload["runtime_mode"]["configured_mode"]
E       AssertionError: assert 'UNKNOWN' == 'PAPER'
E         
E         - PAPER
E         + UNKNOWN

tests/unit/test_state_truth_matrix.py:244: AssertionError (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-039.xml`)
- **fast_unit-040** `tests/unit/test_trust_anchor_provider_portability.py::test_ensure_schema_no_longer_short_circuits_under_pooled_provider[False]` — RuntimeError: AuditRepository configured for a non-SQLite provider, but no pooled write backend is available for the audit domain. Provision the domain via the database fabric (nexus db ...) before switching providers. sqlite = False
tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-040/test_ensure_schema_no_longer_s1')

    @pytest.mark.parametrize("sqlite", [True, False])
    def test_ensure_schema_no_longer_short_circuits_under_pooled_provider(
        sqlite: bool, tmp_path: Path
    ) -> None:
        """Before the fix ``ensure_schema`` returned early for non-SQLite repos.
    
        That left ``lifecycle_status`` absent from a pooled database permanently.
        The behaviour we assert is the *code path*, not a side effect: the fix
        routes through ``queue_write_batch``, which returns False (logged) when no
        pooled backend can be provisioned instead of silently doing nothing. Either
        the columns land, or the failure is observable — never silent.
        """
>       repo = _make_repo(tmp_path, sqlite=sqlite)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/unit/test_trust_anchor_provider_portability.py:79: 
_ _ _ _ _ _ _ _ _ _ (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-040.xml`)
- **fast_unit-041** `tests/unit/test_update_lifecycle_scenarios.py::test_sc2_backup_interruption_fails_update_install_intact` — AssertionError: assert 'AVAILABLE' in ('FAILED', 'INSTALLING', 'BACKING_UP', 'ROLLBACK_REQUIRED') tmp_path = PosixPath('/var/tmp/dar-quant-local/.pytest-tmp/fast_unit-041/test_sc2_backup_interruption_f0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7f05fca7be10>

    def test_sc2_backup_interruption_fails_update_install_intact(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _make_app(tmp_path)
        user_root = _make_user_root(tmp_path)
        home = tmp_path / "update-home"
    
        def _boom(self, plan: dict[str, Any], reason: str = "update") -> dict[str, Any]:
            raise OSError("disk I/O error mid-backup (simulated interruption)")
    
        monkeypatch.setattr(BackupEngine, "create", _boom)
        orch = UpdateOrchestrator(
            app_root=app,
            user_root=user_root,
            update_home=home,
            installed_version="9.0.0",
        )
        # Drive run() into the backup stage via a crafted plan; network is
        # unreachable so we inject the plan path directly by monkeypatching check.
        monkeypatch.setattr(
            type(orch),
            "check",
            lambda se (log: `/var/tmp/dar-quant-local/diagnostics/milestone1-junit-run-final/fast_unit/fast_unit-041.xml`)

## Per-test traceability

Each collected node ID and its current evidence status is recorded in the JSON ledger under `tests`; the batch table above provides file list, duration, outcome counts, log, and JUnit references. Test failures are raw JUnit evidence, not automatically reclassified as environment blockers. Re-run this generator after root-cause reviews.
