"""Part-13 real trigger: strategy-research dispatch drain inside the existing
scheduler/worker infrastructure.

`attach_strategy_research_trigger(worker)` appends a `StrategyResearchTrigger`
to a ResearchWorker's tick hooks — the SAME tick the live maintenance loop
already kicks (`_kick_worker("RESEARCH", om.research_worker.tick)`). No new
daemon, no new scheduler. The trigger is config-gated: without a validated
runtime config (`configs/strategy_research_config.json`) it is a strict no-op.

Every tick: reclaim stale claims, drain the RESEARCH outbox through the real
ResearchAgent dispatch, then drain eligible BACKTEST outbox through the real
backtest dispatch (which blocks honestly on missing authentic data). The
trigger never raises into the worker and never touches execution surfaces.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

_CONFIG_ENV = "NEXUS_STRATEGY_RESEARCH_CONFIG"
_DEFAULT_CONFIG = Path("configs") / "strategy_research_config.json"


class StrategyResearchTrigger:
    def __init__(
        self,
        config_path: Path | str | None = None,
        research_agent_factory: Callable[[], Any] | None = None,
        data_probe: Callable[[], tuple[bool, str]] | None = None,
        backtest_runner: Callable[[dict, dict], dict] | None = None,
    ) -> None:
        self._config_path = Path(config_path or os.environ.get(_CONFIG_ENV) or _DEFAULT_CONFIG)
        self._research_agent_factory = research_agent_factory
        self._data_probe = data_probe
        self._backtest_runner = backtest_runner
        self._pipeline: Any = None
        self._research_dispatcher: Any = None
        self._backtest_dispatcher: Any = None
        self.last_result: dict = {}

    def _ensure(self) -> bool:
        if self._pipeline is not None:
            return True
        if not self._config_path.exists():
            return False
        from .dispatch import BacktestDispatcher, ResearchDispatcher
        from .ingestion import IngestionPipeline

        self._pipeline = IngestionPipeline.from_config_file(self._config_path)
        agent = self._research_agent_factory() if self._research_agent_factory else _default_agent()
        self._research_dispatcher = ResearchDispatcher(
            self._pipeline.registry, research_agent=agent
        )
        kwargs = {}
        if self._data_probe is not None:
            kwargs["data_probe"] = self._data_probe
        if self._backtest_runner is not None:
            kwargs["backtest_runner"] = self._backtest_runner
        self._backtest_dispatcher = BacktestDispatcher(self._pipeline.registry, **kwargs)
        return True

    def __call__(self) -> bool:
        """One trigger pass. Returns True when real work happened. Never raises."""
        try:
            if not self._ensure():
                self.last_result = {"skipped": "config absent"}
                return False
            reclaimed = self._pipeline.queue.reclaim_stale()
            ingested = self._pipeline.run_batch()
            r = self._research_dispatcher.drain()
            b = self._backtest_dispatcher.drain()
            worked = bool(
                reclaimed
                or ingested["processed_count"]
                or any(x["events"] for x in r)
                or any(x["events"] for x in b)
            )
            self.last_result = {
                "reclaimed": len(reclaimed),
                "ingested": ingested["processed_count"],
                "research": r,
                "backtest": b,
                "queue_health": ingested["queue_health"],
            }
            return worked
        except Exception as err:  # never break the host worker
            self.last_result = {"error": str(err)}
            return False


def _default_agent() -> Any:
    """Real ResearchAgent via the real TradingFloor store/gateway wiring."""
    from nexus_scalp.agents.gateway import TradingFloorGateway
    from nexus_scalp.agents.research_agent import ResearchAgent
    from nexus_scalp.agents.store import TradingFloorStore

    store = TradingFloorStore()
    return ResearchAgent(TradingFloorGateway(store=store), store)


def attach_strategy_research_trigger(
    worker: Any,
    config_path: Path | str | None = None,
    **trigger_kwargs: Any,
) -> StrategyResearchTrigger | None:
    """Attach (idempotently) the trigger to a ResearchWorker's tick hooks.

    Returns the trigger, or None when the worker has no hook seam.
    """
    hooks: list[Any] | None = getattr(worker, "tick_hooks", None)
    if hooks is None:
        return None
    for existing in hooks:
        if isinstance(existing, StrategyResearchTrigger):
            return existing
    trigger = StrategyResearchTrigger(config_path=config_path, **trigger_kwargs)
    hooks.append(trigger)
    return trigger
