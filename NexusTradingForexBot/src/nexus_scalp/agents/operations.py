"""Agent-operations truth surface (SECTION 11, S11-2).

Derives per-agent execution status from the APPEND-ONLY tf_events journal —
every number here is a recorded agent action, never hardcoded health and
never an optimistic guess. An agent that has never run reports NEVER_RAN.
"""

from __future__ import annotations

from typing import Any

from nexus_scalp.agents.contracts import age_seconds, now_iso

#: The trading floor's operational agents + the orchestrator itself.
FLOOR_AGENTS: tuple[str, ...] = (
    "scanner",
    "analyst",
    "research",
    "risk",
    "executor",
    "monitor",
    "orchestrator",
)


def agent_execution_status(store: Any) -> dict[str, Any]:
    """True per-agent execution evidence from the journal (DB_RECORDED)."""
    agents: dict[str, Any] = {}
    for agent in FLOOR_AGENTS:
        last = store.query(
            "SELECT ts_utc, action, status, detail FROM tf_events "
            "WHERE agent=? ORDER BY id DESC LIMIT 1",
            (agent,),
        )
        counts = store.query(
            "SELECT COUNT(*) AS n FROM tf_events WHERE agent=? "
            "AND ts_utc >= datetime('now', '-1 day')",
            (agent,),
        )
        errors = store.query(
            "SELECT COUNT(*) AS n FROM tf_events WHERE agent=? "
            "AND status != 'PASS' AND ts_utc >= datetime('now', '-1 day')",
            (agent,),
        )
        n24 = int((counts or [{"n": 0}])[0]["n"] or 0)
        e24 = int((errors or [{"n": 0}])[0]["n"] or 0)
        if not last:
            agents[agent] = {
                "state": "NEVER_RAN",
                "last_action": None,
                "last_status": None,
                "last_detail": None,
                "last_run_utc": None,
                "seconds_since_last_run": None,
                "events_24h": 0,
                "non_pass_events_24h": 0,
            }
            continue
        row = last[0]
        agents[agent] = {
            "state": "RAN" if str(row["status"]) == "PASS" else "LAST_RUN_NOT_PASS",
            "last_action": row["action"],
            "last_status": row["status"],
            "last_detail": (row.get("detail") or "")[:200],
            "last_run_utc": row["ts_utc"],
            "seconds_since_last_run": age_seconds(row["ts_utc"]),
            "events_24h": n24,
            "non_pass_events_24h": e24,
        }
    return {
        "agents": agents,
        "generated_at": now_iso(),
        "source": "DB_RECORDED",
    }
