"""Part-14 dashboard endpoints: real persisted states only.

Contract under test:
- unconfigured pipeline -> structured 503 (STRATEGY_RESEARCH_NOT_CONFIGURED),
  never fabricated zeros;
- configured pipeline -> counts/statuses come from the actual registry DB and
  queue directories;
- missing registry DB -> structured unavailable state, not invented numbers.
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from nexus_scalp.web.api_v1 import research as research_routes

THIRD_PARTY = (
    Path(__file__).resolve().parents[2]
    / "third_party"
    / "strategy_research_v1.0.0"
    / "examples"
    / "sample_strategies"
)

UNIVERSE = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD", "XAUUSD"]


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(research_routes.router)
    return TestClient(app)


def test_unconfigured_pipeline_reports_structured_error(monkeypatch):
    monkeypatch.setenv("NEXUS_STRATEGY_RESEARCH_CONFIG", "/nonexistent/config.json")
    r = _client().get("/api/v1/research/strategy-pipeline/status")
    assert r.status_code == 503
    body = r.json()
    assert body["error"]["code"] == "RESOURCE_UNAVAILABLE"
    assert "STRATEGY_RESEARCH_NOT_CONFIGURED" in body["error"]["message"]


def test_configured_pipeline_reports_real_persisted_state(tmp_path, monkeypatch):
    # Build REAL persisted state: config + one ingested package + dispatch rows.
    configs = tmp_path / "configs"
    configs.mkdir()
    cfg_path = configs / "strategy_research_config.json"
    cfg_path.write_text(json.dumps({"research_universe": UNIVERSE}), encoding="utf-8")
    monkeypatch.setenv("NEXUS_STRATEGY_RESEARCH_CONFIG", str(cfg_path))

    from nexus_scalp.strategy_research.config import load_config
    from nexus_scalp.strategy_research.ingestion import IngestionPipeline

    cfg = load_config(cfg_path)
    cfg.base_dir = tmp_path
    cfg.data_dir = tmp_path / "data" / "strategy_research"
    pipe = IngestionPipeline(cfg)
    (cfg.incoming_dir / "MOM001.json").write_text(
        (THIRD_PARTY / "STRAT-2026-12-21-MOM001.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    summary = pipe.run_batch()
    assert summary["results"][0]["success"] is True

    client = _client()
    status = client.get("/api/v1/research/strategy-pipeline/status")
    assert status.status_code == 200
    data = status.json()["data"]
    assert data["queue"]["processed_count"] == 1  # real file count
    assert data["queue"]["incoming_count"] == 0
    assert data["registry"]["available"] is True
    assert data["registry"]["rows"][0]["current_count"] == 1
    outbox_rows = data["outbox"]["rows"]
    assert any(r["kind"] == "RESEARCH" and r["state"] == "PENDING" for r in outbox_rows)

    listing = client.get("/api/v1/research/strategy-pipeline/strategies").json()["data"]
    assert listing["available"] is True
    row = listing["rows"][0]
    assert row["strategy_id"] == "STRAT-2026-12-21-MOM001"
    assert row["research_status"] == "RESEARCH_CANDIDATE"
    assert row["backtest_status"] == "UNTESTED"

    detail = client.get(
        "/api/v1/research/strategy-pipeline/strategies/STRAT-2026-12-21-MOM001"
    ).json()["data"]
    hist = detail["history"]["rows"]
    assert hist and hist[0]["track"] == "research"


def test_missing_registry_db_is_structured_not_fabricated(tmp_path, monkeypatch):
    configs = tmp_path / "configs"
    configs.mkdir()
    cfg_path = configs / "strategy_research_config.json"
    cfg_path.write_text(json.dumps({}), encoding="utf-8")
    monkeypatch.setenv("NEXUS_STRATEGY_RESEARCH_CONFIG", str(cfg_path))

    r = _client().get("/api/v1/research/strategy-pipeline/strategies")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["available"] is False
    assert data["error"] == "REGISTRY_DB_ABSENT"
    assert "rows" not in data
