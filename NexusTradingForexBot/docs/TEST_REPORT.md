# Dar Quant Desk — Verification Report

Last updated: 2026-12-13 (Africa/Dar_es_Salaam)

## Milestone status

Milestone 1 is **still in progress**. Standalone gateway writes are now fail-closed unless a trusted in-process authorization+risk callback is installed; no callback is installed, so the gateway denies all writes. Local dashboard authorization endpoints/UI are implemented and loopback-restricted. LIVE arming is explicitly locked by `execution.live_arming_enabled: false` until the remaining mandate risk controls and actual MT5 integration are verified.

No broker orders were sent. No live mode was armed or enabled. No Windows/MT5 integration was run.

## Exact targeted test results

### Additional continuation checks — 2026-12-13

- `tests/unit/test_agent5_bug249_251_252.py` + `tests/unit/test_agent6_execution_contract.py`: **30 passed**, exit 0.
- `tests/unit/test_bug293_failopen_boundaries.py`: **18 passed**, exit 0. Test-only gateway authorizer is injected against a mock adapter solely to exercise request validation/forwarding; production gateway remains deny-all without the trusted callback.
- Four frontend source-contract tests (network boundary, engine/MT5 references, allowlist freshness, scanner anti-vacuity): **4 passed**, exit 0.
- Python Ruff on the changed risk and UI-contract tests: **passed**.
- Frontend `npm run build`: **passed**, including TypeScript and Vite production build. Existing `__dirname` native-loader and >1200 kB bundle warnings remain.
- The resumed 38-batch whole-suite attempt is still underway. Batch 7 rerun verified the database fixture cleanup: **336 passed, 8 skipped, 0 failures**. Batch 8 has reached the fresh-process deterministic-training smoke and remains blocked in long Torch/CUDA dependency I/O; it is not counted as passed yet. An earlier runner process ended when the FUSE mount for the venv detached, and batch 15 also had a separate pre-test SIGSEGV with zero JUnit tests. Neither interruption is counted as a pass. The resumed process's final aggregate is not yet available.

### Continuation verification — 2026-12-13

| Command scope | Result | Notes |
|---|---:|---|
| Combined mandate/profile/portfolio/dispatch/read-only evidence/native-contract/config/gateway/authorization/risk regression matrix | **122 passed** | Final selected-test command exited 0; covers the focused contracts plus configuration, gateway E2E, local authorization, risk engine and circuit-breaker regressions. Earlier focused-only rerun passed 27 tests. An earlier attempt failed two tests (SQLite evidence transaction persistence; Windows-only verifier test under Linux); both defects were fixed before the passing runs. |
| Ruff on touched Python source/tests | **passed** | Includes portfolio guard, dispatch/order manager, MT5 bridge and related tests. |
| `compileall` on bridge, guard, dispatch/order manager, native verifier | **passed** | Syntax/bytecode compile only. |
| `git diff --check` | **passed** | No whitespace errors. |
| Frontend `npm run build` | **passed** | TypeScript and Vite production build. Existing Vite native-loader and large-chunk warnings remain. |
| Mandate SHA-256 in runtime profile | **MATCH** | Runtime digest matches `configs/dar_quant_desk_mandate.yaml`; profile is SHADOW and `live_arming_enabled` is false. |
| Read-only source AST scan | **passed** | No login/order-write calls detected in `tools/mt5_local_bridge` or `scripts/windows/mt5_native_cert.py`; static check only. |
| `.github/workflows/mt5-native-windows.yml` YAML parse | **passed** | Syntax parsed locally; GitHub Actions / Windows runner behavior was not executed. |

Earlier in this same continuation the focused suite exposed two defects (SQLite evidence transaction persistence and a Windows-only wrapper test running on Linux); both were corrected, and final focused tests pass. The frontend build also first exposed one unused React state setter; it was removed before the successful build.

| Command scope | Result | Notes |
|---|---:|---|
| `tests/unit/test_dar_quant_desk_mandate.py`, `test_risk_circuit_breakers.py`, `test_risk_engine.py`, `test_gateway_e2e.py`, `test_gateway_secrets_contract.py`, local dashboard authorization route test, `test_order_lifecycle.py`, `test_local_execution_authorization.py` | **79 passed** | Includes all six gateway write actions denied with no fake broker method calls, `--allow-live` not granting mutation authority, loopback-only dashboard control/state tests, authorization adapter tests, EAT baseline/daily limit checks, account-wide position cap regression, release-latch refusal, and no-minimum-lot-override check. Command used `pytest -p pytest_asyncio.plugin -o addopts='' ... -q`. |
| Runtime config and mode-boundary regressions (`test_runtime_config_hot_reload.py`, `test_runtime_config_partial_edit.py`, `test_bug232_mode_boundary.py`, targeted SHADOW/PAPER mode tests) | **40 passed** | Confirms new mandate fields survive snapshot/hot reload and preserves targeted PAPER/SHADOW boundaries. |
| Frontend production build `npm run build` | **passed** | TypeScript compilation + Vite build. Existing Vite native-loader `__dirname` warning and >1200 kB bundle-size warning remain. |
| Ruff on changed Python files | **passed** | Ruff is Python-only; frontend was validated with TypeScript/Vite build. |
| Python `py_compile` on changed Python modules | **passed** | Compile check only. |
| `git diff --check` | **passed** | Whitespace/conflict check. |
| Updated mandate config + portfolio guard + dispatch hook tests | **15 passed** | `./.venv/bin/pytest -q tests/unit/test_dar_quant_desk_mandate.py tests/unit/test_portfolio_guard.py tests/unit/test_dispatch_risk_gate.py`; approved limits/digest, pure evaluator, non-finite/missing inputs, SQLite persistence/idempotence/history merge, EAT date, and hook allow/deny/error behavior. |
| Ruff on all newly touched Python source/tests | **passed** | `./.venv/bin/ruff check` on portfolio guard, dispatch, order manager, LiveEngine and new tests. |
| Compileall on changed runtime modules | **passed** | Compile check only. |

Warnings: pytest emitted the existing `pytest-asyncio` default fixture loop-scope deprecation; gateway/web tests emitted a third-party OpenTelemetry deprecation. No test failure in the final listed runs.

## Implemented risk boundaries exercised

- Daily loss breaker reads the `Africa/Dar_es_Salaam` calendar and uses persisted risk anchors; strict Dar profile blocks new proposals when the EAT day-start equity baseline is unavailable.
- Overall drawdown veto is present in proposal risk; maximum concurrent positions is account-wide; Dar profile disables minimum-lot override.
- `risk_per_trade_pct=0.25`, daily 1%, overall 5%, max positions 3, aggregate risk 0.75%, effective leverage 2×, and entry-count caps (6/day, 2/symbol/day) are present in the runtime profile; config presence alone is not evidence of full enforcement.

**Important limitation:** aggregate open risk, effective leverage, daily entry count, per-symbol entry count, manual unprotected-position blocking, correlated exposure, stop-widening checks, and complete market/session/news rules are not all active runtime enforcement. Config presence is not enforcement. Their remaining gaps are listed in `docs/BUILD_LEDGER.md`. `live_arming_enabled` therefore remains false.

## Authorization and gateway evidence

- Gateway mutation action names covered: `SEND_ORDER`, `EXECUTE_MARKET_ORDER`, `PLACE_PENDING_ORDER`, `CANCEL_PENDING_ORDER`, `MODIFY_POSITION`, `CLOSE_POSITION`.
- The deny path executes before adapter mutation calls. Tests assert all six fake adapter mutation methods have zero calls while no trusted callback is installed.
- `/api/engine/authorization` and approve/arm/disarm routes accept loopback clients only. Production control-plane token middleware remains installed by the main dashboard app. Test route suite disables that middleware for isolation and separately asserts non-loopback requests get HTTP 403 without invoking control methods.
- A release latch prevents actual LiveEngine arming until the unfinished risk and broker milestones are verified.

## Not tested / blocked

| Component | Result | Reason |
|---|---|---|
| Clean Windows 11 installation and application startup | NOT TESTED | No Windows host in this workspace |
| Official MetaTrader5 package, existing-terminal discovery, IPC | NOT TESTED | No user's terminal access |
| Real broker account/terminal fingerprint fields and account-change reapproval | NOT TESTED | Requires Windows MT5 |
| Real MT5 symbol suffix/prefix discovery for nine pairs | NOT TESTED | No connected terminal |
| Real-time ticks and historical tick retrieval/persistence | NOT TESTED | No connected terminal |
| Restart/reconnect behavior against terminal process failure | NOT TESTED | Requires Windows MT5 integration |
| Broker Demo fills, stops, modify/cancel/close | NOT RUN | No broker test; no orders sent by instruction |
| Pure portfolio evaluator: count/risk/leverage/currency reporting and fail-closed missing inputs | 5 new deterministic unit tests passed | Evaluator consumes caller-normalized evidence; live broker evidence not yet wired |
| Durable accepted-entry ledger: idempotency, persistence, symbol/day counts, history merge | Covered by new deterministic tests | History-to-counter integration and atomic reservation persistence is present but LiveEngine callback composition and history reconciliation are not wired end-to-end |
| Final dispatch risk hook | Compile-checked only | Callback supports denial/fail-closed; LiveEngine does not yet install it |
| Broker-derived aggregate open-risk (0.75%) and effective leverage (2×) | NOT VERIFIED | Requires broker-wide verified specs/conversions and actual risk valuation |
| Correlated currency concentration and unprotected manual-position rules | NOT VERIFIED | Currency exposures are reportable from provided evidence; cap needs approval and provider integration |
| Full session/news/volatility/rollover policy | NOT VERIFIED | Sources, approved thresholds and runtime wiring pending |
| Standalone gateway LIVE writes | DENIED BY DEFAULT | No trusted central authorization+risk callback is installed |
| Multi-symbol simultaneous trading | NOT IMPLEMENTED | One configured symbol remains active |
| Multi-agent orchestration | NOT IMPLEMENTED | Proposal/arbiter/executor pipeline pending |
| Autonomous research engine | DEFERRED / NOT IMPLEMENTED | Permanent requirement retained; awaits Milestone 1 and actual MT5 history/tick data |
| Whole repository test suite | NOT RUN | Only targeted tests listed above completed |

## Integrity

All tested broker mutations used fake adapters; no external account was connected and no broker orders were sent. No real prices, account capital, fills, broker responses or performance results were fabricated.

## Continuation verification — 2026-12-13 (authoritative current status)

| Check | Result | Evidence / limitation |
|---|---|---|
| Targeted portfolio authority, guard, dispatch risk gate, local authorization, gateway E2E, order lifecycle | **PASS** | Selected pytest command recorded in the continuation session; deterministic authority harness is included. This is not the full suite. |
| Ruff (repository) | **PASS** | `./.venv/bin/ruff check` exited 0. |
| Python compileall + `git diff --check` | **PASS** | `python -m compileall -q src tests tools scripts/windows/mt5_native_cert.py && git diff --check` exited 0. |
| Frontend production build | **PASS WITH WARNINGS** | `npm run build`; Vite native-loader `__dirname` and large-chunk warnings are non-fatal. |
| Full repository pytest, after installing `psycopg[binary]==3.3.9` and `playwright==1.65.3` in the local venv | **FAIL / INCOMPLETE** | `pytest -q` ran for 30 minutes, emitted multiple `F` markers and timed out before summary. `pytest -x -q` stopped at `tests/cli/test_cli_subprocess.py::TestHelp::test_help_word_form_same_surface_rc0`: module fallback invocation prints `Usage: python -m nexus_scalp.cli.main ...`, while test expects `Usage: nexus ...`. Four-worker run also timed out. No complete suite total/result exists. Resolve observed failures and rerun the entire suite to completion; do not exclude tests to obtain a green result. |
| PostgreSQL-backed tests | **NOT VERIFIED** | Python driver is installed, but no proof of an available/configured PostgreSQL service or successful complete DB test run. |
| Windows native MT5 evidence | **NOT VERIFIED** | No Windows host or user terminal available in this run. Linux checks do not establish MT5 data correctness. |
| Broker mutation | **NOT RUN / DENY-ALL** | No broker orders sent; keep SHADOW/READ_ONLY and `live_arming_enabled: false`. |

The first `-x` CLI failure was fixed in `src/nexus_scalp/cli/help_command.py` by pinning Click's help re-entry program name to `nexus`; its individual regression test now passes. The full suite has **not** been rerun to completion after that fix, and the other observed `F` markers remain untriaged. The five project records have continuation updates; older statements in this report describing the LiveEngine authority as uncomposed are superseded by the current composition recorded in `BUILD_LEDGER.md` and `ARCHITECTURE.md`. Milestone 1 remains incomplete until all acceptance gates, full test/static/database checks, and applicable Windows evidence are passed or explicitly recorded as environment-blocked under release policy.

## Latest continuation rerun — 2026-12-13 (supersedes earlier continuation outcomes)

- Focused authority/dispatch/local-authorization/gateway/lifecycle plus feature-contract regression selection: **PASS**. The integration harness, ledger/reconciliation tests, and schema-hash tests ran green.
- Full Ruff: **PASS** (`./.venv/bin/ruff check`). Compileall over `src tests tools scripts/windows/mt5_native_cert.py` and repository `git diff --check`: **PASS**.
- Targeted CLI help parity and status/version JSON regressions: **PASS**. The no-model contract check no longer imports tensor training stack unnecessarily, and the shared lightweight news-schema contract keeps cold status/version calls responsive.
- `tests/e2e/test_smoke_chain.py::test_smoke_full_chain`: **PASS** after correcting its deterministic paper fixture to accept the correlation comment dispatched by the shared path.
- `tests/contracts/phase2/test_api_db_contracts.py` and `test_data_persistence.py`: targeted runs **PASS with explicit skips** for absent external live research/data records; no production-like database contents were fabricated. PostgreSQL-backed validation was not established.
- Full repository pytest: **BLOCKED / INCOMPLETE**. The earlier whole-suite run timed out at 30 minutes with failures; fail-fast reruns found multiple issues and drove the fixes above. The latest `pytest -x -q --tb=short` attempt timed out after 15 minutes at roughly 4% collection/progress with no final summary and no result for the remaining suite. No complete post-fix full-suite verdict is available. Do not report it as green.
- Windows read-only MT5 verification: **NOT VERIFIED**. Broker mutation: **NOT RUN / DENY-ALL**. Runtime remains SHADOW/READ_ONLY and `execution.live_arming_enabled: false`.

The user requested eventual real broker execution and very fast scalping. That request does not change current safety/release status: no real execution is enabled here. The full suite is incomplete, external live DB/PG validation is unavailable, and actual Windows/MT5 evidence has not been gathered. No order was sent. Do not enable live trading until all acceptance gates pass on an actual authorized Windows/MT5 setup and the operator explicitly authorizes the final release; test harnesses never submit broker orders.

Additional static check: focused mypy with `--follow-imports=skip --ignore-missing-imports` reported **no issues in 5 source files**. Unrestricted focused mypy timed out after five minutes without a verdict; this is not a full type-check pass. User-requested eventual live scalping execution remains **NOT ENABLED**; no broker order was sent. Fast fills/low latency are not verified and cannot be promised from Linux code tests.

## Continuation — phase-2 source isolation and whole-suite status (2026-12-13)

| Check | Command / result | Status and interpretation |
|---|---|---|
| Phase-2 contracts | `./.venv/bin/pytest -q --durations=10 tests/contracts/phase2` — exit 0, 101.451 s | **PASS with explicit skips.** Corrected live-readback source resolution: the earlier five empty/missing-table findings came from looking at isolated test data rather than the external Windows live DB. The true external source is unavailable; live readbacks are skipped and remain NOT VERIFIED. No production rows created. |
| Live DB source seam | `NSE_PHASE2_LIVE_AUDIT_DB` override, otherwise only `C:/Users/Capsizer/source/repos/NexusTradingForexBot/artifacts/audit.db` | Tests never use the per-test audit DB as production/live evidence. To verify, set the override to the actual read-only copied/authorized source file; do not point it at generated test artifacts. |
| Database config precedence | `./.venv/bin/pytest -q tests/unit/test_db_config_seam_precedence_chg0067.py` — **7 passed** | Explicit audit SQLite path wins over persisted settings when provider env is absent. |
| Idempotency artifact regression | Targeted `TestDataIdempotency` reproduction — **1 passed**, `audit_db_created=0` | No repository-local `artifacts/audit.db` generated in this reproduction. |
| Repository collection | `./.venv/bin/pytest --collect-only -vv -q` — **13,389 tests collected in 190.90 s** | Collection completed; process stopped after reporting count. |
| Full suite | `./.venv/bin/pytest -n 2 --max-worker-restart=0 -q --tb=short` — interrupted after ~7 min, no progress/summary | **INCOMPLETE; no total passed/failed.** Prior serial runs timed out at 15 min (~2%) and 30 min (~3%). Do not claim full suite pass. Slow collection/import path is being isolated; this attempt does not furnish a valid verdict. |
| Static checks / mypy | `./.venv/bin/ruff check` completed with `All checks passed!`. The combined command then entered `python -m compileall -q src tests tools scripts/windows/mt5_native_cert.py` but remained blocked in filesystem reads; process stopped after ~13 min. `git diff --check` was not reached in that command; a separate `git diff --check` attempt timed out after 122 s with no output. Unrestricted `./.venv/bin/mypy src` remained blocked in workspace file reads and was stopped after ~30 min without a verdict. | Ruff **PASS**; compileall/diff **INCOMPLETE**; current unrestricted mypy **INCOMPLETE**. Earlier 778-source-file mypy pass predates the latest database config/test changes and cannot substitute. |
| CI / CLI | `pytest -q tests/ci`: **162 passed**; `pytest -q tests/cli`: **51 passed, 1 skipped** | Targeted suites only. |
| Windows/MT5 and genuine PostgreSQL | No Windows terminal/host or external PostgreSQL/live DB evidence in this run | **NOT VERIFIED / BLOCKED**. Linux cannot establish Windows or broker behavior. |
| Broker mutations / performance | None | **NOT RUN / DENY-ALL**. No orders sent; latency/fill speed unmeasured and not claimed. |

Milestone 1 is **INCOMPLETE and NOT RELEASE-READY**. Keep SHADOW/READ_ONLY, `live_arming_enabled: false`, and real broker mutations deny-all.

## Local SSD diagnostic rerun — 2026-12-13

The workspace resides on JuiceFS (FUSE) with a 2-GiB file cache; the project virtualenv is about 5.9 GiB and includes large CUDA/Torch/Triton trees. Process inspection showed pytest/mypy/compile jobs blocked in `folio_wait_bit_common`, and full-suite output did not make item-level progress legible. The 13,389-item collection itself completes; the test suite is exceptionally large, and `-q`/worker cold reads obscured but did not mean pytest was deadlocked. A temporary local-SSD snapshot under `/var/tmp/dar-quant-local` was used only to diagnose/run checks; code changes were made in the repository then mirrored into the temporary snapshot.

| Check | Exact result | Meaning |
|---|---|---|
| Local collection | `/home/user/NexusTradingForexBot/.venv/bin/pytest --collect-only -q` from `/var/tmp/dar-quant-local` — **13,389 collected**, exit 0, 135.571 s | Confirms collection completes off the remote mount. |
| Serial fail-fast before MT5 contract correction | `pytest -vv -x --tb=short --durations=20` — 356.80 s, **626 passed, 157 skipped, 1 failed**, stopped at 5% | Failure: expected gateway order payload omitted the `comment` field now sent by remote adapter/server contract. |
| MT5 adapter parity after correction | `pytest -q --tb=short tests/integration/test_mt5_adapter_parity.py` — exit 0, **49 dots / 49 tests** | Contract now includes comment and asserts `NSE_MARKET` / `NSE_PENDING` defaults. |
| Risk/authority/MT5 deterministic selection | Exact seven-module selection in BUILD_LEDGER — exit 0, **84 tests** (55.148 s) | Fake/read-only adapters only; no real terminal. |
| Ruff, compile, diff | `ruff check`; `python -m compileall -q src tests tools scripts/windows/mt5_native_cert.py`; `git diff --check` — combined exit 0 in 3.260 s | All three PASS on local SSD copy. |
| Unrestricted mypy | `PYTHONPATH=/var/tmp/mypy-site /home/user/NexusTradingForexBot/.venv/bin/python -m mypy --custom-typeshed-dir=/var/tmp/mypy-site/mypy/typeshed --no-incremental src` — `Success: no issues found in 778 source files`, exit 0, 53.723 s | PASS; explicit local typeshed directs mypy away from blocked mounted path; source tree remains under review. |
| Full suite after patch | Serial, verbose run active in background on local SSD snapshot | **IN PROGRESS; no final counts yet.** Do not report green until exit summary. |

An xdist whole-suite diagnostic was stopped after ~10 minutes due poor throughput and no final verdict; it showed 247 result lines and one EU-09 status-contract failure. The EU-09 failure did not reproduce when that test was run with its preceding canonical status test serially (**2 passed, 6.76 s**). Investigate if the serial full run reproduces. The Windows host, genuine MT5 evidence, and external PostgreSQL/live database remain outside this environment.

## Runtime-gate integrity and latest local verification — 2026-12-13

A source audit found that the runtime gate's L5 fallback was synthesizing a trained 70D model under the configured champion path. This violated artifact provenance: a subsequent L4 could mistake it for the real champion. The code now never writes the configured path. The default gate blocks at L4 with `MISSING_ARTIFACT`/exit 3 when no actual model is present. Tests may pass `--test-fixture-model` only to create a clearly identified deterministic test fixture under the disposable gate temp directory; JSON says `TEST_FIXTURE_CERTIFIED`, tier `test-fixture`, and model source `test_only_deterministic_fixture`. It is deleted on teardown and is not a production/champion verification. Earlier synthetic bytes in the `/var/tmp` diagnostic copy were removed; authoritative source tree model path remains absent.

The gate had also dropped the JSON body on HTTP 503, reporting health verdict `?` while the real health endpoint supplied top-level `DEGRADED`. Gate now preserves and validates status/verdict consistency. `tests/integration/test_runtime_gate_e2e.py` — **10 passed**, exit 0, 132.186 s. It includes default missing-artifact/no-mint assertion; full L0-L9 test-fixture run; model/feature, decision, health, shutdown, DB and zero-order invariants; and JSON stream handling. The gate used only its PAPER adapter; execution seam calls **0**.

`tests/integration/test_runtime_70d_contract_probe.py` — **5 passed, 1 explicit skip** in 7.695 s: configured private artifact absent, “NOT VERIFIED; no substitute model is generated.” Fixed the probe to count `feat_*` keys instead of treating every non-feature field as a fixed 6-key metadata set (the production record has the added `regime` metadata).

Latest static scan from local SSD after the gate edits: `ruff check`, `python -m compileall -q src tests tools scripts/windows/mt5_native_cert.py`, `git diff --check` — combined exit 0, **2.023 s**. Unrestricted mypy's last completed local-snapshot result remains 778 files/no issues (53.723 s) before the latest changes in `scripts/ci` and tests; rerun after code freeze.

Full pytest serial/verbose is currently active on the temporary SSD snapshot; item-level results are visible. There is no full total yet. The actual configured model is absent; its full champion checks remain NOT VERIFIED and block release even if the software-only test fixture certifies the composition.

### Serial full-suite follow-up — 2026-12-13

The verbose serial rerun collected **13,389** tests and is advancing through them; early CI tests passed, while two CLI journey tests have failed so far: `test_eu09_state_machine_is_advertised_for_automation` and `test_eu05_logs_command_reports_the_engine_log_root`. The run remains active to capture more results; **no final total or full-suite verdict yet**. A no-incremental mypy rerun timed out after 180 seconds and was terminated; that attempt is inconclusive, not a diagnostic failure. Ruff/compileall/`git diff --check` all passed again.

The current verbose serial full-suite run has progressed into phase-2 contract tests with named PASS/SKIP output. Missing external live database/PostgreSQL evidence is skipped explicitly. Direct CLI probes during diagnosis satisfy the status-axis and logs-root contract, but this does not erase the two failures observed earlier in the full run; capture pytest failure traces and rerun those tests in their serial module context after the full run.

### Serial run 2 termination and trace-driven regression fix — 2026-12-13

The verbose serial all-suite run returned results through about 6% (including many integration tests) but did not reach a test summary. It was killed with exit **137** while `test_default_gate_blocks_missing_model_without_minting_one` was waiting for a `runtime_gate.py --json --fast` child in uninterruptible `folio_wait_bit_common` on the JuiceFS-backed venv. The child was blocked for >4 minutes. The environment did not expose usable cgroup OOM counters, so the specific SIGKILL cause is unconfirmed. Do not label this run pass/fail total.

Failure captured from isolated full trace: `test_official_model_publish_download_install_ready` was denied by the actual fail-closed platform gate (`NOT_CONNECTED`). The test had omitted its account-authorization prerequisite after the production security gate was introduced. Fixed only the offline integration test: add an explicit local test-only authorization stub, assert it is called, and document that this stub proves no real entitlement. Production fail-closed gate remains unchanged. Isolated test exited 0 (**1 passed, 33.22 s**). The final Ruff cleanup after this run still needs a rerun.

The two initial CLI journey failures were not reproduced: module-only serial run **13 passed in 25.14 s**; `tests/ci` followed by that CLI module **175 passed in 36.51 s**. Their traces were not present before the all-suite parent was SIGKILLed, so they remain non-reproduced rather than definitively explained.

Earlier live-gate E2E selection: **10 passed** with explicit deterministic temp-only test model; configured production champion is absent and its independent test is explicitly skipped NOT VERIFIED. Next all-suite attempt will preserve coverage but run complete file lists in contiguous serial batches, isolating subprocess-heavy runtime-gate tests and writing a separate JUnit XML report per batch. No test will be excluded. Aggregate only after every listed test path exits and report every batch's counts, failures, and skips.
