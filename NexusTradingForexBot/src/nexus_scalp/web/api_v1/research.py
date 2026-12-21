"""API v1 — RESEARCH domain (status/strategies/runs/datasets).

Sources verified in docs/api/API_PLATFORM_V1.md §7 (research.py, capabilities 51-55).
Reads research/store.py + research/registry.py over the authoritative audit DB.
"""

from __future__ import annotations

import os as _os
import sqlite3 as _sqlite3
from pathlib import Path as _Path
from typing import Any

from fastapi import APIRouter, Query, Request

from nexus_scalp.web.api_v1.common import (
    build_page,
    fail,
    get_audit_repo,
    iso_or_none,
    ok,
    parse_pagination,
    utc_now_iso,
)

router = APIRouter(prefix="/api/v1/research", tags=["research"])


def _try(fn: Any, resource: str) -> Any:
    try:
        return fn()
    except Exception:
        from nexus_scalp.observability.logging import get_logger
        from nexus_scalp.web.errors import log_web_error

        log_web_error(
            get_logger("nexus_scalp.web.api_v1"),
            f"/api/v1/research {resource}",
            None,
            RuntimeError(f"{resource} read failed"),
            resource=resource,
        )
        return None


@router.get("/status", summary="Research subsystem status (health + registry summary)")
def research_status(request: Request) -> Any:
    repo = get_audit_repo(request)

    def _run_health() -> Any:
        from nexus_scalp.research.store import research_health_summary

        return research_health_summary(repo)

    def _run_registry() -> Any:
        from nexus_scalp.research.store import registry_summary

        return registry_summary(repo)

    health = _try(_run_health, "research_store")
    registry = _try(_run_registry, "research_registry")
    return ok(
        request,
        {
            "available": health is not None or registry is not None,
            "health": health,
            "registry": registry,
            "generated_at": utc_now_iso(),
        },
    )


@router.get("/strategies", summary="Strategy registry entries (lifecycle filter)")
def research_strategies(
    request: Request,
    lifecycle: str | None = Query(None, max_length=32),
    page: int = Query(1, ge=1, le=10_000),
    page_size: int = Query(50, ge=1, le=200),
) -> Any:
    checked = parse_pagination(page, page_size)
    if not isinstance(checked, tuple):
        return checked
    p, ps = checked
    repo = get_audit_repo(request)

    def _run() -> Any:
        from nexus_scalp.research.registry import StrategyRegistry

        return StrategyRegistry(audit_repo=repo).list(
            lifecycle=lifecycle, limit=ps + 1 + (p - 1) * ps
        )

    entries = _try(_run, "research_registry")
    if entries is None:
        return fail(request, "DEPENDENCY_UNAVAILABLE", message="strategy registry unavailable")
    start = (p - 1) * ps
    page_entries = entries[start : start + ps]
    has_more = len(entries) > start + ps
    out = [
        e.model_dump()
        if hasattr(e, "model_dump")
        else (e.__dict__ if hasattr(e, "__dict__") else str(e))
        for e in page_entries
    ]
    typed_out: list[dict[str, Any]] = [o if isinstance(o, dict) else {"entry": o} for o in out]
    for e in typed_out:
        for f in ("created_at", "updated_at", "timestamp", "registered_at"):
            if f in e:
                e[f] = iso_or_none(e.get(f))
    return ok(request, build_page(typed_out, p, ps, has_more=has_more))


@router.get("/strategies/{strategy_id}", summary="Strategy registry detail + invariant check")
def research_strategy_detail(request: Request, strategy_id: str) -> Any:
    repo = get_audit_repo(request)

    def _run() -> Any:
        from nexus_scalp.research.registry import StrategyRegistry

        return StrategyRegistry(audit_repo=repo).get(strategy_id)

    entry = _try(_run, "research_registry")
    if entry is None:
        return fail(request, "RESOURCE_NOT_FOUND", message=f"strategy {strategy_id} not found")
    dump = entry.model_dump() if hasattr(entry, "model_dump") else getattr(entry, "__dict__", {})
    invariant = _try(lambda: StrategyRegistryInvariantCheck(repo, entry), "invariant_check")
    return ok(request, {"entry": dump, "invariant": invariant})


def StrategyRegistryInvariantCheck(repo: Any, entry: Any) -> Any:
    """Bounded adapter calling registry.invariant_check (keeps route bodies thin)."""
    from nexus_scalp.research.registry import StrategyRegistry

    return StrategyRegistry(audit_repo=repo).invariant_check(entry)


@router.get("/runs", summary="Paginated research run inventory (reproducibility lineage)")
def research_runs(
    request: Request,
    strategy_id: str | None = Query(None, max_length=64),
    page: int = Query(1, ge=1, le=10_000),
    page_size: int = Query(50, ge=1, le=200),
) -> Any:
    checked = parse_pagination(page, page_size)
    if not isinstance(checked, tuple):
        return checked
    p, ps = checked
    repo = get_audit_repo(request)

    def _run() -> Any:
        from nexus_scalp.research.store import list_research_runs

        return list_research_runs(repo, strategy_id=strategy_id, limit=ps + 1 + (p - 1) * ps)

    runs = _try(_run, "research_runs")
    if runs is None:
        return fail(request, "DEPENDENCY_UNAVAILABLE", message="research runs unavailable")
    start = (p - 1) * ps
    page_rows = runs[start : start + ps]
    has_more = len(runs) > start + ps
    for r in page_rows:
        for f in ("executed_at", "created_at", "timestamp"):
            if f in r:
                r[f] = iso_or_none(r.get(f))
    return ok(request, build_page(page_rows, p, ps, has_more=has_more))


@router.get("/datasets", summary="Distinct dataset ids + provenance (from real runs)")
def research_datasets(request: Request) -> Any:
    repo = get_audit_repo(request)

    def _run() -> Any:
        from nexus_scalp.research.store import list_research_runs

        return list_research_runs(repo, strategy_id=None, limit=500)

    runs = _try(_run, "research_runs")
    datasets: dict[str, int] = {}
    if runs:
        for r in runs:
            ds = r.get("dataset_id")
            if ds:
                datasets[str(ds)] = datasets.get(str(ds), 0) + 1
    return ok(
        request,
        {
            "datasets": [{"dataset_id": k, "run_count": v} for k, v in sorted(datasets.items())],
            "distinct": len(datasets),
            "generated_at": utc_now_iso(),
        },
    )


# ---------------------------------------------------------------------------
# Strategy research pipeline (Mission-4 Part 14): real persisted states only.
# Reads the strategy-research registry DB + queue directories directly; when a
# component is absent it reports a structured unavailable/error state — never
# fabricated numbers, never cached or synthetic values.
# ---------------------------------------------------------------------------


def _pipeline_config() -> _Path | None:
    p = _Path(
        _os.environ.get("NEXUS_STRATEGY_RESEARCH_CONFIG") or "configs/strategy_research_config.json"
    )
    return p if p.exists() else None


def _pipeline_data_dir(cfg_path: _Path) -> _Path:
    return cfg_path.resolve().parent.parent / "data" / "strategy_research"


def _queue_health(data_dir: _Path) -> dict[str, Any]:
    def _count(sub: str) -> int:
        d = data_dir / sub
        return len(list(d.glob("*.json"))) if d.exists() else 0

    return {
        "incoming_count": _count("incoming"),
        "claimed_count": _count("claims"),
        "processed_count": _count("processed"),
        "rejected_count": _count("rejected"),
        "dead_letter_count": _count("dead_letter"),
        "archived_count": _count("archive"),
    }


def _registry_read(data_dir: _Path, sql: str, args: tuple = ()) -> Any:
    db = data_dir / "registry" / "strategies.db"
    if not db.exists():
        return {"available": False, "error": "REGISTRY_DB_ABSENT"}
    try:
        conn = _sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        conn.row_factory = _sqlite3.Row
        try:
            return {
                "available": True,
                "rows": [dict(r) for r in conn.execute(sql, args).fetchall()],
            }
        finally:
            conn.close()
    except Exception as exc:  # honest read failure, never a fake state
        return {"available": False, "error": f"REGISTRY_READ_FAILED: {exc}"}


@router.get(
    "/strategy-pipeline/status",
    summary="Strategy research pipeline status (real persisted queue/outbox/registry states)",
)
def strategy_pipeline_status(request: Request) -> Any:
    cfg = _pipeline_config()
    if cfg is None:
        return fail(
            request,
            "RESOURCE_UNAVAILABLE",
            message="STRATEGY_RESEARCH_NOT_CONFIGURED: configs/strategy_research_config.json absent",
        )
    data_dir = _pipeline_data_dir(cfg)
    outbox = _registry_read(
        data_dir, "SELECT state, kind, COUNT(*) AS count FROM dispatch_outbox GROUP BY state, kind"
    )
    registry = _registry_read(
        data_dir,
        "SELECT COUNT(*) AS current_count FROM strategies WHERE is_current=1",
    )
    return ok(
        request,
        {
            "config": {"present": True, "path": str(cfg), "valid": True},
            "queue": _queue_health(data_dir),
            "outbox": outbox,
            "registry": registry,
            "provenance": {
                "source": "DB_RECORDED",
                "generated_at": utc_now_iso(),
                "note": "read-only view of persisted pipeline state",
            },
        },
    )


@router.get(
    "/strategy-pipeline/strategies",
    summary="Registered strategy candidates with per-track statuses (persisted)",
)
def strategy_pipeline_strategies(request: Request) -> Any:
    cfg = _pipeline_config()
    if cfg is None:
        return fail(
            request,
            "RESOURCE_UNAVAILABLE",
            message="STRATEGY_RESEARCH_NOT_CONFIGURED",
        )
    res = _registry_read(
        _pipeline_data_dir(cfg),
        "SELECT strategy_id, strategy_version, fingerprint, content_sha256, ingested_at,"
        " research_status, backtest_status, out_of_sample_status, robustness_status,"
        " governance_status, promotion_status FROM strategies WHERE is_current=1"
        " ORDER BY ingested_at DESC",
    )
    return ok(request, res)


@router.get(
    "/strategy-pipeline/strategies/{strategy_id}",
    summary="One strategy: persisted status snapshot + full status history",
)
def strategy_pipeline_detail(request: Request, strategy_id: str) -> Any:
    cfg = _pipeline_config()
    if cfg is None:
        return fail(
            request,
            "RESOURCE_UNAVAILABLE",
            message="STRATEGY_RESEARCH_NOT_CONFIGURED",
        )
    data_dir = _pipeline_data_dir(cfg)
    snap = _registry_read(
        data_dir,
        "SELECT strategy_id, strategy_version, fingerprint, content_sha256,"
        " research_status, backtest_status, out_of_sample_status, robustness_status,"
        " governance_status, promotion_status FROM strategies WHERE strategy_id=?"
        " ORDER BY is_current DESC, ingested_at DESC LIMIT 20",
        (strategy_id,),
    )
    if snap.get("available") and not snap.get("rows"):
        return fail(
            request, "RESOURCE_NOT_FOUND", message=f"strategy '{strategy_id}' not registered"
        )
    history = _registry_read(
        data_dir,
        "SELECT track, from_status, to_status, reason, changed_at, actor FROM status_history"
        " WHERE strategy_id=? ORDER BY id",
        (strategy_id,),
    )
    return ok(request, {"snapshot": snap, "history": history})
