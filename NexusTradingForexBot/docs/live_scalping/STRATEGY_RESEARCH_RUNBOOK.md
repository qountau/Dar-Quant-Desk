# Strategy Research Pipeline — Runbook (Mission 4)

How to run NexusTradingForexBot and oversee the new strategy-research features.

## 0. Get it

```bash
git clone https://github.com/qountau/Dar-Quant-Desk
cd Dar-Quant-Desk/NexusTradingForexBot
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .          # required: package + `nse`/`nexus` console scripts
```

Python 3.13. On Windows (MT5 machine) the same steps apply.

## 1. Run the project

```bash
nse run                   # engine + web dashboard (http://127.0.0.1:8080)
# or: python -m nexus_scalp.cli.main run --config configs/live.yaml
```

- First run: `nexus setup` (wizard) provisions `configs/live.yaml` and the web
  auth token if missing.
- Web auth token resolution order: `NSE_WEB_AUTH_TOKEN` env → secure secret
  store → launcher banner (127.0.0.1 only). Set your own:
  `export NSE_WEB_AUTH_TOKEN=...` (Windows: `set NSE_WEB_AUTH_TOKEN=...`).
- The engine is PAPER/SHADOW by default; live trading stays disabled until the
  5-gate "ARM LIVE" procedure (typed confirmation) — unchanged by this feature.

## 2. Oversee the strategy-research pipeline

### One-command demo (no MT5 needed — proves the whole chain)
```bash
python scripts/demo_strategy_research.py
```
It runs the REAL pipeline: ingestion (schema v2 + recorded v1 migration) →
registry → REAL ResearchAgent consumption → implementation artifact →
backtest dispatch → honest `BLOCKED_DATA_UNAVAILABLE:MT5_NOT_CONNECTED`
without authentic data. Prints the persisted status snapshot.

### Drop packages into the live pipeline
Copy any strategy package JSON (Grok output) into:
```
data/strategy_research/incoming/
```
The ResearchWorker tick (existing scheduler) drains it automatically —
ingest → research dispatch → backtest eligibility → status transitions.

### Watch it in the dashboard API (same server as the UI)
```bash
curl -H "Authorization: Bearer $NSE_WEB_AUTH_TOKEN" \
  http://127.0.0.1:8080/api/v1/research/strategy-pipeline/status
curl -H "Authorization: Bearer $NSE_WEB_AUTH_TOKEN" \
  http://127.0.0.1:8080/api/v1/research/strategy-pipeline/strategies
curl -H "Authorization: Bearer $NSE_WEB_AUTH_TOKEN" \
  http://127.0.0.1:8080/api/v1/research/strategy-pipeline/strategies/STRAT-2026-12-21-MOM001
```
Every value is read from the persisted registry DB / queue directories; an
unconfigured pipeline returns a structured 503 (`STRATEGY_RESEARCH_NOT_CONFIGURED`)
— never fabricated numbers.

### Where the state lives
- `data/strategy_research/incoming|claims|processed|rejected|dead_letter|archive/`
  (original bytes preserved under SHA-256 in `archive/`)
- `data/strategy_research/registry/strategies.db` — statuses, history, audit,
  dispatch outbox (SQLite; query with any SQLite client)
- Research agent consumption rows: trading-floor store `tf_research` table
  (`artifacts/trading_floor.db` or `NEXUS_TRADING_FLOOR_DB`)

## 3. Prove it (tests = evidence)
```bash
pytest tests/unit/test_strategy_research_pipeline.py -v   # 35: 30 areas + E2E + 3 proofs
pytest tests/unit/test_strategy_research_trigger.py -v    # Part-13 trigger
pytest tests/unit/test_api_v1_strategy_pipeline.py -v     # Part-14 dashboard
```
Proof 1: real ResearchAgent consumes the candidate (its own store rows).
Proof 2: prepared candidate reaches the real BacktestEngine (labeled fixture data).
Proof 3: CHAMPION / promotion bypasses rejected at the DB boundary.

## 4. Windows + MT5
Without MT5 every candidate honestly ends `BLOCKED_DATA_UNAVAILABLE` and stays
UNTESTED — that is the mandated behavior. With MT5 connected (Windows
commissioning per `docs/live_scalping/WINDOWS_COMMISSIONING.md`) the
backtest dispatch runs real authentic-data backtests; promotion still requires
owner approval (no auto-live, ever).

## 5. Safety invariants (unchanged)
- Risk mandate enforced (0.25%/trade, 1%/day, 5% DD, 0.75% open, 2× lev, 3 pos);
  `MAX_TOTAL_EXPOSURE` interim = 1 ("keep stricter until owner resolves").
- XAUUSD execution-disabled; live universe never auto-expands.
- The feature never places orders or bypasses RiskEngine/OrderManager.

## 6. Multi-instrument scanning (honesty)
The LIVE engine **does** run multi-instrument scanning: `live_engine.py`
`_multi_scanner_cycle` (called from `_service_pipeline_workers`) lazily builds
`MultiInstrumentScanner` from the broker catalogue and feeds **each eligible
symbol's tick through the real `_process_tick_pipeline`**
(`application/live/scanner_integration.py::scan_and_feed`) — the same
RiskEngine/OrderManager/SignalPolicy path as the primary symbol. What bounds
it in practice: (1) broker-catalogue discovery + universe governance,
(2) `execution.enabled_symbols` policy whitelist (candidates outside it are
refused), (3) per-symbol tick/account availability. The model-symbol contract
(DL-021) additionally restricts PROBABILITIES to the model's own symbol — a
single XAUUSD model will not (and must not) answer EURUSD ticks; per-symbol
models are required for per-symbol inference. The `/api/agents/*` trading
floor is a separate surface with its own scanner.
