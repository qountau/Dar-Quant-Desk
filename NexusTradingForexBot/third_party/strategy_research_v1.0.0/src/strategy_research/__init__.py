"""
Dar Quant Desk — Standalone Daily Scalping Strategy Research & Ingestion Package
Version: 1.0.0

Research and ingestion infrastructure only.
Does NOT execute trades or promote strategies to live.
"""

__version__ = "1.0.0"
__schema_version__ = "1.0.0"

from .schema_validator import SchemaValidator
from .fingerprint import StrategyFingerprinter
from .duplicate_detector import DuplicateDetector
from .registry import StrategyRegistry
from .queue_manager import QueueManager
from .ingestion import IngestionPipeline
from .status_manager import StatusManager
from .research_handoff import ResearchHandoffAdapter
from .backtest_handoff import BacktestHandoffAdapter
from .reporting import ReportGenerator

__all__ = [
    "SchemaValidator",
    "StrategyFingerprinter",
    "DuplicateDetector",
    "StrategyRegistry",
    "QueueManager",
    "IngestionPipeline",
    "StatusManager",
    "ResearchHandoffAdapter",
    "BacktestHandoffAdapter",
    "ReportGenerator",
]
