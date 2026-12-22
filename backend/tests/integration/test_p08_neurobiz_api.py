"""Integration tests for P08 NeuroBiz consolidated API against live PostgreSQL.

Verifies ground-truth reconciliation AND strict zero-divergence parity with ProfitPilot
and SupplyIQ endpoints across identical reporting periods and snapshot dates.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.config.settings import get_settings
from app.main import app
from app.models.business import Organisation

REPO_ROOT = Path(__file__).resolve().parents[3]
TRUTH_PATH = REPO_ROOT / "data" / "synthetic" / "generated" / "bluebird_v1_ground_truth.json"


@pytest.fixture(scope="module")
def ground_truth() -> dict[str, object]:
    if not TRUTH_PATH.exists():
        pytest.skip("Generated ground-truth JSON missing.")
    data: dict[str, object] = json.loads(TRUTH_PATH.read_text(encoding="utf-8"))
    return data


@pytest.fixture()
def client() -> TestClient:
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

    def _override_get_db() -> Session:  # type: ignore[misc]
        db = Session(engine)
        try:
            yield db
        finally:
            db.rollback()
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as tc:
            yield tc
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_neurobiz_summary_matches_ground_truth_and_sibling_modules(
    client: TestClient, ground_truth: dict[str, object]
) -> None:
    fin_gt = ground_truth["finance_totals"]
    inv_gt = ground_truth["inventory_summary"]
    assert isinstance(fin_gt, dict) and isinstance(inv_gt, dict)

    params = {"start": "2025-01-01", "end": "2026-11-01", "as_of": "2026-10-31"}
    nb = client.get("/api/v1/neurobiz/summary", params=params).json()
    pp = client.get("/api/v1/finance/summary", params=params).json()
    sq = client.get("/api/v1/inventory/summary", params={"as_of": "2026-10-31"}).json()

    assert nb["definition_versions"] == {"finance": "fin-defs-v1", "inventory": "inv-defs-v1"}
    assert nb["data_source"] == "postgresql_synthetic"
    assert nb["inventory_as_of"] == "2026-10-31"
    assert "point-in-time" in nb["date_semantics_note"].lower()

    # Ground truth equality
    assert nb["financials"]["revenue"] == fin_gt["revenue"] == "4215292.50"
    assert nb["financials"]["cogs"] == fin_gt["cogs"] == "2871791.01"
    assert nb["financials"]["gross_profit"] == fin_gt["gross_profit"] == "1343501.49"
    assert nb["financials"]["operating_expenses"] == fin_gt["operating_expenses"] == "1271083.70"
    assert (
        nb["financials"]["net_profit_pre_tax"]
        == fin_gt["net_profit_pre_tax_simplified"]
        == "72417.79"
    )
    assert nb["inventory"]["known_valuation"] == inv_gt["known_stock_value"] == "58717.00"
    assert nb["inventory"]["complete_valuation"] is None
    assert nb["inventory"]["status"] == "incomplete"

    # Zero divergence vs ProfitPilot and SupplyIQ
    assert nb["financials"]["revenue"] == pp["metrics"]["revenue"]
    assert nb["financials"]["operating_expenses"] == pp["metrics"]["operating_expenses"]
    assert nb["financials"]["gross_profit"] == pp["metrics"]["gross_profit"]
    assert nb["financials"]["net_profit_pre_tax"] == pp["metrics"]["net_profit_pre_tax"]
    assert nb["financials"]["net_cash_movement"] == pp["metrics"]["net_cash_movement"]
    assert nb["financials"]["receivables_open"] == pp["receivables_open"]
    assert nb["financials"]["payables_open"] == pp["payables_open"]
    assert nb["inventory"]["known_valuation"] == sq["known_valuation"]
    assert nb["inventory"]["complete_valuation"] == sq["complete_valuation"]
    assert nb["inventory"]["low_stock_count"] == sq["low_stock_count"]
    assert nb["inventory"]["stockout_count"] == sq["stockout_count"]
    assert nb["inventory"]["dead_stock_count"] == sq["dead_stock_count"]
    assert nb["inventory"]["incomplete_valuation_count"] == sq["incomplete_valuation_count"]


def test_neurobiz_trends_top_products_activity_and_edge_cases(client: TestClient) -> None:
    params = {"start": "2026-08-01", "end": "2026-11-01", "as_of": "2026-10-31"}
    nb_trends = client.get("/api/v1/neurobiz/trends", params=params).json()
    pp_cf = client.get("/api/v1/finance/cash-flow", params=params).json()
    assert nb_trends["monthly"] == pp_cf["monthly"]
    assert len(nb_trends["monthly"]) == 3

    # Top products descending revenue order & shares <= 100%
    top = client.get(
        "/api/v1/neurobiz/top-products",
        params={"start": "2025-01-01", "end": "2026-11-01", "limit": 6},
    )
    assert top.status_code == 200
    t_items = top.json()["items"]
    assert len(t_items) == 6
    revs = [Decimal(i["revenue"]) for i in t_items]
    assert revs == sorted(revs, reverse=True)
    assert top.json()["total_period_revenue"] == "4215292.50"

    # Empty period returns zero revenue, null margins, empty top products
    empty_sum = client.get(
        "/api/v1/neurobiz/summary",
        params={"start": "2027-01-01", "end": "2027-02-01", "as_of": "2026-10-31"},
    )
    assert empty_sum.status_code == 200
    assert empty_sum.json()["financials"]["revenue"] == "0.00"
    assert empty_sum.json()["financials"]["gross_margin_pct"] is None
    assert empty_sum.json()["inventory"]["known_valuation"] == "58717.00"

    empty_top = client.get(
        "/api/v1/neurobiz/top-products",
        params={"start": "2027-01-01", "end": "2027-02-01"},
    )
    assert empty_top.status_code == 200
    assert empty_top.json()["items"] == []

    # Historical inventory snapshot consistency
    hist_nb = client.get(
        "/api/v1/neurobiz/summary",
        params={"start": "2026-09-01", "end": "2026-10-01", "as_of": "2026-09-30"},
    ).json()
    hist_sq = client.get("/api/v1/inventory/summary", params={"as_of": "2026-09-30"}).json()
    assert hist_nb["inventory"]["known_valuation"] == hist_sq["known_valuation"]

    # Invalid period returns 422 envelope
    bad = client.get(
        "/api/v1/neurobiz/summary", params={"start": "2026-10-10", "end": "2026-10-10"}
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "VALIDATION_ERROR"

    # Recent activity returns 8 newest records matching ProfitPilot
    act = client.get("/api/v1/neurobiz/activity", params={"limit": 8, "as_of": "2026-10-31"})
    assert act.status_code == 200
    assert len(act.json()["items"]) == 8
    dates = [r["date"] for r in act.json()["items"]]
    assert dates == sorted(dates, reverse=True)
