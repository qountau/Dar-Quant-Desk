# SECTION 13 — DATABASE, STATE, EVENT HISTORY AND RECONCILIATION
## Defects, repairs and evidence register

Scope: schemas/migrations, transactions, persistence, event history, broker
catalogue state, signal/order/position records, risk reservations, agent
tasks, Grok metadata, model metadata, caches, state restoration, DB
failures, duplicate events, reconciliation. SHADOW/READ_ONLY throughout.

---

## CIRCLE 1 — SOURCE AND DESIGN AUDIT (2026-12-24)

### Persistence surface inventoried (source-read + executed probes)
Shared DB layer `src/nexus_scalp/database/` (12,556 lines; read
sqlite_session.py full, engine.py :1-120 + full def map, migration/,
fabric/durable_entry_counter.py :1-130 + :190-215 + def map,
adapters/database/executions_idempotency.py contract docstring,
dedup_guard def map); `application/live/multi_scanner.py` (696 lines —
catalogue lifecycle, read :130-168, :246-440, :620-656 in full);
`application/live/scanner_integration.py` (full, 217 lines);
`application/live_engine.py` scanner seam :2530-2600. Prior-section
evidence PRESERVED and cited where the store was audited there: trading-
floor tf_* store (S11), strategy_research registry/outbox (S12), order
manager + position lifecycle persistence and restart reconciliation
(S09/S10 suites), settings DB (S1), model registries (S06), Grok journal
secret-safety (S11/S12), logging redaction (observability/logging.py
:118-155 — centralized key-based + high-entropy redaction, read).

### Executed probes (disposable DBs, tmp dirs — isolated, labelled)
| Probe | Result |
|---|---|
| Migration engine on fresh disposable DB | 12 migrations applied to v13, checksummed history; second run DB_MIGRATION_NOT_REQUIRED; verify integrity=ok — forward-safe + idempotent VERIFIED |
| DurableEntryCounter reserve->accept->duplicate accept | second accept returns False; counts (1,1) — idempotent by request_id VERIFIED |
| Entry counter restart | counts survive process restart; crash BETWEEN reserve and accept leaves the reservation UNRESOLVED and visible (`unresolved()` returns it) — never silently expired; broker-history reconciliation source VERIFIED |
| Corrupt DB file (garbage bytes) | TradingFloorStore and DurableEntryCounter both fail LOUDLY at construction (`DatabaseError: file is not a database`) — fail-safe, no silent fresh DB |
| Sensitive data sweep | observability/logging.py centralized redaction present; grep of ai_providers/store, incidents/store, log_store, debug_snapshot: no unredacted api_key/bot_token/password literals found; Grok journal key-safety pinned in S11/S12 |

### Defects

## S13-1 (HIGH) — scanner/instrument-catalogue state is never persisted in production; no durable catalogue history

- **Evidence**: `MultiInstrumentScanner.save()/load()` exist
  (multi_scanner.py:625-654) and `build_scanner` calls
  `load("artifacts/scanner_registry.json")` at boot
  (scanner_integration.py:69-74) — but grep across `src/nexus_scalp`
  finds NO production caller of `save()`. The file is never written, so
  EVERY restart loses the per-instrument lifecycle state (states, specs,
  retirements) and the S03-E2 restore path is dead code in production.
  There is also NO durable history of catalogue changes (additions,
  retirements, reappearances, eligibility transitions) — only transient
  log lines. Registry entries themselves keep RETIRED symbols (never
  deleted — verified :352-361), so in-memory history is correct; it is
  the DURABILITY that is missing.
- **Acceptance violated**: "Restart restores/reconciles scanner ... state"
  and "Broker catalogue changes preserve history and current eligibility
  correctly" (durably, not only within one process).
- **Repair**: (a) the engine's scanner seam persists the registry after
  every govern_universe pass and on catalogue change (atomic write via
  tmp+rename, failure-isolated); (b) append-only catalogue history journal
  `artifacts/scanner_catalogue_history.jsonl` (env NEXUS_SCANNER_HISTORY)
  recording every lifecycle transition {ts, symbol, from, to, reason} via
  an on_transition hook on InstrumentState plus explicit add/retire/
  reappear/discover events — failure-isolated, never breaks scanning.
  **Status: REPAIRED (below).**

## S13-2 (MEDIUM, REPORT-ONLY — D-O5 addendum) — entry caps duplicated in the reservation layer

- **Evidence**: `database/fabric/durable_entry_counter.py:111-112`
  `reserve_entry(..., max_daily: int = 6, max_per_symbol: int = 2)`
  defaults, and its live caller `risk/live_portfolio_authority.py:661-668`
  passes `max_daily=DAILY_ENTRY_LIMIT, max_per_symbol=INSTRUMENT_ENTRY_LIMIT`
  (constants read below in this register's closure) — a FIFTH/SIXTH site
  carrying the 6/2 values (see S12 H-2 D-O5 consumer map: mandate.py live
  resolution 6/2, floor risk_agent 2/6, research RiskGuard 6/2/1
  validation-only, schema sri_consts 10,000/30/3 informational).
- **Action**: REPORTED WITH SOURCES, VALUES NOT CHANGED (standing rule —
  never silently change limits). Whether the caps should read from the
  single mandate resolver instead of module constants is part of the same
  owner decision (D-O5).

### C1 decision
CONTINUE -> repair S13-1; S13-2 report-only. Clean-circle counter: 0/3.

## CIRCLES 2-3 — EXECUTED INTEGRATION + ATTACK EVIDENCE (2026-12-24)

### S13-1 repair (executed, verified)
- `InstrumentState.on_transition` hook (excluded from serialization) +
  `MultiInstrumentScanner.journal_transition()` — append-only
  `artifacts/scanner_catalogue_history.jsonl` (env NEXUS_SCANNER_HISTORY),
  every transition {ts_utc, symbol, from, to, reason}, failure-isolated.
- `save()` now atomic (tmp+rename); `_attach_hook` on every state created
  in discover() or restored by load().
- `live_engine._persist_scanner_registry()` called after boot govern and
  after every catalogue-change re-govern (source-pinned in tests).
- **Executed C2 lifecycle (disposable files)**: discover XAUUSD/EURUSDm/
  US30/XAGUSD -> EURUSDm BROKER_RESTRICTED -> save -> broker renames/
  removes/adds WHILE DOWN -> RESTART: load restored 4 instruments with
  EURUSDm=BROKER_RESTRICTED preserved -> re-discover: EURUSDm and XAGUSD
  RETIRED (journaled), GER40 added, journal 15 rows, retirement present in
  durable history. Catalogue churn never deletes registry entries and
  never touches stored floor records (pinned incl. tf_events survival).

### S13-3 (LOW) — fresh DB provisioning was silent — REPAIRED
- **Evidence (executed)**: constructing `TradingFloorStore` on a path
  with a missing parent directory silently created a fresh empty DB —
  a deleted/lost file is indistinguishable from fresh install at this
  layer, and §13 requires DB failures to fail "safely and explicitly".
  (Fresh-install bootstrap itself is deliberate — S11 bug298 — and stays.)
- **Repair**: construction now logs a WARNING "trading-floor DB provisioned
  NEW (path=...) — no prior state present ..." and records a durable
  `db_provisioned` tf_events row on FIRST creation only (restart never
  re-provisions — pinned). No behavior change; ruff clean.
- **Status: REPAIRED.**

### C3 attack battery (executed, disposable DBs)
| Attack | Result |
|---|---|
| Partial commit: exception mid-transaction | session() rollback -> 0 rows, no partial state |
| DB outage: missing directory path | provisioning now EXPLICIT (WARN + durable event) — S13-3 |
| Corrupt DB file (garbage bytes) | loud `DatabaseError` at construction (floor store AND entry counter) — never a silent fresh DB |
| Lock contention (EXCLUSIVE lock held, 200ms busy_timeout) | loud `sqlite3.OperationalError`, no silent write loss |
| Duplicate event ingestion | executions dedup repair collapses redeliveries non-destructively (survivor=lowest id, losers archived verbatim w/ reason, unique index restored); duplicate broker accept returns False, counts stay (1,1) |
| Out-of-order/replay: reserve AFTER accept | `(False,'request_already_accepted')`, counts remain (1,1) |
| Crash between reserve and accept | reservation UNRESOLVED and visible after restart — never silently expired; definitive reject releases it |
| Tampered migration history (checksum edit) | `DB_BLOCKED` + `MIGRATION_TAMPERED — historical migration checksum mismatch` — fail-closed, no migration applied |
| Corrupt scanner registry file | load()=0 honest miss -> re-discover path (never fabricated state) |
| Sensitive data in stored state | key-based + high-entropy redaction verified executed (api_key -> [REDACTED_SECRET]; benign `author` not over-redacted); floor DB byte-scan: no XAI_API_KEY/Bearer material |

### Acceptance criteria (§13)
| # | Criterion | Verdict |
|---|---|---|
| 1 | Forward-safe schema/migrations tested on disposable DB | VERIFIED (executed: apply/idempotent re-run/checksummed history/tamper -> DB_BLOCKED) |
| 2 | Transactions protect reservations/event ingestion/task/lifecycle updates | VERIFIED (BEGIN IMMEDIATE reservations, session() commit-or-rollback, dedup identity indexes; prior S09/S10/S11 store evidence preserved) |
| 3 | Catalogue changes preserve history + current eligibility | VERIFIED after S13-1 (durable journal + retirement retention, executed) |
| 4 | Restart restores/reconciles scanner/risk/position/order/agent/research state | VERIFIED in this environment (scanner registry restore executed; entry-reservation restart+unresolved executed; OM/position/paper-state/research-worker restart via preserved S09/S10/S11 suites in gate) — broker-side reconciliation against a REAL MT5 terminal BLOCKED here |
| 5 | Duplicate/out-of-order events idempotent | VERIFIED (executed battery above) |
| 6 | DB outage/corruption/lock/partial failures fail safe | VERIFIED (executed; S13-3 repaired the one silent path) |
| 7 | Sensitive Grok/API/account data not exposed in stored logs/dashboards | VERIFIED in this environment (redaction executed; byte-scan; Grok journal key-safety pinned S11/S12; dashboards read redacted snapshots only) |

### FINAL GATE — THREE CONSECUTIVE CLEAN CIRCLES (counter was reset after repairs)
Gate = 22 files (`/home/user/tmp/s13_gate_files.txt`: new section13 suite
+ scanner/universe suites + database migrations/dedup/log-store suites +
  reconciliation/restart suites + S09/S10 order/position lifecycle +
  trading-floor agents + learning-restart + acid-worker survival):
- Circle 1: 306 passed, 9 skipped (pre-existing env skips: PostgreSQL arms etc.) + fast_suite 311 passed, 2 skipped
- Circle 2: 306 passed, 9 skipped + fast_suite 311 passed, 2 skipped
- Circle 3: 306 passed, 9 skipped + fast_suite 311 passed, 2 skipped

New pin suite: `tests/unit/test_section13_state_reconciliation.py`
(19 pins, green). ruff clean on all touched files. HEAD c214c77 — no
commits/pushes; SHADOW/READ_ONLY; no orders placed.

### Honest boundary (PARTIALLY VERIFIED)
Everything above is verified against DISPOSABLE SQLite databases and the
project's real stores/engines in this environment. BLOCKED here (not
claimed): PostgreSQL arms of the dedup/upsert suites (NSE_PG_TEST_URL
not configured — the fabric's PostgreSQL planes remain UNVERIFIED
externally); restart reconciliation against a REAL broker terminal
(MT5_NOT_CONNECTED); multi-process lock contention on production
filesystems (simulated in-process only). S13-2 (entry-cap duplication,
durable_entry_counter.py:111-112 + live_portfolio_authority.py:39-40
DAILY_ENTRY_LIMIT=6/INSTRUMENT_ENTRY_LIMIT=2) is REPORTED for the owner
as a D-O5 addendum — no limit values changed.

---

# FRESH STANDALONE PASS (2026-12-24, owner mandate re-issue)

Owner re-issued the full standalone Section 13 mandate (self-contained,
three-circle method, strict reset rule). Per the S06 fresh-pass precedent,
prior evidence above was PRESERVED and the audit was re-run independently
with the clean-circle counter reset to 0/3.

## Fresh Circle 1 — new ground inspected (complete reads unless noted)
State owners not deeply read in the first pass, now inspected source-first:
- `experience/ledger.py` (770 lines: :1-335 read in full — immutable
  decision rows, UNIQUE(idempotency_key) append-only outcomes, ON CONFLICT
  DO NOTHING, causality + no-fabrication guards, queued writes off the tick
  path, bounded retrieval) — design sound, executed below.
- `ai_providers/store.py` (402 lines: :1-142, :180-240, :331-396 read —
  provider-decision durability, retention prune, dashboard _shape()).
- `ai_providers/orchestrator.py` (:125-175 DecisionOutcome.to_dict,
  :505-545 _record) and `ai_providers/errors.py` (:94-130 redact()).
- `database/log_store.py` (targeted grep :6, :613-615, :939-945 — stored
  logs pass the pipeline's `_redact_sensitive_fields`; read paths re-mask).
- `database/upsert.py` (:1-40 contract — dialect-split upsert, conflict
  target validated against registered DDL).
- `research/worker.py` (:111-142 — restart-safe checkpoint load/save).
- `database/health.py` (:1-30 + def map — domain health/diagnostics).
- `incidents/store.py` (docstring/storage strategy :1-16 — governed
  migration tables, queued writer, no ad-hoc DDL).
Prior verified store evidence preserved and cited: audit repository/
executions idempotency, trading-floor store (S11), order manager (S09),
position lifecycle (S10), strategy-research registry (S12), model
registries (S06), settings (S1).

## Fresh-pass defect found and repaired

## S13-4 (MEDIUM) — provider-decision store persisted credential-shaped data verbatim — REPAIRED
- **Evidence (executed, before repair)**: `ProviderDecisionStore.record()`
  (`ai_providers/store.py:180-202`) stores `json.dumps(outcome)` VERBATIM
  in `payload` and the docstring promised "no secrets ... in payload"
  (:33-34) with NO enforcement at the boundary. Executed probe on a
  disposable DB: an outcome carrying `api_key: sk-live-SUPERSECRET...` and
  `error_text: Authorization: Bearer xai-...` was STORED VERBATIM
  (`SUPERSECRET in payload: True`, Bearer token stored: True); the
  dashboard `_shape()` (:331-396) passes the whole `evidence` dict through,
  so such a value would ALSO reach dashboards. Upstream construction is
  currently disciplined (`fallback_reason` built from error CATEGORIES
  only, orchestrator.py:415-422; adapter error bodies pre-redacted,
  errors.py:94-119) — the defect is the missing boundary enforcement
  (§13 acceptance 7: sensitive Grok/API data not exposed in stored logs
  or dashboards), one adapter bug away from a durable credential leak.
- **Root cause**: persistence relied solely on every upstream caller being
  permanently disciplined; no scrub at the durable boundary.
- **Repair**: `store.py` gains `_scrub_secrets()` — recursive, bounded,
  applied in `_row()` to the `payload` JSON and `fallback_reason`:
  dict keys with secret fragments (password/secret/api_key/authorization/
  bearer/credential/...) redacted ENTIRELY (benign look-alikes `author`,
  usage counters `prompt_tokens`/`total_tokens`/`token_bucket` excluded);
  string values lose token runs after `Bearer`/`sk-`/`xai-`/`XAI_API_KEY`
  markers (same algorithm as errors.redact, extended with the xai- prefix).
  Deliberately NOT the high-entropy catch-all: sha256 digests in evidence
  must survive byte-identical (pinned).
- **Tests added**: `TestS134ProviderStoreBoundaryScrub` (4 pins: secrets
  never reach the durable row; digests + usage counters survive
  byte-identical; dashboard read path clean; hostile nested outcome never
  raises and leaks nothing). Neighbouring suites re-run:
  test_ai_providers{,_persistence,_db_failure,_routes_persistence,
  _control_plane} = 129 passed — no regression. ruff clean.
- **Status: REPAIRED.**

## Fresh Circle 2 — executed integration evidence (disposable DBs)
- Experience ledger end-to-end against a REAL AuditRepository on a tmp
  audit.db: duplicate `record_experience` -> exactly 1 decision row
  (UNIQUE idempotency_key collapses replays at DB level); duplicate
  `record_outcome` (replayed broker close callback) -> exactly 1 outcome
  row (PnL can never double-count); `record_terminal_outcome` without a
  decision snapshot -> **False, refused with diagnostics** ("an outcome
  with no decision would fabricate evidence"); outcome timestamped BEFORE
  its decision -> **False, CAUSALITY_REJECTED**. All now pinned in
  `TestExperienceLedgerEventHistory` (4 pins).
- Scanner restart/durability, reservation restart/unresolved, migration
  disposable-DB behaviour, corrupt/locked-DB fail-safety, provider-store
  scrub: executed in this pass and preserved from the first pass above.

## Fresh Circle 3 — adversarial & regression (executed)
- Hostile provider-outcome shapes (nested dicts/lists/tuples, secret keys
  at depth, Bearer/xai- strings in free text) -> stored scrubbed, store
  never raises; evidence digests and token usage preserved byte-identical.
- Duplicate/out-of-order event battery: decisions, outcomes, reservations,
  executions, broker accepts — all idempotent or refused with reasons
  (executed, pinned).
- No regression: expanded gate below includes all neighbouring suites.

## FRESH-PASS FINAL GATE — 3/3 CONSECUTIVE CLEAN CIRCLES (counter reset
## to 0/3 after the S13-4 repair; pre-repair circles not counted)
Gate = 27 files (`/home/user/tmp/s13f_gate_files.txt`: section13 suite now
27 pins + scanner/universe + database migrations/dedup/log-store +
reconciliation/restart + S09/S10 order/position lifecycle + floor agents +
learning-restart + acid-worker survival + five ai_providers suites):
- Circle 1: 443 passed, 9 skipped (pre-existing env skips: PostgreSQL arms, champion artifact) + fast_suite 311 passed, 2 skipped
- Circle 2: 443 passed, 9 skipped + fast_suite 311 passed, 2 skipped
- Circle 3: 443 passed, 9 skipped + fast_suite 311 passed, 2 skipped

## Acceptance criteria (fresh verdicts)
| # | Criterion | Verdict |
|---|---|---|
| 1 | Forward-safe migrations on disposable DB | VERIFIED (executed) |
| 2 | Transactions protect reservations/ingestion/task/lifecycle | VERIFIED (executed + preserved S09/S10/S11 evidence in gate) |
| 3 | Catalogue changes preserve history + eligibility | VERIFIED (S13-1 repair, executed, pinned) |
| 4 | Restart restores/reconciles scanner/risk/position/order/agent/research | VERIFIED in this environment; REAL-broker-terminal reconciliation BLOCKED (MT5_NOT_CONNECTED) |
| 5 | Duplicate/out-of-order events idempotent | VERIFIED (executed across decisions/outcomes/reservations/executions/broker accepts, pinned) |
| 6 | DB outage/corruption/lock/partial failures fail safe | VERIFIED (executed; S13-3 repaired the one silent path) |
| 7 | Sensitive Grok/API/account data not exposed in stored logs/dashboards | VERIFIED after S13-4 (boundary scrub executed + pinned; log_store pipeline redaction source-verified :939-945 and suite-green; dashboards read the scrubbed payload) |

GRADE: **PARTIALLY VERIFIED** — all seven acceptance criteria verified
against the project's real stores/engines on disposable databases in this
environment. BLOCKED here and never claimed: PostgreSQL fabric planes
(NSE_PG_TEST_URL absent — 9 skips), reconciliation against a real MT5
terminal, production-filesystem multi-process locking (simulated).
S13-2 (entry-cap duplication) remains REPORT-ONLY for the owner under
D-O5 — no limit value changed. HEAD c214c77 — no commits/pushes, no
deploy, no LIVE, no orders; all work local; SHADOW/READ_ONLY preserved.
