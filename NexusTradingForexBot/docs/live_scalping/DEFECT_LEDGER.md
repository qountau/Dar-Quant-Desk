# DEFECT LEDGER — live-scalping branch (2026-12-21, uncommitted work)

| ID | Severity | Status | Defect | Evidence |
|---|---|---|---|---|
| DL-001 | P1 | **RESOLVED** | 5 legacy tests encoded cap-1 exposure semantics | Rebased to RGC-001 boundary (3 allowed / 4th blocks, engine-wide, delta-based for fixture independence) |
| DL-002 | P1 | OPEN (diagnosed) | **Paper fixture `_open_simulated_position` returns ticket=0 on repeat opens** — positions key on ticket 0 and overwrite each other; `close_position(0)` no-ops ("PAPER CLOSE FAILED (unknown ticket) ticket=0") | pytest log 2026-12-21 08:38; explains `test_duplicate_request_id_never_reaches_broker` (close no-ops → 2 positions remain) and residual `test_manual_close_tags` failure |
| DL-003 | P2 | OPEN | Shared fixture state across tests in `test_agent11/12_execution_forensic` (module-scoped paper) — order-dependent outcomes | `assert (5,0) == (3,0)` with3 opens; tests made delta-based to compensate |
| DL-004 | P2 | OPEN | **No request-id idempotency on the PRIMARY dispatch path** (`OrderManager.dispatch_order`); only hedge-path `execute_order` checks `_processed_orders` | `lifecycle/dispatch.py:189` guard exists only in `execute_order`; primary path can double-dispatch the same request_id. A clean fix is gated on DL-002 (shim attempt disturbed SAFE_MODE accounting via shared fixture; reverted) |
| DL-005 | P1 | **RESOLVED** | BUG-240 residue: exposure count read identity-filtered cache only — cross-symbol positions invisible to the engine-wide gate | `count_total_exposure` now sweeps broker truth and takes the MAX (fail-closed) |
| DL-006 | P1 | **RESOLVED** | Split-brain `MAX_TOTAL_EXPOSURE` (order_manager vs signals/policy both defined it) | Both now =3 per RGC-001; coupling test asserts equality |

## RGC-001 status
`MAX_TOTAL_EXPOSURE` 1→3 implemented in BOTH gates (order_manager.py + signals/policy.py);
decision record: docs/live_scalping/RISK_GOVERNANCE_DECISION_RECORD.md.
Suite state after this cycle: `test_multi_instrument_scanner.py` 6/6 ·
forensic files 37 passed / 2 failed (both residual failures = DL-002 fixture
defect, one pre-existing at baseline). Never marked PASS; fixtures are labeled
fixtures and never presented as broker activity.

| DL-009 | **RESOLVED (2026-12-21)** | Paper adapter SLTP/manual close race: check->remove->credit was not atomic (probe showed double TP_HIT credit driving balance -228k). Fixed with `self._close_lock` + conditional claim (`any(ticket)` verify-and-remove under lock) in BOTH the SLTP close block and `close_position` full-close branch; `_closed_tickets` persisted dedup retained. Regression: `tests/unit/test_paper_close_race.py` (24-thread hammer + sequential double-close). |
| DL-010 | **INFO (2026-12-21)** | 7 test files need optional deps `psycopg` (4) and `pynacl` (3) — dependency gap, not code defects. Installed in test env (`pip install psycopg[binary] pynacl`); Windows commissioning must include them in requirements. |

| DL-011 | **RESOLVED (2026-12-21)** | TEST-INFRA: concurrent pytest sessions sharing one TMPDIR destroy each other. pytest's numbered-basetemp cleanup removes basetemps >=3 sessions old at each new session start; concurrent streams (shards/one-off runs) then hit `FileNotFoundError` at autouse-fixture setup -> mass-ERROR cascades (1,079 errors traced to `test_70d_model_validation_task4.py`, which passes solo 18/16/0 in 11.6s). FIX: per-stream `--basetemp=/home/user/tmp/bt_<n>` in every parallel test recipe (no numbered rotation -> no cross-deletion). Documented in WINDOWS_COMMISSIONING test recipe. |

| DL-012 | **ENV-BLOCKED (2026-12-21)** | `test_acid_pg_write_rollback.py` (3 tests) requires a PostgreSQL SERVER; sandbox has psql client only. Classified ENV-BLOCKED, NOT defects — same expected status for `*_pg*`/`acid_pg*` files if they error. Windows/CI with a PG service must run them (see M-list). |

| DL-014 | **ENV-RESOLVED (2026-12-21)** | Sandbox test env lacked `pytest-asyncio` (repo requires it: requirements.txt:30 `pytest-asyncio==1.5.0`, pyproject `asyncio_mode=auto`). Symptom: every `async def` test failed/skipped with `PytestUnknownMarkWarning` (e.g. 12 spurious bug304 warm-shutdown failures that pass 22/22 once installed). Installed `psycopg[binary]`, `pynacl`, `pytest-asyncio` into the test env; full sweep re-run under the complete env for consistent evidence. |

| DL-015 | **ENV-RESOLVED (2026-12-21)** | `test_runtime_gate_e2e` (3 tests) root cause: /health returned `NOT READY` because the RUNTIME dependency-closure check requires EXACT requirements.txt pins (`fastapi==0.165.0`, `pyarrow==26.0.1` — sandbox had newer) and the DATA check wants the provisioned `data/raw/XAUUSD_M1.parquet` (protected artifact; absent here, never fabricated). After pin alignment /health reports `DEGRADED` (the gate's accepted legacy contract: 503+DEGRADED) -> `runtime_gate.py --test-fixture-model` = **TEST_FIXTURE_CERTIFIED, exit 0**, and the file runs **10/10 green**. The health check was telling the truth — no product defect. Full READY on the provisioned Windows box/CI (dataset present). |

| DL-016 | **ENV-RESOLVED (2026-12-21)** | `test_backup_retention_snapshot_sets.py::test_prune_keeps_a_fresh_set` = `OSError: [Errno 28] No space left on device` (writes a 757MB snapshot; sandbox disk hit 99% from stale pytest basetems). Freed ~7 GB; file 19/19 green. Not a product defect. |

| DL-017 | **RESOLVED (2026-12-21)** | `test_engine_mode_switch.py::test_handler_error_matrix` 401-instead-of-typed-503 under conftest: the module's `os.environ.setdefault("NSE_WEB_AUTH_TOKEN", ...)` is re-scoped by conftest's auth-session-isolation autouse fixture, so the hard-coded request header mismatched the effective token. Token now pinned inside the test's own `_loopback(monkeypatch)` scope. **4/4 green under BOTH run modes** (with conftest and `--noconftest`). Note: fastapi version (0.165 pin vs 0.168) is NOT a factor — verified against both. |

| DL-018 | **ENV-RESOLVED (2026-12-21)** | Gate-family root cause for `test_engine_cli_json_and_exit`: sandbox ran from source via relative PYTHONPATH, but the test spawns a subprocess at an arbitrary cwd — child import failed, empty stdout, JSON decode failure. ENV FIX = `pip install -e .` (the repo's documented install; the /health RUNTIME check demands it too). Also installed `pytest-xdist==3.8.0` (gate fast-suite `-n` workers). FULL gate family `test_cli_end_to_end.py` + `test_code_analyzer.py` + `test_check_local_gate.py` = **88/88 green**. |
