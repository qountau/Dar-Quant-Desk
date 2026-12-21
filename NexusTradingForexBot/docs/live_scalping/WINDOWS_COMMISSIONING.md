# WINDOWS MT5 COMMISSIONING PACKAGE + DELIVERY (2026-12-21)

Branch `feature/live-scalping-runtime` (local commits only — NOT pushed, main
untouched). Run everything below on the owner's Windows machine with the MT5
terminal (Exness-MT5Trial9, account 477970701).

## A. Commissioning sequence (real MT5 — none of this ran in the sandbox)
0. Test recipe hygiene (DL-011): when running pytest in parallel streams, give
   EVERY stream its own `--basetemp=<dir>` — concurrent sessions sharing one
   TMPDIR delete each other's numbered basetems and cascade into mass
   `FileNotFoundError` setup errors. On small runners (<4 GB RAM) also run
   streams SEQUENTIALLY with `OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
   OPENBLAS_NUM_THREADS=1` — the 70d training tests spawn torch subprocesses
   and OOM-kill concurrent runs.
1. `git checkout feature/live-scalping-runtime` (after push) OR unzip the FULL
   package into `D:\Dar-Quant-Desk\`.
2. `.venv\Scripts\python -m pip install -r requirements.txt` (Python 3.11).
3. Start MT5 terminal, log into the demo account.
4. `set NEXUS_TF_MODE=paper` (default) → `nexus start` → verify
   `GET /api/engine/authorization` shows the account fingerprint observed.
5. Discovery dry-run: run `tests\unit\test_multi_instrument_scanner.py` with
   `NEXUS_PAPER_PERSIST=0`, then boot once and check the
   `[SCANNER] universe governed` log line — the discovered count must match the
   terminal's Market Watch (suffix 'm' symbols expected).
6. ONLY when the owner arms LIVE (mode LIVE + `live_arming_enabled: true` +
   `NEXUS_ALLOW_LIVE=1` + typed phrase) does OrderManager submit real orders.

## B. Real-MT5 test plan — BLOCKED items (cannot be verified in the sandbox)
| # | Test | Status |
|---|---|---|
| M1 | Real symbol catalogue enumeration (`symbols_get` vs Market Watch) | **BLOCKED** — needs live terminal |
| M2 | Broker suffix/alias resolution (XAUUSDm etc.) end-to-end ticks | **BLOCKED** |
| M3 | Per-instrument historical fetch (`get_rate_history`) quality report | **BLOCKED** |
| M4 | Tick-to-signal→risk→order→ack latency measurements on live ticks | **BLOCKED** (instruments present: `scan_cycle`/`pipeline_ms` metrics) |
| M5 | Partial fills + rejected-order handling against real broker responses | **BLOCKED** (paper fixture paths covered in unit tests) |
| M6 | Position reconciliation against broker statement | **BLOCKED** |
| M7 | LIVE arming with real account fingerprint bind | **BLOCKED** (gate matrix unit-tested) |
| M8 | Spread/commission/slippage cost capture for strategy validation | **BLOCKED** |

Fixtures in the test suite are labeled fixtures and are never presented as
broker activity. No live trading was verified in this development environment.

## C. Rollback procedure
1. `git checkout main` (or restore FULL zip contents over the branch tree).
2. Exposure invariant: restore `MAX_TOTAL_EXPOSURE = 1` in BOTH
   `src/nexus_scalp/execution/order_manager.py` and `src/nexus_scalp/signals/policy.py`
   (RGC-001 records the change; both gates read their own copy — keep equal).
3. Scanner interlink: the only runtime hook is
   `LiveEngine._service_pipeline_workers -> _multi_scanner_cycle` — deleting
   that one call reverts to single-symbol runtime with zero other changes.
4. Paper state: `NEXUS_PAPER_PERSIST=0` (tests) or delete
   `%USERPROFILE%\.nexusscalpengine\data\paper_state.json` for a clean sim.

## D. Safe integration instructions
- Merge order: branch → main ONLY after the owner runs section A + B on the
  Windows box and marks M1–M8 PASS/FAIL. The branch is self-contained; the
  runtime hook is one call (section C.3).
- Feature flags: nothing activates multi-instrument trading by itself — the
  universe expands at runtime but every proposal still passes the central
  RiskEngine + OrderManager + execution-mode/arming gates.

## E. Deliverable manifest (new/modified, this branch vs main)
```
NEW   docs/live_scalping/ROOT_CAUSE_REPORT.md
NEW   docs/live_scalping/RISK_GOVERNANCE_DECISION_RECORD.md
NEW   docs/live_scalping/DEFECT_LEDGER.md
NEW   docs/live_scalping/WINDOWS_COMMISSIONING.md
NEW   src/nexus_scalp/application/live/multi_scanner.py
NEW   src/nexus_scalp/application/live/scanner_integration.py
NEW   tests/unit/test_multi_instrument_scanner.py
NEW   tests/unit/test_scanner_engine_interlink.py
NEW   tests/unit/test_paper_close_race.py
NEW   tests/unit/test_live_runtime_scenarios.py
MOD   src/nexus_scalp/execution/order_manager.py      (RGC-001 cap 3 + BUG-240 sweep)
MOD   src/nexus_scalp/signals/policy.py               (RGC-001 cap 3)
MOD   src/nexus_scalp/application/live_engine.py       (_multi_scanner_cycle hook)
MOD   tests/unit/test_agent11_execution_risk_forensic.py (RGC-001 rebase + isolation)
MOD   tests/unit/test_agent12_execution_forensic.py       (RGC-001 rebase + isolation)
MOD   src/nexus_scalp/adapters/paper/paper_adapter.py     (DL-009 atomic close claim)
MOD   src/nexus_scalp/agents/gateway.py                  (DL-013 paper factory routing)
```

Mandatory-scenario coverage now in `test_live_runtime_scenarios.py` (6/6):
partial fills, rejected orders + execution-ledger evidence, SL/TP single-
credit, restart recovery (no double credit across restarts), scanner
transient-failure recovery, decision dedup + expiry/re-arm.

## F. Defect ledger summary (full: DEFECT_LEDGER.md)
Resolved: DL-001 (test rebase), DL-005 (BUG-240 sweep), DL-006 (split-brain cap).
Open: DL-004 (primary-path request-id idempotency), DL-009 (SLTP close race —
double-credit possible under concurrent evaluation; single-credit guard not
atomic), plus fixture observations DL-002/003 (isolated via
NEXUS_PAPER_PERSIST=0 seam; paper-state contamination across subsystems is
itself a product concern for long-running sims).

## G. Safety/risk audit (short form)
- All mandate limits unchanged except the AUTHORIZED RGC-001 exposure ceiling
  1→3 (= your approved max-3-positions mandate; both gates, one value, tested).
- LIVE arming gates intact and strictly stronger (added NEXUS_ALLOW_LIVE gate
  earlier this session); no auto-arm; PAPER default; no safety control removed.
- Nothing committed to main; no push; no secrets; no .db/.parquet/.venv/
  node_modules in the zips.
