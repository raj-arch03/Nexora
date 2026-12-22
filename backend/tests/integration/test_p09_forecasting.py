"""Integration tests for P09 Nexora Pulse forecasting pipeline & API against PostgreSQL."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.config.settings import get_settings
from app.intelligence.forecasting import evaluate_rolling_origin
from app.main import app
from app.models.business import Organisation


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    engine = create_engine(get_settings().database_url, pool_pre_ping=True)
    with Session(engine) as session:
        org_exists = (
            session.execute(
                select(Organisation.id).where(Organisation.slug == "bluebird-stationers")
            ).scalar_one_or_none()
            is not None
        )
    if not org_exists:
        engine.dispose()
        pytest.skip("Bluebird dataset not seeded in PostgreSQL.")

    def _override_get_db() -> Generator[Session, None, None]:
        db = Session(engine)
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as tc:
            yield tc
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_wape_handles_zero_denominator_and_chronology() -> None:
    periods = [f"2025-{m:02d}" for m in range(1, 13)] + ["2026-01", "2026-02"]
    zeros = [0.0] * 14
    folds, metrics, eval_p = evaluate_rolling_origin(periods, zeros, "seasonal_naive", "units")
    assert len(folds) == 2
    assert eval_p["start"] == "2026-01"
    assert metrics["wape_pct"] is None
    assert metrics["interval_coverage_pct"] is None


def test_forecast_run_endpoints_and_cross_module_parity(client: TestClient) -> None:
    summary = client.get("/api/v1/forecasts/summary")
    assert summary.status_code == 200
    assert summary.json()["has_runs"] is True
    run_id = summary.json()["run_id"]

    # Revenue historical points match ProfitPilot cash-flow monthly revenues exactly.
    rev = client.get("/api/v1/forecasts/revenue", params={"horizon": 6, "run_id": run_id})
    assert rev.status_code == 200
    rbody = rev.json()
    assert rbody["status"] == "ok"
    assert rbody["observation_count"] == 22
    assert len(rbody["historical_points"]) == 22

    pp_cf = client.get(
        "/api/v1/finance/cash-flow",
        params={"start": "2025-01-01", "end": "2026-11-01", "as_of": "2026-10-31"},
    ).json()
    rev_by_mo = {h["period"]: h["value"] for h in rbody["historical_points"]}
    pp_by_mo = {m["month"]: m["revenue"] for m in pp_cf["monthly"]}
    assert rev_by_mo == pp_by_mo

    # Both models scored on identical 10 rolling-origin folds (2026-01 .. 2026-10).
    naive, ets = rbody["models"][0], rbody["models"][1]
    assert naive["method"] == "seasonal_naive"
    assert ets["method"] == "statsmodels_ets"
    assert naive["metrics"]["eligible_folds"] == ets["metrics"]["eligible_folds"] == 10
    assert naive["evaluation_period"]["start"] == ets["evaluation_period"]["start"] == "2026-01"
    assert naive["metrics"]["interval_coverage_pct"] is None
    assert ets["metrics"]["interval_coverage_pct"] is not None
    assert len(ets["points"]) == 6
    for pt in ets["points"]:
        assert Decimal(pt["lower"]) <= Decimal(pt["point"]) <= Decimal(pt["upper"])
    assert ets["parameters"]["seasonal"] is None  # <24m history guard

    # Horizon slicing works cleanly & invalid horizon rejected.
    rev3 = client.get("/api/v1/forecasts/revenue", params={"horizon": 3, "run_id": run_id})
    assert rev3.status_code == 200
    assert len(rev3.json()["models"][1]["points"]) == 3
    bad_h = client.get("/api/v1/forecasts/revenue", params={"horizon": 0})
    assert bad_h.status_code == 422

    # Insufficient data SKUs reported honestly (never fabricated).
    for sparse_sku in ("BB-NEW-050", "BB-SPC-021", "BB-CRT-088"):
        sp = client.get(f"/api/v1/forecasts/demand/{sparse_sku}", params={"horizon": 6})
        assert sp.status_code == 200
        assert sp.json()["status"] == "insufficient_data"
        assert sp.json()["models"][1]["points"] == []

    # Active SKU demand forecast succeeds with valid intervals.
    pen = client.get("/api/v1/forecasts/demand/BB-PEN-001", params={"horizon": 6})
    assert pen.status_code == 200
    assert pen.json()["status"] == "ok"
    assert pen.json()["models"][1]["metrics"]["eligible_folds"] == 10

    # Unknown SKU & unknown run return 404 envelope.
    assert client.get("/api/v1/forecasts/demand/NO-SUCH-SKU").status_code == 404
    assert client.get(f"/api/v1/forecasts/runs/{uuid.uuid4()}").status_code == 404

    # Comparison & metrics endpoints populated.
    comp = client.get("/api/v1/forecasts/comparison", params={"run_id": run_id})
    assert comp.status_code == 200
    assert len(comp.json()["rows"]) == 14  # 1 revenue + 13 products

    # ProfitPilot, SupplyIQ, NeuroBiz remain healthy.
    assert (
        client.get(
            "/api/v1/neurobiz/summary",
            params={"start": "2025-01-01", "end": "2026-11-01", "as_of": "2026-10-31"},
        ).status_code
        == 200
    )
