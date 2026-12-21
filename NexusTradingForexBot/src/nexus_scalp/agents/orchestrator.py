"""Trading-floor orchestrator — one pipeline pass across all six agents.

    scanner -> analyst -> research -> risk -> executor(paper) -> monitor

Every step journals to the DB. When the gateway is down the pass still runs
and records the structured MT5_NOT_CONNECTED state — the floor degrades
honestly instead of inventing data.
"""

from __future__ import annotations

from typing import Any

from nexus_scalp.agents.analyst_agent import TechnicalAnalystAgent
from nexus_scalp.agents.executor_agent import ExecutorAgent
from nexus_scalp.agents.gateway import TradingFloorGateway
from nexus_scalp.agents.monitor_agent import MonitorPortfolioAgent
from nexus_scalp.agents.research_agent import ResearchAgent
from nexus_scalp.agents.risk_agent import RiskManagerAgent
from nexus_scalp.agents.scanner_agent import MarketScannerAgent
from nexus_scalp.agents.store import TradingFloorStore


class TradingFloor:
    def __init__(
        self, store: TradingFloorStore | None = None, gateway: TradingFloorGateway | None = None
    ):
        self.store = store or TradingFloorStore()
        self.gateway = gateway or TradingFloorGateway(store=self.store)
        self.scanner = MarketScannerAgent(self.gateway, self.store)
        self.analyst = TechnicalAnalystAgent(self.gateway, self.store)
        self.research = ResearchAgent(self.gateway, self.store)
        self.risk = RiskManagerAgent(self.gateway, self.store, self.research)
        self.executor = ExecutorAgent(self.gateway, self.store)
        self.monitor = MonitorPortfolioAgent(self.gateway, self.store)

    def run_pass(self, *, execute: bool = True) -> dict[str, Any]:
        """One full floor pass. `execute=False` runs paper execution dry
        (analysis + risk only — used by READ_ONLY evaluations)."""
        out: dict[str, Any] = {"steps": []}

        scan = self.scanner.run()
        out["scanner"] = _brief(scan)
        out["steps"].append(("scanner", scan.get("ok"), scan.get("error")))

        # analyst input = ranked symbols from scanner (multi-pair)
        syms = (
            [o["symbol"] for o in (scan.get("data") or {}).get("opportunities", [])]
            if scan.get("ok")
            else None
        )
        an = self.analyst.run(symbols=syms)
        out["analyst"] = _brief(an)
        out["steps"].append(("analyst", an.get("ok"), an.get("error")))

        rs = self.research.context()
        out["research"] = _brief(rs)
        out["steps"].append(("research", rs.get("ok"), rs.get("error")))

        approved = 0
        rejected = 0
        if an.get("ok"):
            for setup in (an.get("data") or {}).get("setups", []):
                verdict = self.risk.validate(setup)
                v = (verdict.get("data") or {}).get("verdict")
                if v in ("PASS", "PASS_WITH_UNVERIFIED") and execute:
                    res = self.executor.execute(
                        setup, (verdict.get("data") or {}).get("decision_id")
                    )
                    if res.get("ok"):
                        approved += 1
                    else:
                        rejected += 1
                else:
                    rejected += 1
        out["risk"] = {"approved": approved, "rejected": rejected}
        out["steps"].append(("risk+executor", True, None))

        snap = self.monitor.record_snapshot()
        out["monitor"] = snap
        out["steps"].append(("monitor", True, None))

        self.store.event(
            "orchestrator", "run_pass", "PASS", f"approved={approved} rejected={rejected}"
        )
        out["generated_at"] = self.store.query("SELECT MAX(ts_utc) AS t FROM tf_events")[0]["t"]
        return out


def _brief(res: dict[str, Any]) -> dict[str, Any]:
    if res.get("ok"):
        data = res.get("data") or {}
        return {
            "ok": True,
            "source": res.get("source"),
            "count": len(
                data.get("opportunities") or data.get("setups") or data.get("items") or []
            ),
        }
    return {"ok": False, "error": res.get("error"), "detail": res.get("detail")}
