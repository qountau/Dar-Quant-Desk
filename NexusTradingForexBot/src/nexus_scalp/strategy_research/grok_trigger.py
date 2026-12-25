"""Periodic Grok research trigger (SECTION 12, S12-6).

Attaches to the EXISTING ResearchWorker tick-hooks seam — no new daemon, no
new scheduler. Strict default no-op: runs ONLY when (a) GrokConfig.enabled
is true, (b) NEXUS_GROK_RESEARCH_INTERVAL_MIN > 0, and (c) the interval has
elapsed — then assembles the §12 research context from REAL sources and
makes a genuine authenticated request through GrokStrategyResearchAgent
(which degrades to honest BLOCKED states without credentials — never
fabricates). Slow/async by contract: tick-hook thread, never the tick or
order path. No execution or risk authority.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

#: Owner-approved mandate (§5) — READ-ONLY informational constraints sent
#: with research requests so proposals respect the real policy. This module
#: changes NO limits and enforces NOTHING; enforcement stays in the risk
#: engines.
OWNER_APPROVED_RISK_MANDATE_STATEMENT = {
    "risk_per_trade_pct": 0.25,
    "max_daily_loss_pct": 1.0,
    "max_overall_drawdown_pct": 5.0,
    "max_aggregate_open_risk_pct": 0.75,
    "max_effective_leverage": 2.0,
    "max_simultaneous_positions": 3,
    "max_entries_per_instrument_per_eat_day": 30,
    "max_total_entries_per_eat_day_ceiling": 10000,
    "trading_timezone": "Africa/Dar_es_Salaam",
    "daily_report": "07:00 EAT",
    "note": "owner-approved mandate (informational constraints for proposals)",
}

RESEARCH_GAPS = [
    "no validated non-ML strategy for indices/energy/crypto instruments when broker offers them",
    "no strategy family validated for low-volatility Asian sessions",
    "no robust spread-shock resilience evidence for XAUUSD-family strategies",
]


class GrokResearchTrigger:
    def __init__(self, agent: Any | None = None, registry: Any | None = None) -> None:
        self._agent = agent
        self._registry = registry
        self._last_run_monotonic = 0.0
        self.last_result: dict[str, Any] = {}

    def _interval_minutes(self) -> float:
        try:
            return float(os.environ.get("NEXUS_GROK_RESEARCH_INTERVAL_MIN", "0") or 0)
        except (TypeError, ValueError):
            return 0.0

    def _ensure_agent(self) -> Any:
        if self._agent is None:
            from .grok_agent import make_default_grok_agent

            registry = self._registry
            if registry is None:
                try:
                    from .config import load_config
                    from .registry import StrategyRegistry

                    registry = StrategyRegistry(load_config(Path("configs") / "strategy_research_config.json").registry_db)
                except Exception:
                    registry = None
            self._registry = registry
            self._agent = make_default_grok_agent()
            self._agent.registry = registry
        return self._agent

    def assemble_context(self) -> dict[str, Any]:
        """Real §12 context: broker-discovered universe (honest fallback),
        current strategies + lifecycle status from the registry, research
        gaps, and the owner-approved risk mandate as read-only statement."""
        from .config import load_config
        from .universe import resolve_effective_research_universe

        try:
            cfg = load_config(Path("configs") / "strategy_research_config.json")
            static_uni = cfg.research_universe
            entry_tf, ctx_tf = cfg.entry_timeframes, cfg.context_timeframes
        except Exception:
            static_uni, entry_tf, ctx_tf = [], ["M1", "M5"], ["M5", "M15"]
        universe, uni_source = resolve_effective_research_universe(static_uni)

        strategies: list[dict[str, Any]] = []
        if self._registry is not None:
            try:
                for pkg in self._registry.get_all_current_packages()[-20:]:
                    sid, ver = pkg.get("strategy_id"), pkg.get("strategy_version")
                    snap = {}
                    try:
                        snap = self._registry.get_status_snapshot(sid, ver)
                    except Exception:
                        pass
                    strategies.append(
                        {
                            "strategy_id": sid,
                            "version": ver,
                            "family": pkg.get("strategy_family"),
                            "research_status": snap.get("research_status"),
                        }
                    )
            except Exception:
                pass
        return {
            "instruments": universe,
            "universe_source": uni_source,
            "timeframes_features": {"entry": entry_tf, "context": ctx_tf},
            "strategies": strategies,
            "market_context": {"note": "authentic history available only when MT5 connected (honest)"},
            "research_gaps": RESEARCH_GAPS,
            "risk_mandate": OWNER_APPROVED_RISK_MANDATE_STATEMENT,
            "context_version": "ctx-v1",
        }

    def __call__(self) -> bool:
        """One trigger pass. Never raises into the host worker."""
        try:
            interval = self._interval_minutes()
            if interval <= 0.0:
                self.last_result = {"skipped": "NEXUS_GROK_RESEARCH_INTERVAL_MIN=0 (disabled)"}
                return False
            now = time.monotonic()
            if (now - self._last_run_monotonic) < interval * 60.0:
                return False
            agent = self._ensure_agent()
            st = agent.status()
            if not st.get("enabled") or st.get("state") != "CONFIGURED":
                # Honest BLOCKED recorded (journal) without consuming the
                # whole interval on a tight loop: back off to one attempt
                # per interval, never fabricating.
                self._last_run_monotonic = now
                self.last_result = {"blocked": st.get("state"), "detail": st.get("detail")}
                agent._journal({"event": "SCHEDULED_BLOCKED", "state": st.get("state")})
                return False
            self._last_run_monotonic = now
            out = agent.run_once(self.assemble_context())
            self.last_result = {
                "ok": out.get("ok"),
                "submitted": [
                    s.get("strategy_id")
                    for s in (out.get("data", {}) or {}).get("submitted_to_candidate_lifecycle", [])
                ],
                "rejected": (out.get("data", {}) or {}).get("rejected_proposals", []),
            }
            return bool(out.get("ok"))
        except Exception as err:  # never break the host worker
            self.last_result = {"error": str(err)}
            return False


def attach_grok_research_trigger(worker: Any, **kwargs: Any) -> GrokResearchTrigger | None:
    """Idempotently attach to a ResearchWorker's tick-hooks seam."""
    hooks = getattr(worker, "tick_hooks", None)
    if hooks is None:
        return None
    for existing in hooks:
        if isinstance(existing, GrokResearchTrigger):
            return existing
    trigger = GrokResearchTrigger(**kwargs)
    hooks.append(trigger)
    return trigger
