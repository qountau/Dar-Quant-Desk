# SECTION 15 — DASHBOARD, MONITORING, LOGGING AND REPORTING
## Defects, repairs and evidence register

Scope: dashboard/API data sources, polling/WS surfaces, catalogue
visibility, per-instrument state, agents, Grok connection/research
status, strategy candidates, signals, NO_TRADE reasons, risk, orders,
positions, models, MT5 connection, errors, audit history, 07:00 EAT
reporting. SHADOW/READ_ONLY throughout; no orders; no commits/pushes.

---

## CIRCLE 1 — SOURCE AUDIT (2026-12-24)

### Sources inspected (complete reads unless noted)
- `risk/time_policy.py` (FULL): canonical EAT day via
  `ZoneInfo("Africa/Dar_es_Salaam")` — previously used ONLY by the risk/
  reservation layers (eat_day callers: risk_agent, mandate config,
  durable_entry_counter, portfolio_guard, live_portfolio_authority),
  NEVER by reporting.
- `accounting/periods.py` (:96-158 + helpers): `period_bounds` — DAY
  floored to **UTC midnight** (`_floor_day` on UTC-normalized moment).
  `tests/unit/test_accounting_timezone.py` (10 tests) pins UTC as the
  canonical ACCOUNTING policy (BUG-070 chain).
- `reporting/engine.py` (:108-180): PerformanceReportEngine.generate uses
  `period_bounds(self.kind, moment)` — UTC day.
- `application/live/maintenance.py` (:30-60, :315-345, :460-530):
  daily Telegram performance summary gated by a **free-running 24h
  interval from process start** (`_last_daily_summary_time = 0.0`,
  `>= _daily_summary_interval_sec = 24*3600`, live_engine.py:703-704) —
  same pattern for the operational digest (:51-52, :325-328).
- Dashboard/API surface traced (source-read): `web/api_v1/multi_symbol.py`
  (FULL :31-140 — instrument counts come STRAIGHT from the scanner
  registry + last scan report, SECTION 03 E6; per-instrument rows merge
  scanner lifecycle states E2); `web/api_v1/signals.py` (DB-backed signal
  rows); `web/api_v1/positions.py` (:37-197, :487-495 — execution status,
  `_safe_mode` returns the configured mode or honest None, never a guessed
  badge); `web/debug_research_routes.py` (:1531-1765 — research registry/
  health/gates/events from persisted stores, "never fake timestamps"
  :1741); `web/agents_router.py` (:92 — agent health from the append-only
  tf_events journal, "never hardcoded health"); `reporting/
  operational_digest.py` (:1-58 — canonical sources only, missing inputs
  render "—"); `application/live_engine.py` maintenance attrs :703-704.
- Hardcoded/fake-indicator scan (executed grep across src/nexus_scalp/
  web/*.py): no fake fills, no decorative success, no invented market
  counts found; prior-section evidence preserved: S13 redaction at
  logging + provider-store boundaries, S14 token auth on every data/admin
  route (tokenless -> 401) + loopback CORS/bind defaults, S12 Grok status
  vocabulary (PROPOSED→…→REJECTED_WITH_REASON) + journal secret-safety,
  S10/S11 order/position lifecycle vocabulary.

### Defects

## S15-1 (HIGH) — the "daily report" was neither scheduled at 07:00 EAT nor bounded to the EAT day — REPAIRED
- **Evidence**: (a) schedule — maintenance.py:473 fired the daily Telegram
  summary when `now - _last_daily_summary_time >= 24h` with the timer
  starting at process boot (live_engine.py:703-704) — the send time
  drifted with process start and the phase RESET on every restart; no
  Africa/Dar_es_Salaam wall clock existed anywhere in the path. Same for
  the operational digest. (b) day boundary — `period_bounds(PeriodKind.DAY,
  at)` floors to UTC midnight (periods.py:114-134), so a trade closed at
  01:00 EAT (22:00 UTC previous day) was bucketed into the WRONG daily
  report. Mandate §5 "Daily report 07:00 EAT / Trading timezone
  Africa/Dar_es_Salaam" and §15 acceptance "The 07:00 report must use
  Africa/Dar_es_Salaam and the correct EAT day boundary" were both
  violated. (UTC stays canonical for ACCOUNTING — pinned by
  test_accounting_timezone.py; the mandate requirement is the REPORT.)
- **Root cause**: the reporting path predates the mandate's EAT
  requirements and was never migrated onto `risk/time_policy.py`.
- **Repair (additive, pinned UTC contract untouched)**:
  * `risk/time_policy.py`: `EAT_TZ`, `EAT_DAILY_REPORT_HOUR=7`,
    `eat_day_key()`, `daily_report_due(now, last_sent_eat_day)` — aware-
    only wall-clock gate, once per EAT day.
  * `accounting/periods.py`: `period_bounds(..., *, tz=None)` — OPTIONAL
    timezone bucketing: DAY/WEEK/MONTH/YEAR floored on the given zone's
    calendar, returned as aware-UTC interval, key = local date string.
    Default None keeps canonical UTC byte-identical.
  * `reporting/engine.py`: `PerformanceReportEngine(..., report_tz=None)`
    plumbed into generate() and the previous-period comparison.
  * `maintenance.py`: both the daily summary and the operational digest
    now fire through `_eat_report_due(marker)` (07:00 Africa/Dar_es_Salaam
    wall clock) with DURABLE per-EAT-day markers
    (`artifacts/daily_report_state.json`, env NEXUS_DAILY_REPORT_STATE,
    atomic tmp+rename, failure-isolated) — restart-safe, no duplicate
    sends, generation failure retries next cycle instead of skipping the
    day; the daily summary is generated with
    `report_tz="Africa/Dar_es_Salaam"`; legacy throttle attrs kept in sync.
- **Executed proof**: 06:59 EAT -> not due; 07:00 EAT -> due "2026-12-24";
  same EAT day re-check -> None (marker); next EAT day -> due; EAT bounds
  for 22:00 UTC Dec 23 = key 2026-12-24, interval [21:00Z Dec 23, 21:00Z
  Dec 24); UTC bounds for the same instant unchanged ("2026-12-23");
  167 accounting/reporting tests pass unmodified. **Status: REPAIRED.**

## S15-2 (LOW) — scanner class default capped the universe at 64, contradicting the documented mandate default 512 — REPAIRED
- **Evidence (executed)**: constructing `MultiInstrumentScanner(adapter)`
  directly and discovering a 512-symbol catalogue registered only **64**
  (`max_instruments: int = 64`, multi_scanner.py:207) while the documented
  contract says "the hard cap is multi_symbol.max_instruments
  (configurable, default 512)" (scanner_integration.py:50-54). Production
  build_scanner() overrides to 512, but any directly-constructed scanner
  silently truncated the universe — a static-list-style cap the mandate
  forbids, and dashboard "discovered" counts would disagree with the
  catalogue for such callers.
- **Repair**: class default aligned to 512 with a contract comment;
  explicitly-passed caps in tests/configs (8/32/3 etc.) untouched.
- **Proof**: 512-symbol discovery now registers exactly 512; all scanner/
  universe/catalogue suites green. **Status: REPAIRED.**

## CIRCLES 2-3 — EXECUTED RECONCILIATION + ATTACK EVIDENCE
| Probe (executed) | Result |
|---|---|
| Dashboard instrument totals vs scanner records (real endpoint, real scanner, 40-symbol catalogue) | API `scanner.states` == registry state histogram exactly; catalogue total = registry size (computed, never hardcoded) |
| Large catalogue (512 symbols) | histogram sums to exactly 512; default cap now 512 (S15-2) |
| API outage (engine absent) | explicit `RESOURCE_UNAVAILABLE / ENGINE_NOT_ATTACHED` error — never invented data |
| Stale data | fresh instrument: freshness_ts 0.0 / last_tick None — honestly empty, never shown fresh |
| Deceptive state transition (invented "DEFINITELY_TRADING_NOW") | rejected loudly (`ValueError: unknown instrument state`) |
| Unauthorized access | tokenless admin/dashboard calls -> 401 (agents router, real app instance) |
| Timezone boundaries | 06:59/07:00 EAT, once-per-EAT-day, restart-safe marker, EAT [21:00Z,21:00Z) day, UTC contract intact — all executed above |
| Mode badge honesty | `_safe_mode` returns configured "SHADOW" or None — executed, never a guessed LIVE |

## Acceptance criteria verdicts
| # | Criterion | Verdict |
|---|---|---|
| 1 | Dashboard instrument totals reconcile to catalogue + scanner records | VERIFIED (executed against the real endpoint + scanner registry) |
| 2 | Per-symbol/per-agent states update from genuine sources | VERIFIED (source-traced: scanner registry merge, tf_events journal health, DB-backed signals; executed spot checks) |
| 3 | Grok/strategy lifecycle statuses accurate, blocked/unverified distinguished | VERIFIED in this environment (debug_research_routes read persisted stores, "never fake timestamps"; S12 status-vocabulary pins green in gate; live Grok connectivity itself BLOCKED_MISSING_CREDENTIAL — surfaced honestly, not fabricated) |
| 4 | No hardcoded success/fake signal/fake fill/invented market count | VERIFIED (repo-wide executed scan clean; unknown instrument states rejected; honesty pins) |
| 5 | Signal/order/position status distinctions correct | VERIFIED (api_v1 signals vs execution_status vs positions surfaces source-traced; S09/S10 lifecycle suites preserved) |
| 6 | Timezone, daily report schedule, day boundaries tested | VERIFIED after S15-1 (executed, pinned) |
| 7 | Sensitive values redacted, unauthorized controls blocked | VERIFIED (S13/S14 pins green in gate + executed 401 probes) |

## FINAL GATE — THREE CONSECUTIVE CLEAN CIRCLES (counter reset to 0/3 after
## the S15-1 repair and again after the S15-2 repair; pre-repair circles
## never counted)
Gate = 18 files (`/home/user/tmp/s15_gate_files.txt`: new section15 suite
+ accounting core/timezone/PnL + performance-report intelligence +
evidence reporter + scanner/universe/catalogue-contract suites +
section13 + section14 + web auth/security + maintenance suites +
BUG-212 launcher boundary):
- Circle 1: 399 passed + fast_suite 311 passed, 2 skipped
- Circle 2: 399 passed + fast_suite 311 passed, 2 skipped
- Circle 3: 399 passed + fast_suite 311 passed, 2 skipped

New pin suite `tests/unit/test_section15_dashboard_reporting.py` (16
pins). ruff clean on all touched files. HEAD c214c77 — no commits/
pushes/deploy/LIVE/orders.

## Remaining limitations (honest boundary)
- BLOCKED here, never claimed: dashboard rendering against a REAL MT5
  broker catalogue (MT5_NOT_CONNECTED — reconciliation proven against the
  real endpoint + real scanner with labelled fixture catalogues); actual
  Telegram delivery of the 07:00 report (no bot token/network — the
  schedule/generation path is pinned, delivery itself not demonstrated);
  live Grok research status from real API calls (BLOCKED_MISSING_CREDENTIAL
  per S12 — surfaces show the honest blocked state).
- NOT VERIFIED: browser-side frontend assets/JS behavior (server-side
  contracts audited; no browser automation in this environment); Go API
  plane parity (bootstrapped only when toolchain present).
- Note: report generation with EAT bounds was proven at the engine/
  maintenance seam; full engine-runtime boot including the maintenance
  loop is covered by the maintenance suites in the gate, not by a live
  24h soak run.
