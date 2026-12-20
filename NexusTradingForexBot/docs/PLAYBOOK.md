# Dar Quant Desk — Operator Playbook (Target Workflow)

This runbook records the approved intended workflow. It is **not evidence that the application can perform these steps yet**; see `BUILD_LEDGER.md` and `TEST_REPORT.md`.

## First install and first start

1. Install the application locally on Windows 11 using the pinned, environment-compatible dependencies.
2. Start with execution mode `READ_ONLY`; do not arm live trading.
3. Open MT5 yourself and sign into the desired account. The application must not ask for or enter the broker password.
4. Start Dar Quant Desk and let it auto-discover only the selected/approved MT5 terminal.
5. Review broker, server, masked account identifier, account type, account currency and terminal path in the local dashboard.
6. Locally approve the account fingerprint only after review. In this build every newly discovered identity remains pending approval; any later mismatch keeps execution disarmed.
7. Confirm actual symbol inventory and exact aliases; resolve ambiguity explicitly.
8. Confirm account-equity-derived risk, broker sessions, symbol specs, spread/cost inputs, news provider freshness, and data timestamps.
9. Leave execution READ_ONLY until the required platform, risk, restart and broker-Demo acceptance tests are complete. The current Dar profile is SHADOW with live arming disabled; do not treat profile validation as readiness.

## Ordinary startup

- Start via the visible local shortcut/scripts; no hidden persistence.
- Verify the dashboard reports the approved account fingerprint, correct EAT/UTC clocks, healthy MT5, fresh quotes, database health, and READ_ONLY or explicitly disarmed mode.
- Restore bot-owned intents/positions and reconcile against the broker before allowing any later execution arming.
- Any unresolved order state, account mismatch, stale critical feed, failed risk-state restore, or security failure disables entries and requires the appropriate local review.

## During a trading session

- Agents produce structured proposals only.
- The central arbiter applies symbol/session/news/spread/cost/regime, correlation, leverage, margin, risk and daily limits.
- The intended single broker execution authority persists an order intent before dispatch and records exact broker responses. Current cross-process entry reservations persist, but the Dar LiveEngine does not yet compose the full authority/reconciliation workflow.
- After uncertain outcomes, query broker positions/orders/history and reconcile before any retry; do not infer success/failure from a timeout.
- Bot-owned stops remain server-side. Manual trades remain untouched unless separately approved.
- The operator can disarm execution at any time. Disarming blocks new entries and does not remove protective stops.

## Reporting

- Morning report scheduled for **07:00 Africa/Dar_es_Salaam**; up to three A+ candidates, including zero when none qualifies.
- Live-session alerts on connection, account, order, risk, stop, slippage and system-health events.
- End-of-day reporting uses the EAT calendar boundary and UTC-stored event timestamps.
- Research outputs identify source, retrieval/event timestamps, dataset ID and strategy version. Unknown values remain unknown; no fabricated data/results.

## Windows acceptance procedure (required before execution)

1. Run the read-only PowerShell verifier against an already-open terminal; record exact tool and terminal versions. This repository stage must not log in, launch/kill MT5, or submit orders.
2. Approve an account identity locally only after reviewing its broker/server/login/currency/terminal fingerprint; do not collect passwords or switch terminals.
3. Verify symbol aliases, account/tick freshness, and history-window coverage from real terminal evidence; failed queries are not empty results.
4. Complete deterministic tests for invalid stops/volume, stale evidence, unknown costs/session, risk snapshots, reservations, outcomes, restart and reconciliation.
5. Windows/MT5 evidence collection is currently NOT VERIFIED in the Linux development environment; no Demo fills or mutations are authorized by this stage.
6. Do not arm live mode. This workflow does not authorize LIVE; independent release criteria and explicit user authorization would be required later.

## Stop / recovery rules

- Account identity or server changed: disarm and request local reauthorization.
- Broker disconnected or quotes stale: block new entries; reconnect and reconcile before any resume.
- Unknown order outcome: mark `UNKNOWN`; reconcile; do not resend blindly.
- Daily or drawdown stop: block entries, alert, preserve protective stops and require the configured recovery process.
- Missing stop, unexpected position, corrupted risk state, or database/security failure: disarm immediately and require local review.
- PC is asleep/offline or MT5/internet is unavailable: agents cannot obtain new prices or enter new trades; no software claim of 24/7 availability overrides this physical limitation.

## Verification addendum — 2026-12-13 (current)

This remains a target workflow, not an authorization to trade. The Dar LiveEngine portfolio authority/reservation/reconciliation callbacks are now composed, and focused Linux tests pass, but the complete suite timed out with failures and Windows/MT5 verification has not been run. Do not arm or send orders. Keep the profile SHADOW/READ_ONLY and the live arming latch false; maintain broker mutation deny-all.

### Windows read-only verification (run only on the actual Windows/MT5 host)

1. Open MT5 yourself and sign in normally; leave the terminal running. Do not provide credentials to this application or test scripts. Confirm the correct account/terminal in the MT5 UI.
2. From PowerShell at the repository root, capture `git status --short`, then run `py -3.11 -m venv .venv` if needed and `.\.venv\Scripts\python.exe -m pip install -e ".[dev,postgres]"`. Install the repository's e2e extra and Chromium only if running browser E2E: `.\.venv\Scripts\python.exe -m pip install -e ".[e2e]"`; `.\.venv\Scripts\python.exe -m playwright install chromium`.
3. Run `.\.venv\Scripts\python.exe -m compileall -q src tests tools scripts/windows/mt5_native_cert.py`, then the focused suite: `.\.venv\Scripts\python.exe -m pytest -q tests/integration/test_live_portfolio_authority.py tests/unit/test_portfolio_guard.py tests/unit/test_dispatch_risk_gate.py tests/unit/test_local_execution_authorization.py tests/unit/test_gateway_e2e.py tests/unit/test_order_lifecycle.py`. Next run the complete `.\.venv\Scripts\python.exe -m pytest -q`. Record the exact exit code and summary; do not skip failing tests to claim a pass.
4. With the intended terminal already open, run `.\.venv\Scripts\python.exe scripts/windows/mt5_native_cert.py --terminal-path "C:\path\to\terminal64.exe" --history-years 1 --output artifacts\mt5-read-only-evidence.json`. The verifier attaches read-only; it must not launch/kill the terminal, log in, or invoke any trading API. Review sanitized identity, account/terminal consistency, query success, evidence timestamps/completeness and history reconciliation; treat any mismatch or missing/stale evidence as BLOCKED.
5. Confirm the emitted report states `broker_mutations_permitted: false`, runtime is SHADOW/READ_ONLY, `execution.live_arming_enabled` remains false, and the deny-all mutation guard is still active. Do not execute a demo/live order-send test. Attach sanitized evidence and exact tool versions to the records; do not include secrets or full account identifiers.

### Current release lock — 2026-12-13

The latest full repository suite did not complete; Windows/MT5 and live PostgreSQL verification remain outstanding. The runbook is not permission to enable execution. Preserve SHADOW/READ_ONLY, false live-arming latch, and broker mutation deny-all. No order was sent. Actual execution and scalping latency must not be presented as enabled or verified until the release gates and authorized Windows/MT5 validation described above have genuinely passed.

The request for eventual live scalping execution is acknowledged; this build does not turn it on. No broker order was sent and no latency/fill claim is certified. Keep the release lock in place until full verification on the actual Windows terminal and explicit release authorization.

## Verification continuation — 2026-12-13

**Phase-2 source boundary:** The suite command `./.venv/bin/pytest -q --durations=10 tests/contracts/phase2` completed with exit 0 in 101.451 s. Absent external live DB/data is explicitly skipped. For a genuine live readback, point `NSE_PHASE2_LIVE_AUDIT_DB` at the authorized read-only external audit DB; never use a test temporary DB or generated data as live evidence. The five earlier missing-row/schema failures were caused by resolving the wrong source and are not production findings.

**Full suite:** 13,389 tests collected in 190.90 s. `./.venv/bin/pytest -n 2 --max-worker-restart=0 -q --tb=short` was interrupted after approximately 7 minutes without progress/summary; earlier serial attempts timed out. No full pass/fail counts exist. Milestone 1 remains incomplete. Continue isolating slow collection/worker startup, then run the complete suite to an actual final summary. Do not exclude tests or weaken assertions.

**Windows read-only procedure (owner-host verification, not completed here):** From the repository root in PowerShell, inspect script help/source first. The actual checked-in parameters are: `install.ps1 [-BridgeOnly] [-SkipDependencyInstall]`, `start.ps1 [-Port]` (default 8765), `connect-mt5.ps1` (no parameters), `health-check.ps1` (inspect its declared parameters), and `verify-mt5-readonly.ps1 [-HistoryYears] [-TerminalPath] [-OutputPath]` (history defaults to zero years). These scripts do not accept `-WhatIf` or `-ReadOnly` on install/start/connect. To install dependencies only if an owner approves that local change, run `Set-ExecutionPolicy -Scope Process Bypass; .\scripts\windows\install.ps1`; otherwise, if already installed, do not reinstall. Open the intended MT5 terminal manually, then run `Set-ExecutionPolicy -Scope Process Bypass; .\scripts\windows\start.ps1; .\scripts\windows\health-check.ps1; .\scripts\windows\connect-mt5.ps1; .\scripts\windows\verify-mt5-readonly.ps1 -HistoryYears 0`. Stop immediately if health/read-only assertions fail. Confirm the bridge reports read-only and trading disabled; account identity is stable but redacted; startup does not launch/log in/switch terminal accounts; verification reads metadata/ticks only; live arming is false. Capture sanitized command output, OS/build and MT5 terminal/package versions, timestamps/time zone, account fingerprint hash (never login/server/password), exit codes, and any failure trace with secrets removed. Do not send demo or live orders. These are local read-only checks, not a request to arm. No such Windows evidence has been collected in this workspace.

No real orders have been submitted; fill latency and scalping performance are not measured or claimed. Genuine PostgreSQL/live data is unavailable and remains NOT VERIFIED.

## Runner bottleneck investigation — 2026-12-13

Root cause is not a pytest collection deadlock: all 13,389 tests collect. The workspace is JuiceFS-backed, with a 2-GiB mount cache while `.venv` is ~5.9 GiB (large NVIDIA/Torch/Triton trees). Process inspection caught read wait `folio_wait_bit_common`; `-q` also hid file/test names among a 13k denominator. Use an isolated local SSD snapshot (`/var/tmp`) for broad local checks in this environment, with no generated fixtures or fake data presented as production evidence. Keep source edits in the repository, then mirror the changed file(s) into the snapshot before a rerun.

Commands/results on snapshot: Ruff, compileall, `git diff --check` all PASS in one 3.260-second run. Unrestricted mypy: `PYTHONPATH=/var/tmp/mypy-site /home/user/NexusTradingForexBot/.venv/bin/python -m mypy --custom-typeshed-dir=/var/tmp/mypy-site/mypy/typeshed --no-incremental src` — 778 source files, no issues, 53.723 s. The custom typeshed avoids mypy's compiled package resolving to the mounted origin.

The current serial full-suite run is verbose and active; it must reach the pytest summary before full-suite totals can be stated. A discovered gateway parity failure was fixed by updating exact payload keys/assertions for `comment`; adapter parity passes. Earlier xdist EU-09 state-axis failure did not reproduce in a serial pair (2 passed); keep it under observation rather than muting it.

## Runtime model-artifact rule and gate commands — 2026-12-13

Never run the default runtime gate expecting it to create a champion. The default command must return **BLOCKED / exit 3** when `configs/base.yaml` references an absent configured model, and it must not write anything under `artifacts/models`. For local software-only full-chain tests, use the explicit `--test-fixture-model` option; it creates a deterministic test artifact only inside a disposable tempdir and reports `TEST_FIXTURE_CERTIFIED`, `tier=test-fixture`, `model_source=test_only_deterministic_fixture`. It is not a production/champion verification and is deleted at process teardown. Current E2E pytest fixture tests prove this distinction and zero broker execution calls.

Runtime-gate health report now retains a structured 503 `DEGRADED` body. Local test-only L0-L9 composition completed 10 passing test assertions; the actual 70D champion is absent, separately NOT VERIFIED. The 70D contract test reports an explicit skip with the exact missing path, not fabricated data. Full repository pytest is active with serial visible progress; final counts still pending.

### Latest full-suite evidence — 2026-12-13

A second verbose all-suite process reached approximately 6% then exited 137 while a runtime-gate child waited on a JuiceFS-backed Python environment; no final summary exists. An isolated model-distribution failure was a missing test-only platform-authorization prerequisite, now fixed without changing production authorization. The corrected isolated test passed before final Ruff cleanup; rerun it. The two CLI failures did not reproduce in the 13-test module or a serial `tests/ci` + CLI combination (175 passed). Next run every collected file in contiguous serial batches, with separate JUnit reports; do not exclude tests. Full verification remains INCOMPLETE.
