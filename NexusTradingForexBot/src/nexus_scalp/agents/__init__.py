"""Dar Quant Desk — REAL 6-agent trading floor.

Every agent consumes live MT5 / engine / DB inputs and persists its output to
SQLite. No placeholder numbers, no static snapshots: if real data is missing,
agents return explicit structured errors (MT5_NOT_CONNECTED / NO_DATA /
AI_PROVIDER_NOT_CONFIGURED / NEWS_NOT_INGESTED) — never fake values.

Agent map
---------
1 scanner_agent   MarketScannerAgent   multi-pair opportunity scanning
2 analyst_agent   TechnicalAnalystAgent deterministic TA + optional LLM
3 research_agent  ResearchAgent        news / catalyst / sentiment context
4 risk_agent      RiskManagerAgent     deterministic safety gate (no LLM)
5 executor_agent  ExecutorAgent        paper/demo execution + fills ledger
6 monitor_agent   MonitorPortfolioAgent positions, P&L, alerts, learning loop
"""
from nexus_scalp.agents.contracts import (  # noqa: F401
    ErrorCodes,
    envelope,
    error_envelope,
    now_iso,
)
from nexus_scalp.agents.store import TradingFloorStore  # noqa: F401

__all__ = [
    "ErrorCodes",
    "TradingFloorStore",
    "envelope",
    "error_envelope",
    "now_iso",
]
