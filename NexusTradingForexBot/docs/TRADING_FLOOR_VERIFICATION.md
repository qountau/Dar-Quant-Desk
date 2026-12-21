# Trading Floor — Verification & Honesty Report (2026-12-21)

## 1. New / modified files
**New**
- `src/nexus_scalp/agents/` — contracts, store (SQLite), gateway (MT5/paper facade), ta.py,
  scanner_agent, analyst_agent, research_agent, risk_agent, executor_agent, monitor_agent,
  learning.py (daily-review), orchestrator.py
- `src/nexus_scalp/web/agents_router.py` — 17 authenticated `/api/agents/*` endpoints
- `src/nexus_scalp/cli/agents_commands.py` — `nexus agents daily-review|run-floor|status`
- `nexus-prototypes/src/lib/api.ts` — token helper (`X-NSE-Token`/Bearer, runtime token only)
- `tests/unit/test_trading_floor_agents.py` — 11 deterministic tests (all green)

**Modified**
- `src/nexus_scalp/web/server.py` — mounts agents router in `create_app` (never blocks boot)
- `src/nexus_scalp/cli/app_factory.py` — registers `nexus agents` command group
- `src/nexus_scalp/adapters/paper/paper_adapter.py` — **BUGFIX (multi-pair)**, see §6
- `src/nexus_scalp/market_data/paper_stress.py` — per-pair seed map (was: 1.08 for every FX pair)
- `nexus-prototypes/src/agents.ts, market.ts, prototypes/{AgentOps,MarketPanels,PrototypeD,E,S}.tsx`
  — every static `data/*.json` fetch replaced by authenticated `/api/...` calls

## 2. DB tables created (artifacts/trading_floor.db — never committed)
tf_events, tf_opportunities, tf_setups, tf_research, tf_risk_decisions, tf_orders,
tf_fills, tf_positions, tf_equity, tf_lessons, tf_rules, tf_daily_reviews, tf_agent_state

## 3. Endpoints (all token-authed; wrong/no token => HTTP 401/403)
`GET  /api/agents/mt5/health` `GET /api/agents/floor/overview` `POST /api/agents/floor/run`
`GET  /api/agents/scanner/opportunities` `GET /api/agents/analyst/setups`
`GET  /api/agents/research/context` `GET /api/agents/risk/checks` `POST /api/agents/risk/validate`
`GET  /api/agents/executor/orders` `GET /api/agents/executor/fills`
`GET  /api/agents/portfolio/summary` `GET /api/agents/learning/summary`
`GET  /api/agents/market/bars` `GET /api/agents/market/snapshot`
`GET  /api/agents/decisions/latest` `GET /api/agents/report/daily` `GET /api/agents/events`

Sample provenance (curl, 2026-12-21T00:29:50Z):
`{"ok":true,"source":"PAPER_SIM","generated_at":"2026-12-21T00:29:50+00:00","freshness_seconds":null,"data":...}`
Structured errors observed live: `MT5_NOT_CONNECTED` (default mode on non-Windows),
`NO_DATA` (learning before first review), `NEWS_NOT_INGESTED` (research), `NOT_APPROVED`
(executor blocks unapproved setups).

## 4. Daily learning job (`python -m nexus_scalp.cli.agents_commands daily-review`)
Real metrics computed from DB rows only:
`trades_total 4 · trades_closed 0 · win_rate_pct null · expectancy null · profit_factor null`
with the explicit note "NO_CLOSED_TRADES — outcome metrics stay null until fills close
(never invented)" and 1 lesson recorded. `GET /api/agents/learning/summary` afterwards
returns the same values from `tf_daily_reviews` (DB_RECORDED).

## 5. Dashboard Network-tab proof (Playwright capture, network_capture.json)
- 41 requests to `/api/agents/*`, ALL HTTP 200, each body carries source/generated_at.
- **0 fetches of `data/*.json`** (static snapshots retired).
- The only non-API request is the honest external Yahoo refresh attempt
  (`/yahoo-api/...`, degrades to WAITING_FOR_DATA when blocked).
- Risk gate proof: bad setup (R:R 0.11) => **REJECT** on `risk_reward` rule;
  sane setup => PASS_WITH_UNVERIFIED with sizing {lots 0.20, risk $25, stop 20p, RR 2.25}
  (leverage cap 2x binds; news blackout honestly NOT_VERIFIED until news ingested).

## 6. Engine bug found & fixed (multi-pair paper adapter)
`PaperMT5Adapter` served ONE shared price walk to every symbol (USDCAD quoted at gold
scale ~1518, XAUUSD walked negative) and missing seed baselines fell to a 2000.0
sentinel. Fixed: per-symbol price/step state, per-symbol deterministic bar walks
anchored to per-pair baselines (AUDUSD/USDCAD/USDCHF added), paper_stress per-pair
seed map. Regression test `test_paper_adapter_multi_pair_isolation` green.

## 7. Honesty matrix
FULLY REAL (computed from live inputs/DB):
- agent pipeline, risk gate math (mandate: 0.25%/1%/5%/2x/3/2-per-day), sizing
  (min(risk, leverage), floored 0.01), scanner/analyst metrics over real bars,
  learning metrics over recorded rows, provenance envelopes, auth.

DEPENDS ON OWNER CONFIG (explicitly labelled when absent):
- MT5 terminal connection (Windows) — until then `MT5_NOT_CONNECTED`, engine stays
  PAPER/SHADOW, `live_arming_enabled=false`.
- LLM provider key — analyst runs deterministic TA and reports
  `AI_PROVIDER_NOT_CONFIGURED`.
- News source — research reports `NEWS_NOT_INGESTED`; blackout rule NOT_VERIFIED.

NOT DONE / KNOWN GAPS (loop continues):
- Yahoo `/yahoo-api` proxy route is engine-side; browser fetch may be CORS-blocked
  (already degrades to WAITING_FOR_DATA).
- Paper persistence "symbol mismatch" log quirk (state file single-symbol keyed).
- UI is functional-verification styling; the advanced reference-visual (mascot trading
  floor) is a later visual pass.
- No live broker execution by design (mission: out of scope).

Tests: `python -m pytest tests/unit/test_trading_floor_agents.py --noconftest` => 11 passed.
