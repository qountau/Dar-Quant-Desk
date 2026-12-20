# Milestone 1 — Review of Mapped-PASS Assertion Changes

This review covers the **31** exact mapped-PASS node IDs whose current assertion/`pytest.raises` contracts differ from repository `HEAD`. The full per-case original/latest results, current acceptance text, JUnit identities and changed-contract flags are in `docs/MILESTONE1_CASE_ACCEPTANCE_AUDIT.json`.

The review found two unacceptable liquidity-default assertion edits from earlier follow-up work: the tests had been changed from the original OFF expectation to ON. Those test assertions are now restored to **OFF**; `AppConfig`, `configs/base.yaml`, `ModelSnapshot`, and empty runtime defaults were aligned to OFF. Explicit enablement and the 70D feature contract remain separately tested. This preserves opt-in behavior instead of blessing a changed expected value.

## Per-node review

| Exact mapped node | Review of changed contract | Disposition |
|---|---|---|
| `tests/unit/test_experiment_registry.py::test_capture_git_revision_outside_repo_is_unresolved_not_crash` | Retains all original unresolved-revision assertions and adds a resolved-outside-repository containment check. | Stronger; PASS retained. |
| `tests/unit/test_lane_c_new_log_records.py::test_f1_runtime_mode_trade_allowed_probe_failure_is_loud` | Probe failure now requires `LIVE / TRADE_BLOCKED`, rather than leaving runtime mode LIVE. | Fail-closed safety strengthening; PASS retained. |
| `tests/unit/test_launcher_paper_boundary_bug212.py::test_hot_mode_switch_contract_unchanged` | Asserts the ownership-gated wrapper's inner adapter is the PAPER adapter; still checks successful switch and PAPER type. | Correctly accounts for the protective wrapper; PASS retained. |
| `tests/unit/test_ld4_worker_kick_timeout.py::TestTimeoutLogVisibility::test_timeout_log_includes_last_cycle_duration` | Log assertions unchanged; capture source now reads the structured probe messages. | Fixture correction; PASS retained. |
| `tests/unit/test_ld4_worker_kick_timeout.py::TestTimeoutLogVisibility::test_timeout_log_unknown_when_worker_has_no_duration` | Unknown-duration assertion unchanged; capture source now reads the structured probe messages. | Fixture correction; PASS retained. |
| `tests/unit/test_ml_qa_004_determinism_remediation.py::TestClockHelperIsNotAFlakySource::test_chain_clock_source_uses_no_wall_clock` | Replaces brittle `process_time` text count with AST owner/call-site assertions for the same timing helper boundaries. | Structural guard is more specific; PASS retained. |
| `tests/unit/test_ml_qa_007_parity_latency_determinism.py::TestLoadIndependentInvariantsStayHard::test_round_trip_bound_is_asserted_on_cpu_time` | Static guard changes 500 ms to 1000 ms. The unchanged integration test in `tests/integration/test_mt5_adapter_parity.py` already asserts `<1000.0` CPU ms; the old 500 ms was stale and inconsistent with that exact contract. The independent per-order `<1 ms` SLA remains. | Static-test correction, not a runtime SLA edit; PASS retained. |
| `tests/unit/test_model_artifact_contract_bug141.py::TestDeclaredContractDim::test_141_01_declared_from_meta_70d` | Replaces a hard-coded path with the test's explicit `model_path`; still expects dimension 70. | Fixture abstraction; PASS retained. |
| `tests/unit/test_model_artifact_contract_bug141.py::TestDeclaredContractDim::test_141_02_declared_from_meta_50d` | Replaces a hard-coded path with the test's explicit `model_path`; still expects dimension 50. | Fixture abstraction; PASS retained. |
| `tests/unit/test_obs_trace_chain.py::test_market_dispatch_banner_gated_on_ticket` | Keeps ticket/banner ordering assertions and additionally requires a market-submit call site. | Stronger ordering guard; PASS retained. |
| `tests/unit/test_packaged_db_and_mode_bug146_149.py::test_set_execution_mode_hot_swaps_adapter_to_paper` | Verifies the ownership-gated wrapper's inner adapter points to the new PAPER adapter, retaining mode/adapter assertions. | Correct wrapper-aware assertion; PASS retained. |
| `tests/unit/test_position_adviser_324d_regression.py::test_persisted_selection_round_trip_is_12d` | Exercises the same 12D persistence/schema contract with a temporary explicitly test-only bundle and verifies weights/scaler paths, manifest, dimension and feature order. It is not proof of the separate authentic production checkpoint. | Exact test-level PASS; authentic package remains a separate owner prerequisite. |
| `tests/unit/test_position_adviser_path_containment.py::TestContainedArtifactPath::test_absolute_outside_repo_yields_none` | Moves the outside target to a path that is truly outside trusted repository roots. | Fixture correction; PASS retained. |
| `tests/unit/test_provider_read_guard_observability_chg0067.py::TestProviderReadRouting::test_failed_route_degrades_observably` | Requires `RuntimeRiskStateReadError` on failed risk-state reads while retaining all route/degradation counters. | Stronger fail-closed contract; PASS retained. |
| `tests/unit/test_release_auth_gate.py::test_missing_check_blocks` | Uses a variable missing check rather than assuming the last list entry. | Generalization; still asserts blocking and exact missing identity. PASS retained. |
| `tests/unit/test_release_auth_gate.py::test_release_blocked_without_runtime_certification` | Adds the required successful Windows-lane evidence condition to the existing missing-runtime-certification block. | Stronger release authorization; PASS retained. |
| `tests/unit/test_research_task4_validation.py::test_rs21_audit_exposes_rejection_reasons` | Distinguishes an orphan with no dispatch/gate evidence as `UNKNOWN_PROVENANCE`, not `MISSING_OUTCOME`; still requires zero eligible/two rejected and populated rejection records. | More accurate provenance classification; PASS retained. |
| `tests/unit/test_rt007_learning_cycle_persistence.py::test_rt007_magicmock_double_resolves_to_a_file` | Requires an actual database file, not merely a string path. | Stronger persistence assertion; PASS retained. |
| `tests/unit/test_runtime_70d_p2_observability.py::test_p2_legacy_50d_vector_rejection_layers_observed` | Replaces the tautology `not l1_accepts or True` with the intended explicit L1 acceptance assertion; the later 50D rejection layer and 70D scaler contract remain checked. | Strengthens layered rejection test; PASS retained. |
| `tests/unit/test_runtime_failure_injection.py::test_fi5_corrupt_scaler_sidecar_end_to_end` | Requires `IncompatibleArtifactError(SCALER_DIMENSION_MISMATCH)` before bundle creation instead of blessing a corrupt scaler bundle. | Fail-closed strengthening; PASS retained. |
| `tests/unit/test_runtime_failure_injection.py::test_fi5_wrong_width_scaler_sidecar_is_flagged_corrupt` | Requires `IncompatibleArtifactError(SCALER_DIMENSION_MISMATCH)` for the width mismatch rather than accepting a corrupt bundle. | Fail-closed strengthening; PASS retained. |
| `tests/unit/test_runtime_gate.py::TestEndToEndSubprocess::test_evidence_artifact_written` | Requires explicit `TEST_FIXTURE_CERTIFIED`, test-fixture tier and test-only model-source provenance instead of a false generic production certification. | More honest evidence; unit-level fixture is not production certification. PASS retained only as a gate-test result. |
| `tests/unit/test_runtime_gate.py::TestEndToEndSubprocess::test_fast_gate_certifies` | Requires the output to identify the test fixture and explicitly disclaim production model verification. | More honest evidence; PASS retained only for the test fixture lane. |
| `tests/unit/test_runtime_gate.py::TestEndToEndSubprocess::test_full_gate_certifies_real_runtime` | Runs the actual LiveEngine composition with a deterministic test-only model and now labels output `RUNTIME TEST FIXTURE CERTIFIED (NOT A PRODUCTION MODEL)`. It does not verify champion provenance or deployment. | Exact unit-level composition PASS only; no production certification is claimed. |
| `tests/unit/test_runtime_gate.py::TestFailureInjection::test_missing_model` | Changes absent champion from SKIP to FAIL/MISSING_ARTIFACT with NOT_VERIFIED provenance and environment-blocked exit. | Stronger fail-closed behavior; PASS retained. |
| `tests/unit/test_runtime_gate.py::TestJsonSchema::test_json_subprocess_output_is_pure_json` | Adds direct stdout JSON-purity/return-code assertions while retaining schema/stage checks. | Stronger output contract; PASS retained. |
| `tests/unit/test_sec_wave_security.py::TestTrainerSinkContainment::test_sha256_file_rejects_outside_root` | Replaces a Windows-shaped relative path that failed at file-open with a native absolute outside-root path and explicitly proves the fixture is outside the trusted root before asserting refusal. | Ensures the containment guard is exercised; PASS retained. |
| `tests/unit/test_shadow_phase11.py::TestWorkerRestartsNextRun::test_next_run_failure_is_isolated` | Reads the structured failure result and checks its exact error, rather than searching log text. | More direct structured contract; PASS retained. |
| `tests/unit/test_silent_pass_observability_lanes_a.py::test_f1_runtime_mode_probe_failure_loud_and_permissive` | Requires the failed runtime probe to deny live mode (`LIVE / TRADE_BLOCKED`) rather than permit the previous LIVE result. | Fail-closed strengthening; PASS retained. |
| `tests/unit/test_silent_pass_observability_lanes_a.py::test_f3_hot_swap_identity_failure_loud_and_swap_completes` | Adds an assertion that the lifecycle manager's MT5 adapter is the expected replacement, retaining existing swap and identity checks. | Stronger adapter identity assertion; PASS retained. |
| `tests/unit/test_smoke_self.py::TestDurationGuard::test_full_smoke_under_budget` | Preserves the ≥40 and <120 s checks; adds ≥40 executed non-skip checks, unique IDs, required runtime checks, test-only model provenance and non-verified champion status. | Stronger smoke acceptance; PASS retained. |

## Scope

These reviews validate test-level acceptance contracts and exact JUnit identity. The 134 count must not be read as 134 production/external verifications. The original immutable baseline remains 149 non-pass; 14 exact cases remain NOT_RETESTED and the M1 liquidity parity case remains SKIPPED. The two restored OFF-default tests are now passing against the original expected behavior and current config/runtime defaults; real M1 parity is still open.
## Completion of the two omitted cases and broader detector validation (2026-12-13)

The original review scope is now **33/33 individually accounted for**. The prior AST detector compared only a narrow list of `assert` expressions and selected `pytest.raises` `with` nodes between current test source and Git HEAD. Its initial 31-node result omitted the following two exact IDs because their expected `False` assertions had been restored to match HEAD. The former intermediate `True` expectation is not present in current source; the historical baseline failure output independently records that `AppConfig` returned `True` where each test expected `False`.

### Gap A — fresh default

**Identity:** `tests/unit/test_liquidity_task02_integration.py::test_task02_01_default_liquidity_off`

- **Original assertion (HEAD):** `assert cfg.model.liquidity_features_enabled is False`.
- **Current assertion:** identical; no weaker comparison, exception change, skip, or fixture substitution.
- **Historical baseline evidence:** `docs/MILESTONE1_TEST_LEDGER.json` records the original node as FAIL because `ModelConfig.liquidity_features_enabled` was True.
- **Production change reviewed:** `ModelConfig` in `src/nexus_scalp/configuration/config.py`, `configs/base.yaml`, `ModelSnapshot`, and `runtime_config._empty_values()` now default False. Explicit enablement still exists. The current AppConfig default is therefore aligned with the unchanged original assertion.
- **Exact follow-up:** `diagnostics/milestone1-followup/liquidity-safe-default-and-neighbors-current.xml` records this exact module/function as PASS.
- **Disposition:** PASS is valid for the original fresh-config OFF requirement. It does not certify authentic 70D/M1 market-data parity or a champion artifact.

### Gap B — absent persisted override

**Identity:** `tests/unit/test_liquidity_task02_integration.py::test_task02_02_missing_setting_resolves_off`

- **Original assertions (HEAD):** `assert row is None`; `assert cfg.model.liquidity_features_enabled is False`.
- **Current assertions:** both original assertions remain, and a stricter runtime-path assertion was added: `assert runtime.get_snapshot().model.liquidity_features_enabled is False` using the real local `SettingsService`, `PersistentConfigStore`, and `RuntimeConfigStore` composition with the setting absent.
- **Gap found:** the original pair established that the row was absent and a fresh `AppConfig` defaulted OFF, but did **not** actually pass that settings store through runtime snapshot resolution. Thus, by itself, it did not establish the full behavior promised by “missing setting resolves off.” The new assertion directly tests that local fallback path without changing expected behavior.
- **Production change reviewed:** the same OFF defaults in `ModelConfig`, YAML, `ModelSnapshot`, and runtime empty-values fallback. The runtime store's persisted override path retains explicit settings; this test covers the absent-row path only.
- **Exact follow-up after strengthening:** `diagnostics/milestone1-followup/liquidity-missing-setting-runtime-fallback-current.xml` records the exact node as PASS after executing the new runtime snapshot assertion.
- **Disposition:** current exact test now proves missing-setting OFF resolution through the local runtime configuration composition. It is not PostgreSQL hygiene evidence, pooled-provider evidence, or authentic M1 parity evidence.

Both IDs remain members of the original 149 and are already among the 134 latest exact mapped PASS cases. They are not added to the case count again. The original baseline result records remain untouched.

## Expanded validation of detector coverage

`scripts/ci/audit_milestone1_assertion_scope.py` and `docs/MILESTONE1_ASSERTION_SCOPE_AUDIT.json` re-run all 33 frozen scope cases. This supplements—not overwrites—the first audit. The expanded pass records complete function AST digests, assertion expressions, `pytest.raises` calls, fixture parameters, decorators, control-flow counts, exact JUnit status and limitations. Results: **33/33** have exact latest PASS JUnit mappings; all 33 function ASTs differ from HEAD; 32 have assertion-surface differences in the current worktree (the extra difference is Gap B's new strengthening assertion); 3 have `pytest.raises` differences captured by the expanded call-level matcher.

The three exception-contract changes are individually visible in the JSON:

- `tests/unit/test_provider_read_guard_observability_chg0067.py::TestProviderReadRouting::test_failed_route_degrades_observably`: now explicitly raises `RuntimeRiskStateReadError` with `read failed`; the specific fail-closed error plus observability checks strengthen the original coverage.
- `tests/unit/test_runtime_failure_injection.py::test_fi5_corrupt_scaler_sidecar_end_to_end`: original generic `RuntimeError(match="corrupt")` is now `IncompatibleArtifactError(match="SCALER_DIMENSION_MISMATCH")`; this pins the serving-contract error more precisely and the tested code rejects before bundle creation.
- `tests/unit/test_runtime_failure_injection.py::test_fi5_wrong_width_scaler_sidecar_is_flagged_corrupt`: a specific `IncompatibleArtifactError(match="SCALER_DIMENSION_MISMATCH")` is now required where the original had no `pytest.raises`; this strengthens fail-closed behavior.

### Detector limits and required interpretation

The first detector's precise coverage was only explicit `ast.Assert` nodes and a narrow selection of `pytest.raises` `with` blocks. The expanded extractor adds `pytest.raises(...)` calls (including expected exception expression), `self.assert*` calls, complete test-function AST fingerprints (including ordinary statements/branches), function decorators/parameterized declarations, direct fixture-parameter names, and counts of `if`/conditional/loop/try/match/assert nodes. This makes removed assertions, syntactically weakened comparisons, changed expected exception types, new/removed branches, and direct fixture/decorator edits easier to flag.

It still cannot prove semantic equivalence or reachability, and can miss or misinterpret assertion helpers, fixtures/helpers defined outside the function, monkeypatch side effects, imports, runtime-generated tests, external services, data/model provenance, or a passing path that does not exercise the intended production behavior. An unchanged function body does not imply unchanged fixture or production implementation. Exact JUnit identity proves that a node ran and passed under the recorded environment; it does not independently prove that its oracle is adequate. The full per-case AST/comparison values and limitations are in `docs/MILESTONE1_ASSERTION_SCOPE_AUDIT.json`.

The earlier 31-row review table above remains the case-by-case disposition of the original 31 detector hits; the two added rows above complete the frozen 33-node review. The follow-up is a supplement to historical records, not a rewrite.
