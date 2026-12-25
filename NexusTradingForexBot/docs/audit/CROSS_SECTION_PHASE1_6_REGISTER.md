# PROGRAM-WIDE OWNER-DECISION RESOLUTION, PERSISTED-CONFIGURATION SAFETY REPAIR & CROSS-SECTION INTEGRATION AUDIT (Sections 02–17)
## Final register — Phases 1–6 (2026-12-24)

Repository: `/home/user/Dar-Quant-Desk/NexusTradingForexBot`
Revision: `c214c77cfc0c41da0b984fa1927036c1e6e285f5` + 130 uncommitted audit-repair
files (S02–S17 + this program). NO commit, push, deploy, LIVE activation or
broker order at any point. The approved risk mandate itself was NOT altered —
it is now ENFORCED.

## 1. Consolidated owner-decision register
`docs/audit/OWNER_DECISION_REGISTER.md` (113 lines, presented). Summary:

| ID | Issue | Status |
|---|---|---|
| D-O1 | S08-1: account-wide mandate admission gate unreachable; owner 64-hex digest required | **OPEN — owner** (agent must never mint the digest) |
| D-O2 | live.yaml 0.75%/trade bootstrap vs 0.25% mandate | **CLOSED** (Phase-2 enforcement + file aligned; owner may review) |
| D-O3 | allow_min_lot_risk_override=True vs mandate "must not override" | **CLOSED** (default flipped False + guard; owner may review) |
| D-O4 | repair template `mode: "LIVE"` vs never-default-LIVE test (pre-existing failing test, re-verified at HEAD `a55ede6`) | **OPEN — owner** (which rule wins) |
| D-O5 | competing entry caps 30/10,000 vs 6/2 (+RiskGuard 6/2/1, schema 10,000/30/3, exposure 1-vs-3, authority constants) | **OPEN — owner** (stricter 6/2 stays enforced, recorded; never loosened) |
| D-O6 | persisted config rehydrated without mandate floor | **CLOSED** (Phase-2 mechanism, below) |
| D-O7 | require_local_authorization default False + dual fingerprint schemes (12-hex vs 64-hex) | **OPEN — owner** (pair with D-O1) |
| D-O8 | audit-DB dual source of truth | **OPEN — owner** (LOW) |
| D-O9 | `.grok_stub` artifacts in repo root | OPEN — agent-repairable (LOW) |

Stricter-than-mandate divergences kept and recorded: drawdown 2.0 (base.yaml),
positions 2 (old live.yaml), entries 2/6 (mandate YAML), max_allowed_lots
3.0-vs-2.0 recorded.

## 2. Effective runtime risk configuration (executed 2026-12-24)
risk_per_trade 0.25% | daily loss 1.0% | drawdown 5.0% | aggregate open risk
0.75% | leverage 2.0× | positions 3 | entries 2/instrument + 6/EAT day
(stricter-wins vs table 30/10,000 — D-O5 recorded) | day
Africa/Dar_es_Salaam. Provenance per field printed by
`effective_mandate_report()` and exposed in `RuntimeConfigStore.diagnostics()`.

## 3. Before-and-after defect register (this program)
| Defect | Sev | Before | After |
|---|---|---|---|
| S17-2 / D-O6 mandate-violating persisted config silently rehydratable | HIGH | settings DB/YAML/env/web could install looser risk values; rehydrate unvalidated | **REPAIRED**: single mandate guard on ALL ingestion paths |
| D-O2 live.yaml 0.75 bootstrap | HIGH | 3× looser effective boot sizing | **REPAIRED**: guard + file aligned 0.25 + shipped-profile pin |
| D-O3 min-lot override default True | MED | micro accounts could exceed risk budget | **REPAIRED**: default False + guard + new mandate-default pins |
| S17-5 test suites rewrote the REAL `configs/live.yaml` boot profile (fixture "isolation" was a no-op; hotswitch e2e also projecting) | HIGH (config integrity) | every gate run clobbered the operator profile with test values (proven by hash bisection) | **REPAIRED**: one path resolver `live_yaml_projection_path()` (env `NEXUS_LIVE_YAML`), all 7 hard-coded writers converted, both polluting fixtures isolated, profile restored mandate-compliant, 3 regression pins |
| S17-1 / S17-3 (prior section) | — | — | preserved, still green in every circle below |

## 4. Exact files changed (this program, uncommitted)
Source: `src/nexus_scalp/configuration/mandate_guard.py` (NEW, 330 lines),
`src/nexus_scalp/configuration/config.py` (load_from_yaml enforcement;
min-lot default False), `src/nexus_scalp/configuration/runtime_config.py`
(bootstrap/update/rehydrate/set_many screening, two-mode refuse/substitute,
apply-report + diagnostics mandate exposure, `live_yaml_projection_path()`),
`src/nexus_scalp/settings/service.py` (deepest risk.* write chokepoint),
`src/nexus_scalp/web/server.py` + `src/nexus_scalp/web/diagnostics_state_routes.py`
(7 projection writers → the resolver), `configs/live.yaml` (local profile
restored mandate-compliant, PAPER; gitignored).
Tests NEW: `tests/unit/test_mandate_guard.py` (26), `tests/integration/test_phase2_persisted_config_safety.py` (13 incl. S17-2 attack regression + thread-storm + S17-5 pins).
Tests UPDATED (mandate enforcement changed pinned behaviour — strengthened,
never weakened; each documented in-file): test_runtime_config_partial_edit,
test_runtime_config_hot_reload, test_section8_risk_engine (report-only pin →
refuse-and-record contract), test_risk_engine, test_agent11_execution_risk_forensic,
test_runtime_config_api (looser POST now asserted REFUSED + safe POST applied),
test_bug543_live_yaml_schema, test_settings_subsystem_bug072,
test_system_integration_boundaries, test_download_ready_hotswitch_hotreload
(+live.yaml isolation).
Docs: `docs/audit/OWNER_DECISION_REGISTER.md`, this register.

## 5. Tests and actual results (junitxml-verified)
- Phase fallout repairs: 103/103 green; 175/175 green; 36/36 green; 44/44 green.
- **Phase-5 three consecutive clean circles** over the 44-file integration
  wave (mandate guard + phase2 + S17 chain/readiness + runtime gate e2e +
  smoke chain + hotswitch + closed loop + universe/scanner + sections 6/7/8/9/10/
  12/13/14 + launcher/authorization + providers + incidents + portability +
  recovery + recon + config suites):
  **circle 1: 749 tests, 0 failures, 20 skipped** (557 s) ·
  **circle 2: 749/0/20** (602 s) · **circle 3: 749/0/20** (573 s).
  Fast suite ×3: **313/0/2 each**. After EVERY circle: real `configs/live.yaml`
  byte-identical (sha256), user settings DB 0 rows. Skips (20) = PostgreSQL CI
  arms + Windows/artifact-conditional skips (environmental, printed in output).
- Disclosures: one wave attempt OOM-killed (rc=137) — re-run alone, recorded;
  the S17-5 defects were FOUND by these waves (twice failed before repair:
  749/2 → repaired → 749/0 ×3).

## 6. Cross-section integration map (Phase 3, evidence)
Broker catalogue→scanner→context→features→model/policy→risk→OrderManager→
execution gate→adapter→reconciliation→positions→persistence→dashboard:
production wiring verified (`live_engine.py:2543-2631` calls
`govern_universe`/`scan_and_feed`; `signals/policy.py:115-123` REQUIRES the
broker-resolved universe; runtime-gate subprocess chain
`execution_seam_calls==0`; sections 9/10/14 suites green). Research pipeline:
machinery connected offline (closed-loop stages 1–15, registry lifecycle
refusals pinned, candidate-rejection retention pinned); Grok + authentic MT5
historical data **BLOCKED (external)**. Verified bullets: no parallel engine
(shadow/release bootstrap = statistical/first-run helpers, not engines);
explicit per-instrument states incl. bad-symbol reasons; FX/metals/indices/
crypto admitted without arbitrary exclusions; model/provider unavailable →
fallback paths pinned; independent per-instrument contexts; central risk on
every entry (evaluate_proposal + kill switch + mandate guard); no signal
bypasses OrderManager/authorization (deny-all pins); SHADOW/unarmed LIVE
deny-all (chain + section14); candidates have NO code path to execution
authority (no live_arming/authorization references in research pipeline);
dashboard/runtime truth (health_runtime_truth, state reconciliation,
diagnostics now expose mandate state); restart/reconciliation preserve
decisions AND mandate-safe effective configuration (phase2 restart tests,
recon/restart suites).

## 7. Remaining blockers
EXTERNAL: MetaTrader 5 terminal/account (authentic catalogue/scanning/
execution/reconciliation); XAI_API_KEY (Grok). OWNER: D-O1, D-O4, D-O5, D-O7,
D-O8. LIMITATIONS: PG/Windows arms skipped; no coverage metrics; circles attest
the listed 44-file wave + fast suite, not the full 5,292-test manifest.

## 8. External verification requirements (unchanged)
Real MT5 terminal + authorized account for catalogue/scanning/order-path
verification; XAI_API_KEY (owner-supplied, never pasted in chat) for Grok;
both mandatory before any PASS release decision.

## 9. Updated section status
Sections 00–17: COMPLETED with preserved evidence (S17 3/3). This program
(Phases 1–6): **COMPLETE — 3/3 clean circles after latest changes.**
Overall grade: **PARTIALLY VERIFIED** (internal); external legs BLOCKED.

## 10. Release-readiness verdict
**BLOCKED (external verification missing).** Internal evidence: three clean
circles after the latest source changes, no unresolved Critical/High defect
(S17-2/D-O6/D-O2/D-O3/S17-5 all repaired and pinned), safety posture intact
(PAPER default, live_arming_enabled=False, broker mutations deny-all, mandate
enforced fail-closed everywhere, no order submitted, no push/deploy). Per the
owner's own criterion, full release readiness is NOT claimed while MT5 and
Grok verification are absent.
