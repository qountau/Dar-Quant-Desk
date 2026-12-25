# SECTION 08 — RISK ENGINE AND ACCOUNT PROTECTION
## C1 closure log (2026-12-22)

**STATE: C1 CLOSED (3/3) · C2 CLOSED (3/3) · C3 CLOSED (3/3) — SECTION 08
CIRCLES COMPLETE.** No commits made (§7-8
SHADOW/READ_ONLY). Register: `docs/audit/section8/defects_and_repairs.md`.

### What closed C1

| ID | Sev | Outcome | Evidence |
|----|-----|---------|----------|
| S08-1 | HIGH | REPORTED + HARDENED | Mandate gate unreachable (`require_local_authorization` default False → authority None → dispatch gate fail-open = pinned legacy seam). Mechanical `[S08-MANDATE]` composition warning now names every uncovered invariant (aggregate 0.75% / 2x / 3 pos / EAT counters / concentration / durable ledger). Enablement = owner `authorization_mandate_digest` — NOT done here. |
| S08-2 | MEDIUM | REPAIRED + pinned | `build_runtime_configuration` records `mandate_divergences` (direction `LOOSER_THAN_MANDATE`/`STRICTER_THAN_MANDATE` + provenance) on every snapshot + WARNING log; values never changed (§5). |
| S08-3 | MEDIUM | REPAIRED + pinned | `SymbolInfo.currency_profit` (adapters ×6 fill from broker spec) + `currency_factor` on the sizing/reward law (`price x contract x factor`); empty/same = 1.0 legacy byte-compat; differing without factor = FAIL CLOSED `PROFIT_CURRENCY_CONVERSION_UNAVAILABLE`. Valuation doctrine's 20-41% proof is now repaired in the ENGINE, not just the research path. |
| S08-4 | LOW | REPAIRED | Dead `max_margin_volume` assignment removed (byte-identical ladder). |
| S08-5 | LOW | RECORDED (no change) | `concurrency_policy.py` unwired — recorded; DO NOT wire without need. |
| Limits | — | REPORTED (values unchanged) | Effective-limit table in register: risk 0.75% live.yaml:48 = 3× LOOSER than mandate 0.25 (REPAIR records it at runtime now); entries 6/2 stricter-than-30/10,000 (recorded in `mandate.py` too); positions 2 stricter; `allow_min_lot_risk_override=True` vs mandate `minimum_lot_must_not_override_risk_limit: true` = mismatch reported. |

### Verification

- New pins `tests/unit/test_section8_risk_engine.py` — **14 passed**: mandate
  stricter-wins + recorded divergences; LOOSER bootstrap recorded-not-changed;
  cross-asset sizing law (XAUUSD 0.07 / EURUSD 0.25 / US30 0.5 / BTCUSD 0.1
  exact; USDJPY pure law 0.25 @1/150 factor; CHF factor 0.20 = 20-41% proof
  corrected); fail-closed USDJPY without factor + legacy min-lot-reject
  documented; gold gate 0.07 lots byte-stable; margin/min-lot boundaries;
  mandate-gate boundaries 0.75% / 2x / 3 / 0.25% / 30 / 10,000; concurrent
  reservations cap-exact; counters + breaker identity across restart; daily
  loss 1% + strict EAT baseline blocking.
- Regression across every changed surface (7 batches): risk core 39 ✓ ·
  domain/sizing/concurrency/config 69 ✓ · policy family 60 ✓ ·
  adapters/config/execution 188+6sk ✓ · decision consumers + MT5 parity +
  dispatch halt 81 ✓ · paper suite 44+1sk ✓ · forensic/bridge 63 ✓ —
  **total 544 passed, 7 skipped** including the 14 pins. ruff: all changed
  files clean.

### Per-circle logs (identical focused suite)

| Circle | Command surface | Result |
|--------|-----------------|--------|
| 1 | section8 pins + risk_engine + portfolio_guard + circuit_breakers + dispatch_risk_gate + rejection_diagnostics | **53 passed** in 5.4s |
| 2 | (same) | **53 passed** in 5.9s |
| 3 | (same) | **53 passed** in 6.2s |

### Next (C2 → C3)

- C2: live inputs + contract-based integration — wire real adapter spec
  shapes (currency_profit present at boot), authority-install integration
  under `require_local_authorization: true` + digest (test-side fixture), boot
  report carrying `mandate_divergences`, dispatch↔counter integration
  (reserve → submit → record), and acceptance-shaped checks "unknown broker
  risk input must be rejected", "min lot must not override the risk limit".
- C3: stress — simultaneous signals vs entry caps, restart mid-day with open
  reservations, EAT day rollover, changing FX conversions mid-session, gaps
  and boundary spam.


---

## C2 closure log (2026-12-22) — contract-based integration on live inputs

Suite `tests/unit/test_section8_risk_integration.py` — **11 passed**. Wires
the REAL `LivePortfolioRiskAuthority` + REAL `LiveExecutionAuthorization` +
REAL `DurableEntryCounter` + REAL `portfolio_guard` + REAL
`DispatchEngine._final_entry_risk_check` over a deterministic fake read
adapter speaking the exact 9-callable broker-snapshot contract. Contract
truths pinned along the way: `account_fingerprint` requires terminal `path`
(identity not guessable); `REQUIRED_FX_PAIRS` = 9 pairs (EURUSD/GBPUSD/
USDJPY/USDCHF/AUDUSD/USDCAD/NZDUSD/GBPJPY/EURJPY — catalog mapping is
name+base+quote exact, ambiguous mapping denies); zero-spread Dar cap
(any positive spread denies; no threshold guessed); deny reasons verbatim
(`broker_session_closed_or_unknown`, `news_calendar_blocked_or_unavailable`,
`volatility_limit_missing_or_exceeded`,
`currency_concentration_limit_unapproved`,
`unresolved_entry_reservations_require_history_reconciliation`).

| Pin | Acceptance anchor | Result |
|-----|-------------------|--------|
| authority embeds mandate limits | 0.25/1/5/0.75/2/3 + 6/2 strict-wins entries | PASS |
| read-adapter contract | incomplete adapter → `RuntimeError` (fail closed) | PASS |
| identity gate | unapproved fingerprint → deny `account_identity_not_locally_approved` | PASS |
| market controls absent | production mode = `DENY_ALL`; injection is test-only (`ValueError` otherwise) | PASS |
| full gate + dispatch reservation | evaluate→reserve→record→restart: counts (1,1)→(2,2)→cap blocks 3rd; record never double-counts; fresh ledger sees (2,2) | PASS |
| unknown stop risk | `order_calc_profit_snapshot` unavailable → `broker_stop_risk_calculation_unavailable` | PASS |
| unprovable conversion | ZAR account (no graph route) → `account_currency_conversion_unavailable` | PASS |
| stale tick | 60s old → `stale_tick:*` deny | PASS |
| unresolved reservation | blocks new entries until outcome recorded (never silently expired) | PASS |
| min lot vs risk limit | `allow_min_lot_risk_override=False` → 0.0 `INSUFFICIENT_EQUITY_FOR_MIN_LOT` | PASS |
| margin provenance | `BROKER_NATIVE` / `FALLBACK_ESTIMATE` explicit; failure degrades, never claims exactness | PASS |

Regression after C2: 52 passed (C1 pins + risk_engine + dispatch gate +
agent6 execution contract). Lint clean.

### Per-circle logs (C2)

| Circle | Surface | Result |
|--------|---------|--------|
| 1 | integration + C1 pins + dispatch gate + portfolio guard + circuit breakers | **50 passed** in 7.0s |
| 2 | (same) | **50 passed** in 7.5s |
| 3 | (same) | **50 passed** in 7.4s |

### Next (C3 — stress)

Simultaneous signals vs entry caps under threads through the REAL authority;
restart mid-day with open reservations + reconciliation; EAT day rollover
(baseline + counters + breaker identity); changing FX conversions mid-session
(graph rates change → conversion decisions); gap/boundary spam on the
sizing ladders and mandate gate.


---

## C3 closure log (2026-12-23) — stress

Suite `tests/unit/test_section8_stress.py` — **11 passed** (includes 2
boundary pins + the S08-6 repair verification). Thread storms through the
REAL authority/dispatch/ledger; simulated EAT clocks; mutable FX evidence;
seeded adversarial numeric spam.

| Stress anchor | Result |
|---------------|--------|
| 12-thread simultaneous same-instrument storm | exactly 1 in-flight winner (unresolved-reservation serialization); counts (1,1) |
| resolved waves up to the cap | wave B exactly 1 more (count 2 = `INSTRUMENT_ENTRY_LIMIT`); cap-reached storm wins 0 |
| mixed 20-thread XAUUSD+EURUSD storm | exactly 1 account-wide in-flight reservation survives — instrument mix cannot bypass it |
| 24-thread counter storm, daily cap 6 | exactly 6 reserved — never more |
| restart mid-day, open reservation | blocks new entries (fail closed); broker history NO-FILL REJECTION (`NQ-` correlation, state 5) reconciles and lifts the block |
| restart, reservation FILLED in history (state 4 + deal) | imported as ACCEPTED, counted once, block lifts |
| EAT day rollover | day-2 counters (0,0); entries blocked `daily_equity_baseline_unavailable` until a genuine day-2 anchor; day-1 breaker identity REJECTED (`restore_anchors`); no cross-day carry |
| changing FX conversions mid-session | gold 2000->3000 flips allow->deny `gross_effective_leverage_limit_exceeded` (2.1x>2x); stop-risk conversion 22.4->300 flips to `individual_trade_risk_limit_exceeded`; 80 -> still denied — fresh evidence every evaluation, nothing cached |
| contract-spec boundary | `SymbolInfo`/`AccountInfo` reject non-physical data at construction (pydantic gt=0 / ge=0) — the FIRST fail-closed boundary |
| 400-draw sizing numeric spam (valid specs, garbage args) | zero crashes; volume always finite >= 0; SUCCESS implies 0 < volume <= volume_max |
| 300-draw guard evidence spam | zero crashes (post S08-6); every decision has reasons when denied |

**S08-6 (LOW, stress-found, REPAIRED)**: malformed evidence (None
exposures/equity) crashed the pure guard instead of denying — hardened to
deny `currency_exposure_unknown` / `invalid_equity` (register §S08-6).

Regression after C3: 84 passed (C1 + C2 + guard + dispatch gate + circuit
breakers + risk engine + agent6). Lint clean.

### Per-circle logs (C3)

| Circle | Surface | Result |
|--------|---------|--------|
| 1 | stress + C1 pins + C2 integration + guard + dispatch gate + circuit breakers | **61 passed** in 14.7s |
| 2 | (same) | **61 passed** in 14.5s |
| 3 | (same) | **61 passed** in 14.5s |

## Section 08 totals

- C1: 14 pins · C2: 11 pins · C3: 11 pins = **36 acceptance-anchored tests**
  (`test_section8_risk_engine.py`, `test_section8_risk_integration.py`,
  `test_section8_stress.py`).
- Defects: S08-1 REPORTED+HARDENED (High) · S08-2 REPAIRED · S08-3 REPAIRED ·
  S08-4 REPAIRED · S08-5 RECORDED · S08-6 REPAIRED (stress-found).
- Limit mismatches REPORTED with sources (values unchanged): risk 0.75%
  live.yaml:48 LOOSER 3x (runtime recording machine-readable), min-lot
  override default vs mandate, entries 6/2 stricter-than-table 30/10,000.
- 9/9 clean circles. SHADOW/READ_ONLY held throughout; no commits.
