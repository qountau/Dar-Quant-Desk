"""
Dar Quant Desk — Strategy Research & Ingestion (integrated).
Mission 4 integration of dar_quant_strategy_research v1.0.0 with mandated
defect fixes (docs/live_scalping/STRATEGY_RESEARCH_INTEGRATION_PLAN.md D1–D12).

Research/ingestion/governance-gating only. Never places orders, never modifies
positions, never bypasses RiskEngine/OrderManager, never auto-promotes to live.
"""

from __future__ import annotations

__version__ = "2.0.0"
__schema_version__ = "2.0.0"

from .status_manager import StatusManager, FORBIDDEN_STATUSES
from .fingerprint import StrategyFingerprinter

__all__ = [
    "StatusManager",
    "FORBIDDEN_STATUSES",
    "StrategyFingerprinter",
]
