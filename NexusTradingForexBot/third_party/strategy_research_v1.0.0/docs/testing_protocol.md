# Testing Protocol

## Standalone Tests (this package)

```bash
cd dar_quant_strategy_research
pip install -r requirements.txt
PYTHONPATH=src pytest tests/ -v --tb=short
```

Expected: all tests pass. These tests do **not** exercise the real Dar Quant Desk agents or authentic MT5 data.

## What Is Tested

- Schema validation (valid + invalid)
- Fingerprint determinism and stability under cosmetic changes
- Successful ingestion of sample strategies
- Exact-duplicate rejection
- Invalid package rejection
- Handoff record generation
- Status transition rules (via StatusManager)

## What Is Explicitly Not Claimed

- Integration with real Research / Backtesting agents
- Authentic MT5 backtests
- Profitability of any strategy
- Live trading readiness
