# Milestone 1 — Consolidated Owner Action Request

**Status:** required before the remaining external/service-dependent cases can be verified. Do not paste passwords, tokens, account identifiers, or private signing keys into chat. Supply secrets only through the approved local secret store or protected runner environment. Provide model/data files through the approved artifact channel with provenance and hashes.

## 1. Disposable PostgreSQL for the 11 hygiene tests

Please provision an isolated, disposable PostgreSQL instance reachable from the test runner. The current local runner has only the PostgreSQL client (`psql`); it has no server/initdb/pg_ctl, Docker or Podman, no apt candidate for a server package, no elevated installation privileges, no DSN/password configured, and `127.0.0.1:55432` was previously connection-refused.

The hygiene module reads **`NSE_HYGIENE_TEST_URL`** (not `NSE_TEST_PG_DSN`); there is no password-bearing default DSN. Without the variable, its PostgreSQL cases skip and remain open. It requires the DSN database name to be exactly `nse_hygiene_test`, parses it with libpq rules, connects to the same server's `postgres` maintenance database, then drops/recreates only that fixed database and drops it at module teardown. Therefore:

- Use a disposable cluster and dedicated test role/database only; never point this variable at production or a shared database.
- Use the dedicated role `nse_hygiene`; it must be able to connect to `postgres` and create/drop only its dedicated `nse_hygiene_test` database (for example, the role owns the database and has `CREATEDB`).
- After independently confirming the endpoint is a disposable server, set `NSE_HYGIENE_TEST_DISPOSABLE=YES`; the fixture requires this explicit acknowledgement before destructive setup.
- Use a password-free DSN plus a protected `PGPASSFILE`/OS-backed secret; password-bearing DSNs are refused to avoid credential leakage. Example shape only: `NSE_HYGIENE_TEST_URL=postgresql://nse_hygiene@127.0.0.1:55432/nse_hygiene_test`. No password value should be placed in this document or chat.
- Supply the runner endpoint/port, PostgreSQL version, test role privileges, and an assurance that the target is disposable. Do not send credentials in the response.

After provisioning, run the 11 exact node IDs listed in `docs/MILESTONE1_OPEN_CASE_QUEUE.md` against that server and archive JUnit, server version, migration/schema state, transaction/rollback evidence, and logs. The module also contains a live-database refusal guard; keep it enabled.

## 2. Genuine pooled-provider test backend

The exact pooled-provider `[False]` test now requires the dedicated environment variable **`NSE_POOLED_PROVIDER_TEST_URL`**, explicit disposable-server acknowledgement `NSE_POOLED_PROVIDER_TEST_DISPOSABLE=YES`, dedicated role `nse_test`, and exact separate disposable database name `nse_pooled_test`. Without it, pytest marks this parameter **SKIPPED**, not PASS. With it, the test constructs a real `AuditRepository`, routes schema work through the `audit` fabric pooled provider, checks all eight extension columns, repeats `ensure_schema()` for idempotency, and proves duplicate-key batch rollback by confirming the first insert is absent after failure. Run this exact node in a fresh pytest process so process-global fabric state cannot be inherited from another DSN:

`tests/unit/test_trust_anchor_provider_portability.py::test_ensure_schema_no_longer_short_circuits_under_pooled_provider[False]`

Provide a **separate disposable PostgreSQL database/DSN** and permission for a test-only `audit` fabric domain to provision its read/write pools. A production DB or SQLite substitute is not acceptable. Use protected local environment/secret-store configuration or a protected `PGPASSFILE`; never paste secrets here. Record PostgreSQL version, pool/connection health, schema before/after, idempotency, rollback result, JUnit and exit status. This DSN/database must be separate from the hygiene module's destructive fixture.

## 3. Authentic production adviser bundle

Provide the authorized production package at the established project path or through the approved artifact channel:

- `artifacts/position_adviser/pos_adviser_1790954427.meta.json`
- Matching adviser weights/checkpoint and scaler
- Required manifest/signature and provenance metadata
- The approved verification/trust-root information needed to validate the package (not private signing keys)

The current workspace lacks these files, and exact-name searches in the connected Drive returned no candidates. Include source/version, cryptographic hashes/signature status, feature order and 12D dimension, class-head details, and tested Python/PyTorch/platform compatibility. Do not replace this package with a synthetic fixture.

## 4. Authentic M1 market data

Provide the real `data/raw/XAUUSD_M1.parquet` used to create the liquidity golden reference, via the approved data/artifact channel. Include its SHA-256, provenance/source, timezone/timestamp conventions, schema, and the applicable 70D/liquidity algorithm version. The workspace lacks the file and exact-name Drive search found no candidate. Do not regenerate synthetic prices or edit the golden expectation to force parity.

## 5. Windows / PowerShell runner

Provide access to a supported Windows runner with both Windows PowerShell (`powershell.exe`, 5.1) and `pwsh.exe` (PowerShell 7), plus the pinned project Python/test dependencies. The current Linux runner has neither shell. Run the exact test:

`tests/unit/test_frontend_release_validation.py::test_build_scripts_parse_in_windows_powershell_and_pwsh`

Archive runner/OS/shell versions, JUnit, captured parser results, and exit status. Linux shell parsing is not equivalent evidence.

## Secure local configuration summary

- **Can be configured locally:** disposable PostgreSQL DSNs and credentials (protected environment variables, OS-backed secret store, or mode-0600 `PGPASSFILE`); pooled fabric DSN/secret for a separate test database.
- **Must be delivered as verified files/artifacts:** signed adviser bundle and authentic M1 parquet. Environment variables cannot establish artifact provenance.
- **Must be supplied as runner access:** Windows/PowerShell worker. No secret is needed for the parser test.

## Current verification disposition

The connected Drive returned no exact or partial-name match for `pos_adviser` or `XAUUSD_M1`; local artifact paths are also absent. No PostgreSQL server binary/runtime, disposable DSN, Windows runner, authentic adviser package, or real M1 parquet is available in this workspace. These remain owner-side prerequisites, not passes. The immutable baseline remains intact; the current queue records 134 exact latest PASS mappings and 15 open cases (14 NOT_RETESTED, 1 SKIPPED).