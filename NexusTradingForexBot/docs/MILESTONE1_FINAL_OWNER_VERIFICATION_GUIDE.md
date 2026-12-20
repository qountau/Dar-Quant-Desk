# DAR Quant Desk — Milestone 1 Final Owner Verification Guide

**Current state: MILESTONE 1 INCOMPLETE.** This guide is for the five remaining owner/environment-dependent verification areas. It does not authorize production access, trading, deployment, or a Milestone 2 start.

## Safety rules — read first

- Use disposable, isolated resources only. **Never use a production/shared database** for any test below.
- Keep the application in **SHADOW/READ_ONLY**, `live_arming_enabled=false`, real broker mutations deny-all, and the spread cap fail-closed at zero.
- Do not submit, modify, or cancel real orders. Do not connect the test environment to an account that can place orders.
- Do not send passwords, tokens, private keys, account identifiers, or full secret-bearing DSNs in ChatGPT, email, logs, or source control. Set secrets only in a protected local environment/secret store or a restricted `PGPASSFILE`.
- Run commands from the repository root. Save logs/JUnit locally in a protected evidence directory. Before sharing, redact credentials, hostnames/account identifiers if sensitive, and any private artifact content. Never redact the test result, versions, hashes, or non-secret error summary.
- Do not change golden expected outputs, alter acceptance assertions to get a pass, or replace authentic data/checkpoints with fixtures.

## Status and exact outstanding cases

The immutable historical baseline remains **13,394 tests / 149 original non-pass cases**. Latest case mapping is **134 PASS / 14 NOT_RETESTED / 1 SKIPPED**. The following 15 are still open:

### A. Disposable PostgreSQL hygiene — 11 cases

- `tests/unit/test_db_hygiene_cleanup.py::test_dry_run_writes_nothing`
- `tests/unit/test_db_hygiene_cleanup.py::test_idempotent_second_run_deletes_nothing`
- `tests/unit/test_db_hygiene_cleanup.py::test_money_rows_never_touched`
- `tests/unit/test_db_hygiene_cleanup.py::test_news_children_reconcile_after_cleanup`
- `tests/unit/test_db_hygiene_cleanup.py::test_postcondition_failure_rolls_back`
- `tests/unit/test_db_hygiene_cleanup.py::test_r1a_byte_identical_duplicates`
- `tests/unit/test_db_hygiene_cleanup.py::test_r1b_retry_storm_collapse`
- `tests/unit/test_db_hygiene_cleanup.py::test_r2_reanalysis_duplicates`
- `tests/unit/test_db_hygiene_cleanup.py::test_r3_r7_tombstone_disjoint`
- `tests/unit/test_db_hygiene_cleanup.py::test_r4_runs_duplicates_and_empty`
- `tests/unit/test_db_hygiene_cleanup.py::test_r5_orphan_children`

### B. Windows PowerShell — 1 case

- `tests/unit/test_frontend_release_validation.py::test_build_scripts_parse_in_windows_powershell_and_pwsh`

### C. Authentic M1 liquidity golden parity — 1 case

- `tests/unit/test_liquidity_task02_integration.py::test_task02_15_golden_snapshot_parity`

### D. Authentic production adviser checkpoint — 1 case

- `tests/unit/test_position_adviser_324d_regression.py::test_production_checkpoint_is_12d`

### E. Genuine pooled-provider schema/write behavior — 1 case

- `tests/unit/test_trust_anchor_provider_portability.py::test_ensure_schema_no_longer_short_circuits_under_pooled_provider[False]`

The completed frozen 33-case assertion review is separate and remains complete. These owner checks do not reopen or change that review.

## Prepare an evidence folder

From the repository root, create a place to save only test evidence:

```sh
mkdir -p diagnostics/owner-m1-verification
```

Do not store passwords, `.pgpass` files, private keys, or full credential-bearing environment dumps in that folder. Each command below writes JUnit there. Keep the original JUnit privately; send only a reviewed/redacted copy through the organization-approved channel.

---

## A. Disposable PostgreSQL hygiene tests

### What is needed

- A supported **disposable PostgreSQL instance**, isolated from production/shared services.
- A dedicated database named exactly **`nse_hygiene_test`** and dedicated role **`nse_hygiene`**.
- The role must connect to the `postgres` maintenance database and create/drop only the dedicated test database.
- After independently confirming the server is disposable, set `NSE_HYGIENE_TEST_DISPOSABLE=YES`. The fixture refuses destructive setup without this explicit acknowledgement and rejects any role other than `nse_hygiene`. The test fixture drops/recreates `nse_hygiene_test` before the module and drops it again at teardown.
- The test uses `NSE_HYGIENE_TEST_URL`. It now refuses an empty DSN and rejects any database name other than `nse_hygiene_test`. It uses libpq parsing and a fixed SQL identifier rather than interpolating the DSN into SQL.

Do not point this at a production cluster—even if you create a database with the required name there. The endpoint itself must be a disposable server. Do not use SQLite as substitute evidence.

### Configure credentials securely

The DSN must not contain a password; the fixture rejects password-bearing DSNs to prevent credentials from leaking into test output. Use a protected password file. Example DSN shape only:

```text
postgresql://nse_hygiene@127.0.0.1:55432/nse_hygiene_test
```

On Linux/macOS, put the matching credential in a local `.pgpass`/custom passfile with owner-only permissions, then set:

```sh
export PGPASSFILE="$HOME/.pgpass-m1-hygiene"
chmod 600 "$PGPASSFILE"
# Set YES only after independently confirming this is an isolated disposable server.
export NSE_HYGIENE_TEST_DISPOSABLE=YES
export NSE_HYGIENE_TEST_URL='postgresql://nse_hygiene@127.0.0.1:55432/nse_hygiene_test'
```

The password-file record format is `host:port:database:username:password`. Because the fixture connects to both `nse_hygiene_test` and the maintenance database `postgres`, make sure the protected passfile authorizes both database names (or uses a narrowly scoped `*` database entry for that host/role). Create it locally using the organization’s secret-handling procedure; do not paste the password into this guide, ChatGPT, shell history, or a shared log. On Windows, use a local passfile with restrictive ACLs or an approved OS-backed secret mechanism; do not place the password in the DSN.

Before running pytest, confirm the target without printing secrets:

```sh
psql "$NSE_HYGIENE_TEST_URL" -X -Atqc "SELECT current_database(), version();"
```

The database name must be `nse_hygiene_test`; independently confirm with the resource owner that the server is disposable. The fixture’s recreate/drop behavior is intentionally destructive to that database.

### Exact command

Run the 11 exact nodes in a fresh process:

```sh
./.venv/bin/python -m pytest -q \
  tests/unit/test_db_hygiene_cleanup.py::test_dry_run_writes_nothing \
  tests/unit/test_db_hygiene_cleanup.py::test_idempotent_second_run_deletes_nothing \
  tests/unit/test_db_hygiene_cleanup.py::test_money_rows_never_touched \
  tests/unit/test_db_hygiene_cleanup.py::test_news_children_reconcile_after_cleanup \
  tests/unit/test_db_hygiene_cleanup.py::test_postcondition_failure_rolls_back \
  tests/unit/test_db_hygiene_cleanup.py::test_r1a_byte_identical_duplicates \
  tests/unit/test_db_hygiene_cleanup.py::test_r1b_retry_storm_collapse \
  tests/unit/test_db_hygiene_cleanup.py::test_r2_reanalysis_duplicates \
  tests/unit/test_db_hygiene_cleanup.py::test_r3_r7_tombstone_disjoint \
  tests/unit/test_db_hygiene_cleanup.py::test_r4_runs_duplicates_and_empty \
  tests/unit/test_db_hygiene_cleanup.py::test_r5_orphan_children \
  --junitxml=diagnostics/owner-m1-verification/postgres-hygiene.xml
```

### Expected result and failure meaning

Expected: **11 passed, 0 failed, 0 errors, 0 skipped**, exit code 0. A missing DSN now yields skips (not passes); connection, permission, DDL, transaction, rollback, or post-condition errors mean the requirement remains open. Preserve the live-database refusal guard. Do not “fix” a failed transaction assertion by changing the seeded expected rows.

Return the JUnit, PostgreSQL server version, confirmation the host/cluster/database are disposable, role privilege summary, schema/migration state, test command/exit code, and relevant rollback/idempotency logs. Do not return the password or a credential-bearing DSN.

---

## B. Windows PowerShell 5.1 and PowerShell 7

### What is needed

- A supported Windows machine/runner with both `powershell.exe` (Windows PowerShell 5.1) and `pwsh.exe` (PowerShell 7) available on PATH.
- Project-pinned Python and test dependencies installed in a virtual environment. No database or broker credential is needed.

Confirm both shells are installed and identify their versions:

```powershell
Get-Command powershell.exe, pwsh.exe | Select-Object Name, Source
powershell.exe -NoProfile -Command '$PSVersionTable.PSVersion.ToString()'
pwsh.exe -NoProfile -Command '$PSVersionTable.PSVersion.ToString()'
```

### Exact commands

Run once from Windows PowerShell 5.1 and once from PowerShell 7, with the repository root as the working directory and the project virtual environment active. The test itself parses both build scripts in both shells; the two invocations provide independent runner evidence.

PowerShell 5.1:

```powershell
Set-Location C:\path\to\NexusTradingForexBot
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
& '.\.venv\Scripts\python.exe' -m pytest -q `
  'tests/unit/test_frontend_release_validation.py::test_build_scripts_parse_in_windows_powershell_and_pwsh' `
  --junitxml='diagnostics/owner-m1-verification/windows-powershell-51.xml'
```

PowerShell 7:

```powershell
Set-Location C:\path\to\NexusTradingForexBot
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
& '.\.venv\Scripts\python.exe' -m pytest -q `
  'tests/unit/test_frontend_release_validation.py::test_build_scripts_parse_in_windows_powershell_and_pwsh' `
  --junitxml='diagnostics/owner-m1-verification/windows-pwsh-7.xml'
```

### Expected result and failure meaning

Expected: each invocation reports **1 passed**, exit code 0, with parser error count `0` for both scripts in both shells. Missing shell executables, parse errors, nonzero subprocess exit, or nonzero parser count are failures. A Linux shell parse is not equivalent and does not close this case.

Return both JUnit files, Windows version/build, Python version, both PowerShell versions, the non-secret parser results, and exit codes. Do not include machine usernames or private paths if those are sensitive.

---

## C. Authentic M1 liquidity golden parity

### Required file and provenance

Provide the authentic market file at:

```text
data/raw/XAUUSD_M1.parquet
```

The parity test reads the Parquet columns `time_utc`, `open`, `high`, `low`, `close`, and optional `tick_volume` (missing volume is treated as zero by the test). Timestamps are normalized to UTC. The golden reference is `tests/golden/liquidity_70d_reference.json`; it pins algorithm `scalp_liquidity_v1.0.0`, schema `scalp_liquidity_v1`, and dimension 60.

The file must be the authentic source used for the approved golden reference—not generated or synthetic prices. Alongside it, the owner must provide a provenance/manifest record containing source/provider, acquisition or export time, instrument, timeframe, coverage period, source timezone and conversion method, schema, any deduplication/gap treatment, SHA-256, and the approved algorithm/golden-reference version. Do not include broker credentials or account secrets in that record.

### Local validation and exact command

After securely placing the file, verify its hash against the owner-supplied manifest and inspect only its schema/row count locally. For example, from the project environment:

```powershell
@'
from pathlib import Path
import hashlib
import polars as pl
p = Path('data/raw/XAUUSD_M1.parquet')
print('exists:', p.is_file())
print('sha256:', hashlib.sha256(p.read_bytes()).hexdigest())
df = pl.scan_parquet(p)
print('schema:', df.collect_schema())
print('rows:', df.select(pl.len()).collect().item())
'@ | python -
```

Then run only the exact parity case:

```powershell
python -m pytest -q `
  'tests/unit/test_liquidity_task02_integration.py::test_task02_15_golden_snapshot_parity' `
  --junitxml='diagnostics/owner-m1-verification/liquidity-m1-golden.xml'
```

Expected: **1 passed**, exit code 0, with the vector samples recomputed exactly after the test’s six-decimal rounding. A skip means the file/golden reference is absent; a mismatch is a real discrepancy to investigate. Do not edit expected vectors to force parity.

Return the JUnit, SHA-256 and provenance record, schema/row-count output, test command/exit code, and a non-sensitive description of any mismatch. Share the market file only through the approved artifact channel.

---

## D. Authentic production adviser checkpoint

### Required package

Securely place the authorized production package under:

```text
artifacts/position_adviser/
  pos_adviser_1790954427.pt
  pos_adviser_1790954427.scaler.npz
  pos_adviser_1790954427.meta.json
```

The manifest must state the exact 12-field `feature_order`, `feature_dim: 12`, the SHA-256 of the weights and scaler, model identity/architecture, class/action metadata, and provenance. Provide the approved signature or trusted-channel verification record and trust-root identity separately. A private signing key is never required and must never be provided. Do not use a generated test fixture as production evidence.

Verify the delivered hashes against the manifest before running the test. The production test now checks that all three files exist, verifies the 12D field order and hash pins, and loads the actual checkpoint and scaler through `PositionAdviserService`; it requires the serving loader to report `integrity: verified`. It does not activate the adviser or place orders. Independently confirm that the artifact is authorized and authentic; matching hashes alone prove file consistency, not who produced it.

### Exact command

```sh
./.venv/bin/python -m pytest -q \
  tests/unit/test_position_adviser_324d_regression.py::test_production_checkpoint_is_12d \
  --junitxml=diagnostics/owner-m1-verification/adviser-production-package.xml
```

Expected: **1 passed**, exit code 0, package loader status OK, dimension 12, and integrity `verified`. Missing, malformed, mismatched, out-of-root, wrong-dimension, wrong-feature-order, or unverified package means failure/open—not a reason to weaken the loader.

Return the JUnit, redacted manifest fields, weights/scaler SHA-256 values, signature/trust-root verification result, feature order/dimension, class/action metadata, Python/PyTorch versions, and exit code. Keep the files in the approved artifact channel; do not attach confidential model weights to an unapproved message.

---

## E. Genuine pooled-provider write/schema verification

### What is needed

- A second, separate disposable PostgreSQL service/database named exactly **`nse_pooled_test`**, accessed with dedicated role **`nse_test`**. Do not reuse the hygiene database and never use production.
- After independently confirming the service is disposable, set `NSE_POOLED_PROVIDER_TEST_DISPOSABLE=YES`. The test refuses DB setup without this explicit acknowledgement and dedicated role.
- The `audit` fabric domain must be able to provision its genuine PostgreSQL read/write pools from this DSN in a fresh Python process.
- The test is wired to `NSE_POOLED_PROVIDER_TEST_URL`. If this variable is absent, the `[False]` parameter is skipped—not passed. A fake or unreachable DSN is not accepted.

Use a password-free DSN with a protected local `PGPASSFILE` or OS secret store, for example:

```text
postgresql://nse_test@127.0.0.1:55432/nse_pooled_test
```

Do not put a password in the URL. Confirm independently that the endpoint is a disposable PostgreSQL instance and that the test role is allowed to create the model registry extension schema plus the test probe table.

### Exact command

Set the environment securely in the local shell, then run only this exact node in a fresh process:

```sh
export PGPASSFILE="$HOME/.pgpass-m1-pooled"
chmod 600 "$PGPASSFILE"
# This must be a separate disposable service from the hygiene backend.
export NSE_POOLED_PROVIDER_TEST_DISPOSABLE=YES
export NSE_POOLED_PROVIDER_TEST_URL='postgresql://nse_test@127.0.0.1:55432/nse_pooled_test'
./.venv/bin/python -m pytest -q \
  'tests/unit/test_trust_anchor_provider_portability.py::test_ensure_schema_no_longer_short_circuits_under_pooled_provider[False]' \
  --junitxml=diagnostics/owner-m1-verification/pooled-provider.xml
```

Run in a fresh Python process so a process-global `audit` fabric pool cannot be inherited from another DSN. The test checks all eight lifecycle extension columns, repeats initialization to confirm no schema drift, and forces a duplicate-key batch failure to confirm the transaction rolls back the first insert. The verification read itself must not be degraded; an empty failure default is not rollback proof.

Expected: **1 passed**, exit code 0, all eight columns present, repeated schema unchanged, batch failure reported, and zero probe rows after rollback. If it skips, fails to connect, lacks a column, reports degraded reads, accepts the invalid batch, or leaves a row behind, the requirement remains open. Do not replace this with SQLite or a mocked provider.

Return the JUnit, PostgreSQL version, confirmation the endpoint/database are disposable, pool/connection health, schema before/after, idempotency and rollback results, command/exit code, and redacted error details. Never return the credential-bearing DSN or passfile contents.

---

## How to return verification evidence safely

1. Keep original test outputs in the protected local evidence directory.
2. For each area, provide the exact test identity, JUnit XML, command and exit code, environment/version facts, and required resource provenance listed above.
3. Redact passwords, tokens, private keys, passfile lines, credential-bearing connection strings, account IDs, and sensitive hostnames. Never redact pass/fail/skip, parser counts, hashes, schema/column results, or the relevant non-secret failure text.
4. Deliver authentic M1/adviser artifacts via the approved artifact channel, not ChatGPT. Do not paste secrets here.
5. A skip, unavailable resource, partial run, unrelated passing test, mock, fixture, or synthetic dataset remains **NOT VERIFIED**. The evidence will be reviewed and mapped to its exact open node before any status changes.

## Current project boundary

Until all five verification areas are genuinely accepted, retain **MILESTONE 1 INCOMPLETE**. Keep SHADOW/READ_ONLY, `live_arming_enabled=false`, deny-all real broker mutations, and zero spread cap fail-closed. No real orders, production database testing, GitHub push, deployment, or Milestone 2 work is authorized by this guide.

## Latest availability check (2026-12-13)

A current environment probe, narrow Google Drive/Gmail artifact search, and test collection were recorded in `docs/MILESTONE1_EXTERNAL_VERIFICATION_STATUS_2026-12-13.md`. Collection succeeded for the hygiene (14 collected), pooled-provider (9), and frontend-release (25) modules, but no external test body was executed. Both PostgreSQL DSNs and both explicit disposable-confirmation variables are unset; no local PostgreSQL server or container runtime is available; Windows PowerShell 5.1/7 are unavailable on this Linux runner; local and connected-app searches found no `data/raw/XAUUSD_M1.parquet` or production adviser package. These five areas remain **BLOCKED**, not passed. Do not treat collection-only output as acceptance evidence. Current destructive DB gates also require password-free DSNs, the documented dedicated roles, `..._DISPOSABLE=YES` after owner confirmation, and protected passfiles. Focused local guard regressions passed 5/5; a broad suite attempt was interrupted near 6% with no complete JUnit. The engineering disposition and exact test evidence are summarized in `docs/MILESTONE1_FINAL_ENGINEERING_REPORT.md`. Exact external resources and commands are unchanged above.
