# Dar Quant Desk — Standalone Daily Scalping Strategy Research & Ingestion Feature Package

**Version:** 1.0.0  
**Status:** Standalone, independently testable  
**Scope:** Research & ingestion infrastructure only. Does **not** execute trades or promote strategies to live.

## Purpose

This package implements the workflow:

```
Grok Daily Research
  → Machine-Readable Strategy Packages (JSON Schema 1.0.0)
  → Incoming Strategy Queue
  → Schema Validation
  → Strategy Fingerprinting
  → Duplicate Detection
  → Version & Provenance Registry
  → Research Agent Handoff
  → Backtesting Agent Handoff
  → (Existing Dar Quant Desk agents take over)
```

It is designed for clean integration by Arena AI into the existing Dar Quant Desk / NexusTradingForexBot architecture.

## Quick Start

```bash
# From package root
python -m venv .venv
source .venv/bin/activate   # or .venv\Scripts\activate on Windows
pip install -r requirements.txt

# Validate a sample
PYTHONPATH=src python -m strategy_research.cli validate examples/sample_strategies/STRAT-2026-12-21-MOM001.json

# Ingest all samples (copy them to data/incoming first)
cp examples/sample_strategies/*.json data/incoming/
PYTHONPATH=src python -m strategy_research.cli ingest --base-dir .
```

## Package Layout

```
dar_quant_strategy_research/
├── schemas/strategy_package.schema.json   # Strict JSON Schema Draft 2020-12
├── prompts/grok_daily_research_prompt.md  # Ready for Grok Automations
├── config/research_config.example.json
├── src/strategy_research/                 # Core library
├── tests/                                 # Automated tests
├── examples/sample_strategies/            # 3 UNTESTED sample packages
├── docs/                                  # Integration & handover docs
├── data/                                  # Runtime dirs (incoming, registry, etc.)
└── output/daily_reports/
```

## Key Guarantees

- Risk mandate is immutable (0.25% risk/trade, 1% daily loss, 5% max DD, etc.).
- No strategy is ever marked CHAMPION, APPROVED_FOR_LIVE, or LIVE.
- All samples are labeled UNTESTED / RESEARCH_CANDIDATE / NOT_APPROVED_FOR_LIVE.
- No fabricated performance metrics.
- Authentic MT5 data is required for any future promotion (handled by existing project agents).
- Fingerprints are deterministic and ignore cosmetic fields.
- Full audit trail and version history are preserved.

## Running Tests

```bash
pip install -r requirements.txt
PYTHONPATH=src pytest tests/ -v
```

## Integration

See `docs/arena_handover.md` and `docs/integration_contract.md` for detailed instructions for Arena AI.

## License & Ownership

Proprietary to the owner of Dar Quant Desk. Not for redistribution without authorization.
