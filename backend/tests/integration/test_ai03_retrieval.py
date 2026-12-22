"""Integration tests for AI03 typed structured business retrieval against PostgreSQL."""

from __future__ import annotations

from collections.abc import Generator, Mapping
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.config.settings import get_settings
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


def _exec(client: TestClient, tool_name: str, arguments: Mapping[str, object]) -> dict[str, Any]:
    resp = client.post(
        "/api/v1/ai/retrieval/execute",
        json={"tool_name": tool_name, "arguments": dict(arguments)},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()  # type: ignore[no-any-return]


def test_1_october_2026_net_profit(client: TestClient) -> None:
    res = _exec(
        client,
        "finance.summary",
        {"start": "2026-10-01", "end": "2026-11-01", "as_of": "2026-10-31"},
    )
    ev = res["evidence"][0]
    assert ev["source_module"] == "profitpilot"
    assert ev["evidence_kind"] == "period_metric"
    assert ev["definition_version"] == "fin-defs-v1"
    assert ev["currency"] == "INR"
    assert ev["navigation_url"] == "/profitpilot"
    assert ev["evidence_id"].startswith("ev_")
    facts = ev["facts"]
    assert facts["revenue"] == "42645.00"
    assert facts["cogs"] == "30653.01"
    assert facts["gross_profit"] == "11991.99"
    assert facts["operating_expenses"] == "61150.00"
    assert facts["net_profit_pre_tax"] == "-49158.01"


def test_2_low_stock_products(client: TestClient) -> None:
    res = _exec(client, "inventory.low_stock", {"as_of": "2026-10-31"})
    ev = res["evidence"][0]
    assert ev["evidence_kind"] == "point_in_time_snapshot"
    skus = sorted(item["sku"] for item in ev["facts"]["items"])
    assert skus == ["BB-NBK-014", "BB-PEN-001"]


def test_3_bb_pen_001_inventory(client: TestClient) -> None:
    res = _exec(
        client,
        "inventory.product",
        {"sku": "BB-PEN-001", "as_of": "2026-10-31", "history_limit": 10},
    )
    ev = res["evidence"][0]
    assert ev["source_ref"] == "product:BB-PEN-001"
    assert ev["evidence_kind"] == "point_in_time_snapshot"
    assert ev["definition_version"] == "inv-defs-v1"
    facts = ev["facts"]
    assert facts["on_hand"] == "42.000"
    assert facts["avg_cost"] == "77.8571"
    assert facts["inventory_value"] == "3270.00"
    assert facts["primary_status"] == "low_stock"
    assert len(facts["recent_movements"]) > 0


def test_4_bb_spc_021_missing_cost_remains_null(client: TestClient) -> None:
    res = _exec(client, "inventory.product", {"sku": "BB-SPC-021", "as_of": "2026-10-31"})
    ev = res["evidence"][0]
    assert ev["data_status"] == "incomplete"
    facts = ev["facts"]
    assert facts["avg_cost"] is None
    assert facts["inventory_value"] is None
    assert facts["cost_status"] == "incomplete"

    val = _exec(client, "inventory.valuation", {"as_of": "2026-10-31"})["evidence"][0]
    assert val["data_status"] == "incomplete"
    assert val["facts"]["known_valuation"] == "58717.00"
    assert val["facts"]["complete_valuation"] is None
    assert "BB-SPC-021" in val["facts"]["incomplete_skus"]


def test_5_revenue_forecast_and_metrics(client: TestClient) -> None:
    res = _exec(client, "forecast.revenue", {"horizon": 6})
    ev = res["evidence"][0]
    assert ev["source_module"] == "pulse"
    assert ev["evidence_kind"] == "forecast_estimate"
    assert ev["data_status"] == "ok"
    assert ev["navigation_url"] == "/pulse"
    models = {m["method"]: m for m in ev["facts"]["models"]}
    assert models["seasonal_naive"]["metrics"]["mae"] == "49771.84"
    assert models["seasonal_naive"]["metrics"]["interval_coverage_pct"] is None
    assert models["statsmodels_ets"]["metrics"]["mae"] == "50618.07"
    assert models["statsmodels_ets"]["metrics"]["interval_coverage_pct"] == "40.00"
    assert len(models["statsmodels_ets"]["points"]) == 6
    assert models["statsmodels_ets"]["points"][0]["lower"] is not None


def test_6_insufficient_forecast_history(client: TestClient) -> None:
    for sku in ("BB-NEW-050", "BB-SPC-021", "BB-CRT-088"):
        res = _exec(client, "forecast.demand", {"sku": sku, "horizon": 6})
        ev = res["evidence"][0]
        assert ev["evidence_kind"] == "forecast_estimate"
        assert ev["data_status"] == "insufficient_data"
        assert ev["facts"]["models"][1]["points"] == []
        assert ev["facts"]["models"][1]["metrics"]["mae"] is None


def test_7_empty_reporting_period(client: TestClient) -> None:
    res = _exec(
        client,
        "finance.summary",
        {"start": "2024-01-01", "end": "2024-02-01", "as_of": "2026-10-31"},
    )
    ev = res["evidence"][0]
    assert ev["data_status"] == "empty"
    assert ev["facts"]["revenue"] == "0.00"
    assert ev["facts"]["gross_margin_pct"] is None
    assert ev["facts"]["net_margin_pct"] is None


def test_8_invalid_dates_unknown_sku_and_disallowed_args(client: TestClient) -> None:
    # Invalid period (end <= start)
    r_bad_period = client.post(
        "/api/v1/ai/retrieval/execute",
        json={
            "tool_name": "finance.summary",
            "arguments": {"start": "2026-11-01", "end": "2026-10-01"},
        },
    )
    assert r_bad_period.status_code == 422

    # Bad date string
    r_bad_str = client.post(
        "/api/v1/ai/retrieval/execute",
        json={
            "tool_name": "finance.summary",
            "arguments": {"start": "not-a-date", "end": "2026-11-01"},
        },
    )
    assert r_bad_str.status_code == 422

    # Unknown SKU
    r_sku = client.post(
        "/api/v1/ai/retrieval/execute",
        json={"tool_name": "inventory.product", "arguments": {"sku": "BB-DOES-NOT-EXIST"}},
    )
    assert r_sku.status_code == 404

    # Unknown tool / SQL attempt rejected cleanly
    r_tool = client.post(
        "/api/v1/ai/retrieval/execute",
        json={"tool_name": "sql.query", "arguments": {"query": "SELECT * FROM sales"}},
    )
    assert r_tool.status_code == 422

    # Extra arbitrary field rejected (`extra="forbid"`)
    r_extra = client.post(
        "/api/v1/ai/retrieval/execute",
        json={"tool_name": "inventory.low_stock", "arguments": {"sql": "DROP TABLE products"}},
    )
    assert r_extra.status_code == 422


def test_9_cross_module_consistency_and_evidence_stability(client: TestClient) -> None:
    tools_resp = client.get("/api/v1/ai/retrieval/tools")
    assert tools_resp.status_code == 200
    assert len(tools_resp.json()) == 15

    params = {"start": "2025-01-01", "end": "2026-11-01", "as_of": "2026-10-31"}
    fin_ev = _exec(client, "finance.summary", params)["evidence"][0]
    inv_ev = _exec(client, "inventory.valuation", {"as_of": "2026-10-31"})["evidence"][0]
    nb_evs = _exec(client, "neurobiz.kpis", params)["evidence"]
    nb_fin, nb_inv = nb_evs[0], nb_evs[1]

    assert nb_fin["evidence_kind"] == "period_metric"
    assert nb_inv["evidence_kind"] == "point_in_time_snapshot"
    assert nb_fin["facts"]["revenue"] == fin_ev["facts"]["revenue"] == "4215292.50"
    assert (
        nb_fin["facts"]["net_profit_pre_tax"]
        == fin_ev["facts"]["net_profit_pre_tax"]
        == "72417.79"
    )
    assert nb_inv["facts"]["known_valuation"] == inv_ev["facts"]["known_valuation"] == "58717.00"
    assert nb_inv["facts"]["complete_valuation"] is None

    # Compare directly with existing REST endpoints
    pp = client.get("/api/v1/finance/summary", params=params).json()
    assert fin_ev["facts"]["revenue"] == pp["metrics"]["revenue"]
    assert nb_fin["facts"]["receivables_open"] == pp["receivables_open"] == "73100.00"
    assert nb_fin["facts"]["payables_open"] == pp["payables_open"] == "31600.00"

    # Stable deterministic evidence ID across repeated calls
    fin_ev_2 = _exec(client, "finance.summary", params)["evidence"][0]
    assert fin_ev["evidence_id"] == fin_ev_2["evidence_id"]
    assert fin_ev["content_sha256"] == fin_ev_2["content_sha256"]

    # Stockouts, dead stock, trends, top products smoke checks
    out_ev = _exec(client, "inventory.stockouts", {"as_of": "2026-10-31"})["evidence"][0]
    assert [it["sku"] for it in out_ev["facts"]["items"]] == ["BB-INK-030"]
    dead_ev = _exec(client, "inventory.dead_stock", {"as_of": "2026-10-31"})["evidence"][0]
    assert sorted(it["sku"] for it in dead_ev["facts"]["items"]) == ["BB-CRT-088", "BB-SPC-021"]
    assert "BB-NEW-050" in dead_ev["facts"]["new_item_grace_skus"]
    top_ev = _exec(
        client, "neurobiz.top_products", {"start": "2025-01-01", "end": "2026-11-01", "limit": 3}
    )["evidence"][0]
    assert top_ev["facts"]["items"][0]["sku"] == "BB-PAP-100"
    trends_ev = _exec(client, "neurobiz.trends", params)["evidence"][0]
    assert trends_ev["facts"]["months_count"] == 22

    # AI03+ status reports tools_connected=True; llm_connected tracks configured provider.
    st = client.get("/api/v1/ai/status").json()
    assert st["tools_connected"] is True
    expected_llm = get_settings().llm_provider.strip().lower() not in ("fake", "placeholder")
    assert st["llm_connected"] is expected_llm
    assert isinstance(st["rag_connected"], bool)
