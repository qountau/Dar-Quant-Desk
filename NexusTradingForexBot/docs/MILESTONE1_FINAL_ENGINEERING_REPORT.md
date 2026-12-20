# DAR Quant Desk — Milestone 1 Final Engineering Report

**Decision: MILESTONE 1 INCOMPLETE — NOT ACCEPTED.** This is the final independent-engineering disposition for the current workspace, separate from the still-required external acceptance evidence.

## 1. Frozen controlling evidence

The controlling records were not rewritten or recomputed:

- Immutable baseline: **13,394 tests / 149 original non-pass**.
- Original-case mapping: **134 PASS / 14 NOT_RETESTED / 1 SKIPPED**.
- Frozen assertion-contract review: **33/33 complete**; not reopened.
- Latest accepted follow-up reconciliation: **2,473 matched / 21 unmatched**.
- Adviser focused integrity and local 12D regressions: **44/44**, with production checkpoint case excluded.
- SQLite pooled-provider neighbor: **1/1**, not genuine pooled PostgreSQL evidence.

A local availability check and later focused tests are recorded as an addendum only. They were not added to the accepted reconciliation counts.

## 2. Independent engineering review: defects found and fixed

### Destructive PostgreSQL test harness safeguards

Review found that both DB test fixtures could make destructive changes based mainly on a database-name check, without a runtime confirmation that the endpoint was disposable. The hygiene fixture could also print a raw psycopg connection exception, which may contain DSN details.

Changes now in the test harnesses:

- Hygiene requires `NSE_HYGIENE_TEST_DISPOSABLE=YES`, exact database `nse_hygiene_test`, dedicated role `nse_hygiene`, and a password-free DSN. It uses a protected passfile, refuses the destructive fixture without explicit acknowledgement, and sanitizes connection failures.
- Pooled-provider verification requires `NSE_POOLED_PROVIDER_TEST_DISPOSABLE=YES`, a distinct exact database `nse_pooled_test`, dedicated role `nse_test`, and a password-free DSN. It continues to require an actual pooled write backend for its `[False]` branch.
- These flags are deliberate operator attestations, **not automatic proof** that a server is disposable. The resource owner must confirm the endpoint and privileges before setting them.

Focused evidence: Ruff clean and **5/5 passed** for the new local guards plus the SQLite `[True]` neighbor, in `diagnostics/milestone1-followup/external-db-safety-guards-current.xml`. The SQLite result is not PostgreSQL evidence.

### Adviser loading integrity

The adviser loader now hashes the exact weight/scaler byte buffers it deserializes, preventing a file swap between deserialization and verification from blessing different bytes. The existing integrity gate requires pins and feature-order compatibility. Focused local integrity/12D tests passed **44/44**; the production checkpoint node was excluded. No production artifact authenticity is claimed.

### Other areas reviewed

The independent pass reviewed the accessible local contracts for DB provider/hygiene setup, liquidity default and parity boundaries, adviser package loading, Windows parser test behavior, authorization/execution boundaries, and packaging/startup contracts. No additional independently reproducible implementation defect was confirmed in this bounded pass. That is **not** a claim that all integration paths work; the unavailable backends/artifacts and the incomplete broad suite remain unknowns.

## 3. Tests executed and evidence

| Test group | Result | Evidence / limitation |
|---|---:|---|
| DB hygiene / pooled safety guards + SQLite pooled neighbor | **5 passed** | `diagnostics/milestone1-followup/external-db-safety-guards-current.xml`; no PostgreSQL service used. |
| SHADOW/live-arming/deny-all execution, mandate, MT5 demo/read-only bridge, portfolio/risk and news contracts | **118 passed** | `diagnostics/milestone1-followup/final-safety-boundaries.xml`; executed in an isolated environment with `NSE_LIVE_ARMING_ENABLED=false`; no live credentials or broker services supplied. |
| Persistence, recovery, update lifecycle, audit logging and observability contracts | **216 passed** | `diagnostics/milestone1-followup/final-persistence-recovery-observability.xml`; isolated environment, no production DB or live services. |
| Go API packages | **passed** | `go test ./...` in `go-api/`, Go 1.27 toolchain auto-provisioned to `/tmp` with isolated HOME/GOPATH/GOMODCACHE/GOCACHE and no repository mutations beyond the reviewed version fallback fix. Initial run exposed `DefaultVersion` stale at 9.0.23 while `pyproject.toml` was 9.0.24; updated it to 9.0.24 and reran the full package suite successfully. |
| Adviser integrity + local 12D fixtures | **44 passed** | `diagnostics/milestone1-followup/adviser-integrity-byte-binding-current.xml`; production case excluded. |
| Config / DB / auth regressions | **110 passed, 5 skipped** | `diagnostics/milestone1-followup/independent-config-db-auth-regressions.xml`; secret-store and artifact-dependent skips are not passes. |
| Frontend release local contracts | **24 passed** | `diagnostics/milestone1-followup/frontend-release-local-contracts.xml`; Windows parser test excluded. |
| Adviser local fixture regressions | **14 passed** | `diagnostics/milestone1-followup/adviser-local-fixture-regressions.xml`; not production-package evidence. |
| Liquidity default neighbors | **162 passed, 3 skipped** (165 total) | `diagnostics/milestone1-followup/liquidity-runtime-default-neighbors-current-v2.xml`; no authentic M1 parity. |
| Repository validation after all current Python and Go changes | Repository-wide Ruff, `compileall -q src tests scripts`, and `git diff --check` passed | Rerun after the Go version-fallback correction. The `compileall` bytecode is under excluded `__pycache__` directories. |
| Current broad suite attempt | **INCOMPLETE — no usable aggregate** | Started an isolated-environment `pytest -q tests` run with all 15 open external nodes deselected. Stopped near 6% progress after about 10 minutes because the suite was progressing too slowly for a useful consolidated run. No complete JUnit was produced; it is not counted as pass, fail total, or baseline evidence. |

One initial focused command used a misspelled pytest node ID and exited 4 during collection; the corrected exact command ran and passed. It did not represent a test failure.

## 4. Defects still open / evidence still unavailable

No further local implementation defect is confirmed open from this bounded review. However, integration behavior remains **unverified**, and the 15 originally open acceptance cases remain open. The failed-to-complete broad test attempt is an additional validation limitation, not proof of a code defect.

| External requirement | Exact original case(s) | Status and unblocker |
|---|---|---|
| Disposable PostgreSQL hygiene | 11 nodes in `tests/unit/test_db_hygiene_cleanup.py` listed in `docs/MILESTONE1_FINAL_OWNER_VERIFICATION_GUIDE.md` | **BLOCKED.** Both hygiene DSN and disposable acknowledgement are unset; no PostgreSQL server is available. Need a genuinely disposable server, `nse_hygiene_test`, dedicated `nse_hygiene` role, password-free DSN plus protected passfile, and owner confirmation. Then run the exact 11-node command and require 11 passed. |
| Genuine pooled PostgreSQL | `tests/unit/test_trust_anchor_provider_portability.py::test_ensure_schema_no_longer_short_circuits_under_pooled_provider[False]` | **BLOCKED.** Need a separate disposable PostgreSQL backend, `nse_pooled_test`, dedicated `nse_test` role, configured genuine audit read/write pools, password-free DSN plus passfile, and the explicit acknowledgement. Run the exact node in a fresh process and capture provider identity, schema, idempotency and rollback results. |
| Windows PowerShell | `tests/unit/test_frontend_release_validation.py::test_build_scripts_parse_in_windows_powershell_and_pwsh` | **BLOCKED.** Need Windows with both PowerShell 5.1 and PowerShell 7; run once from each shell and return versions, parser results, exit codes and JUnit. |
| Authentic M1 liquidity | `tests/unit/test_liquidity_task02_integration.py::test_task02_15_golden_snapshot_parity` | **BLOCKED.** Need the authentic `data/raw/XAUUSD_M1.parquet` and source/provenance manifest (coverage, timestamp treatment, schema, SHA-256 and approved golden version). Do not synthesize or edit expected values. |
| Production adviser | `tests/unit/test_position_adviser_324d_regression.py::test_production_checkpoint_is_12d` | **BLOCKED.** Need authorized production weights, scaler and manifest under `artifacts/position_adviser/`, plus trusted provenance/signature record and hash pins. Local fixture results do not count. |

The local filesystem plus narrow Drive/Gmail searches found no matching M1 or adviser artifacts. No secrets or credential-bearing DSNs are requested in chat.

## 5. Work boundary

Runtime remains SHADOW/READ_ONLY, `live_arming_enabled=false`, real broker mutations deny-all, and zero spread cap fail-closed. No production database, real orders, GitHub push, deployment, or Milestone 2 work occurred.

**Acceptance is withheld until all original open cases and each external verification requirement have valid evidence and are accepted.**
