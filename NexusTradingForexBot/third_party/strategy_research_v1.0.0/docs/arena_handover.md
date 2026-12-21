# Arena AI Handover Guide — Dar Quant Strategy Research & Ingestion Feature

## 1. Purpose of This Package

This is a **standalone, portable feature package**. It must be integrated into the existing Dar Quant Desk / NexusTradingForexBot repository by Arena AI. It is **not** already integrated.

## 2. What This Package Provides

- Strict JSON Schema (v1.0.0) for scalping strategy packages
- Daily Grok research prompt (ready for Automations)
- Incoming queue (file-system based)
- Schema validation
- Deterministic fingerprinting
- Exact + near-duplicate detection
- SQLite strategy registry with version history and audit trail
- Research Agent handoff records
- Backtesting Agent handoff records
- Status lifecycle (never promotes to live)
- Three UNTESTED sample strategies
- Full automated test suite
- CLI

## 3. What This Package Does NOT Do

- Does not execute trades
- Does not implement a live engine, risk engine, or OrderManager
- Does not replace existing research or backtesting agents
- Does not connect to MT5
- Does not invent market data or performance results
- Does not promote strategies to CHAMPION / LIVE

## 4. Integration Steps for Arena AI

1. **Inspect the real repository**
   - Locate the actual research agent interface
   - Locate the actual backtesting agent interface
   - Locate the existing strategy registry / persistence layer
   - Locate the MT5 data pipeline (`ports/mt5_port.py` or equivalent)
   - Locate the risk engine (`risk/risk_engine.py`)

2. **Map adapters**
   - Replace or wrap `ResearchHandoffAdapter` so it calls the real Research Agent
   - Replace or wrap `BacktestHandoffAdapter` so it calls the real Backtesting Agent
   - Optionally replace the SQLite `StrategyRegistry` with the project’s existing persistence (keep the interface)

3. **Wire the incoming queue**
   - Decide where Grok Automations (or manual push) will drop JSON files
   - Point the ingestion pipeline at that location
   - Schedule or trigger `IngestionPipeline.run_batch()` as part of the research workflow

4. **Reuse existing systems**
   - Reuse the project’s MT5 data pipeline for authentic data
   - Reuse the existing risk engine (the package only carries the mandate as metadata)
   - Reuse existing governance / champion lifecycle (this package stops at GOVERNANCE_REVIEW_PENDING / OWNER_APPROVAL_REQUIRED)

5. **Preserve safeguards**
   - Do not weaken the risk mandate
   - Do not allow automatic promotion to live
   - Keep all strategies labeled UNTESTED until real backtests complete
   - Preserve provenance and audit events

6. **Testing**
   - Run the standalone test suite first
   - Then write integration tests that exercise the real Research and Backtesting agents
   - Do **not** claim integration tests passed unless the real agents were exercised
   - Do **not** claim authentic MT5 backtests passed without authentic evidence

7. **Final checks**
   - Live trading remains disabled for any strategy coming from this pipeline until owner approval
   - No GitHub push or production deployment without explicit owner authorization
   - Report any blocked items clearly

## 5. Assumptions Made by This Package

- The existing project has (or will have) a Research Agent and a Backtesting Agent that can accept the handoff records defined in `research_handoff.py` and `backtest_handoff.py`.
- Authentic MT5 historical data is available through the project’s existing pipeline.
- Arena AI will perform the actual wiring.

## 6. Known Limitations

- Standalone tests use temporary SQLite and file-system queues.
- No real MT5 connection exists in this package.
- No real backtests are executed.
- Near-duplicate detection uses a simple structural similarity heuristic; Arena AI may want to improve it later.

## 7. Success Criteria for Integration

- Valid packages reach the real Research Agent
- Invalid packages are rejected with clear reasons
- Fingerprints and version history are preserved
- Risk mandate is respected
- No strategy is automatically made live
- Owner can see provenance and status history
