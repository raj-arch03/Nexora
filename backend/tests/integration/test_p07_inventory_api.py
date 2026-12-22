"""Integration tests for P07 SupplyIQ FastAPI endpoints against live PostgreSQL.

Connects via the restricted runtime role (`DATABASE_URL` / `nexora_app`).
Verifies all 12 checks from P07 Part 6: ground-truth reconciliation, ledger/cache parity,
weighted-average costing, missing cost incomplete, reorder/stockout/dead-stock/new-item,
historical snapshot dates, search/filters, product detail, PO history, ProfitPilot health.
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


def test_inventory_summary_and_valuation_match_ground_truth(
    client: TestClient, ground_truth: dict[str, object]
) -> None:
    inv_gt = ground_truth["inventory_summary"]
    assert isinstance(inv_gt, dict)

    resp = client.get("/api/v1/inventory/summary", params={"as_of": "2026-10-31"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["definition_version"] == "inv-defs-v1"
    assert body["costing_method"] == "weighted_average"
    assert body["status"] == "incomplete"
    assert body["known_valuation"] == inv_gt["known_stock_value"] == "58717.00"
    assert body["complete_valuation"] is None
    assert body["incomplete_skus"] == ["BB-SPC-021"]
    assert body["stockout_count"] == len(inv_gt["stockout_skus"])
    assert body["low_stock_count"] == len(inv_gt["low_stock_skus"])
    assert body["dead_stock_count"] == len(inv_gt["dead_stock_skus"])
    assert body["new_item_count"] == len(inv_gt["new_item_skus"])
    assert body["no_reorder_count"] == len(inv_gt["no_reorder_skus"])
    assert body["cache_in_sync"] is True
    assert isinstance(body["total_units_on_hand"], str)
    assert isinstance(body["known_valuation"], str)

    val_resp = client.get("/api/v1/inventory/valuation", params={"as_of": "2026-10-31"})
    assert val_resp.status_code == 200
    val_body = val_resp.json()
    assert val_body["status"] == "incomplete"
    assert val_body["known_stock_value"] == "58717.00"
    assert val_body["complete_stock_value"] is None
    assert val_body["valued_sku_count"] == 12
    assert val_body["incomplete_sku_count"] == 1


def test_stock_balances_cache_matches_ledger_and_worked_examples(
    client: TestClient, ground_truth: dict[str, object]
) -> None:
    sku_gt = ground_truth["sku_balances"]
    assert isinstance(sku_gt, dict)

    bal_resp = client.get("/api/v1/inventory/balances", params={"as_of": "2026-10-31"})
    assert bal_resp.status_code == 200
    bal_body = bal_resp.json()
    assert bal_body["cache_checked"] is True
    assert bal_body["cache_in_sync"] is True

    by_sku = {item["sku"]: item for item in bal_body["items"]}
    # Worked example BB-PEN-001
    assert by_sku["BB-PEN-001"]["ledger_quantity"] == "42.000"
    assert by_sku["BB-PEN-001"]["ledger_avg_cost"] == "77.8571"
    assert by_sku["BB-PEN-001"]["ledger_value"] == "3270.00"
    # BB-NBK-014
    assert by_sku["BB-NBK-014"]["ledger_quantity"] == "44.000"
    assert by_sku["BB-NBK-014"]["ledger_avg_cost"] == "42.0000"
    assert by_sku["BB-NBK-014"]["ledger_value"] == "1848.00"
    # Missing cost BB-SPC-021 stays null / incomplete
    assert by_sku["BB-SPC-021"]["ledger_avg_cost"] is None
    assert by_sku["BB-SPC-021"]["ledger_value"] is None
    assert by_sku["BB-SPC-021"]["cost_status"] == "incomplete"


def test_alerts_dead_stock_and_new_item_grace_rules(client: TestClient) -> None:
    resp = client.get("/api/v1/inventory/alerts", params={"as_of": "2026-10-31"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["dead_stock_days"] == 90
    assert body["new_item_grace_skus"] == ["BB-NEW-050"]

    alert_pairs = {(a["sku"], a["alert_type"]) for a in body["items"]}
    assert ("BB-INK-030", "stockout") in alert_pairs
    assert ("BB-PEN-001", "low_stock") in alert_pairs
    assert ("BB-NBK-014", "low_stock") in alert_pairs
    assert ("BB-CRT-088", "dead_stock") in alert_pairs
    assert ("BB-SPC-021", "incomplete_cost") in alert_pairs
    assert ("BB-SPC-021", "no_reorder") in alert_pairs
    assert ("BB-NEW-050", "dead_stock") not in alert_pairs

    age_resp = client.get("/api/v1/inventory/aging", params={"as_of": "2026-10-31"})
    assert age_resp.status_code == 200
    buckets = {b["bucket"]: b for b in age_resp.json()["buckets"]}
    assert "BB-CRT-088" in buckets["91_to_180"]["skus"]
    assert "BB-NEW-050" in buckets["new_item"]["skus"]
    assert "BB-SPC-021" in buckets["over_180"]["skus"]


def test_historical_snapshot_date_excludes_later_movements(client: TestClient) -> None:
    # BB-PEN-001: 30@75 on 2026-09-30 -> +40@80 on 2026-10-05 -> sales/refund -> 42 on 2026-10-31
    sep30 = client.get("/api/v1/inventory/products/BB-PEN-001", params={"as_of": "2026-09-30"})
    assert sep30.status_code == 200
    p_sep = sep30.json()["product"]
    assert p_sep["on_hand"] == "30.000"
    assert p_sep["avg_cost"] == "75.0000"
    assert p_sep["inventory_value"] == "2250.00"

    oct05 = client.get("/api/v1/inventory/products/BB-PEN-001", params={"as_of": "2026-10-05"})
    assert oct05.status_code == 200
    p_oct5 = oct05.json()["product"]
    assert p_oct5["on_hand"] == "70.000"
    assert p_oct5["avg_cost"] == "77.8571"
    assert p_oct5["inventory_value"] == "5450.00"

    # BB-NEW-050 was stocked on 2026-10-10; on 2026-09-30 it has 0 units.
    new_sep = client.get("/api/v1/inventory/products/BB-NEW-050", params={"as_of": "2026-09-30"})
    assert new_sep.status_code == 200
    assert new_sep.json()["product"]["on_hand"] == "0.000"


def test_search_filters_product_detail_and_po_history(client: TestClient) -> None:
    filtered = client.get(
        "/api/v1/inventory/products",
        params={"as_of": "2026-10-31", "category": "Writing", "status": "low_stock"},
    )
    assert filtered.status_code == 200
    skus = [item["sku"] for item in filtered.json()["items"]]
    assert skus == ["BB-PEN-001"]

    detail = client.get("/api/v1/inventory/products/BB-PEN-001", params={"as_of": "2026-10-31"})
    assert detail.status_code == 200
    dbody = detail.json()
    bd = dbody["movement_breakdown"]
    closing_check = (
        Decimal(bd["opening_qty"])
        + Decimal(bd["receipts_qty"])
        + Decimal(bd["returns_qty"])
        + Decimal(bd["issues_qty"])
        + Decimal(bd["adjustments_qty"])
    )
    assert closing_check == Decimal(bd["closing_qty"]) == Decimal("42.000")
    assert all(po["sku"] == "BB-PEN-001" for po in dbody["purchase_orders"])
    assert any(po["po_number"] == "PO-2026-081" for po in dbody["purchase_orders"])

    # Purchase order filter by SKU
    po_resp = client.get(
        "/api/v1/inventory/purchase-orders",
        params={"as_of": "2026-10-31", "sku": "BB-INK-030", "status": "ordered"},
    )
    assert po_resp.status_code == 200
    po_items = po_resp.json()["items"]
    assert any(p["po_number"] == "PO-2026-092" for p in po_items)

    # Stock movements invalid date range -> 422
    bad_mv = client.get(
        "/api/v1/inventory/stock-movements",
        params={"start": "2026-10-15", "end": "2026-10-10"},
    )
    assert bad_mv.status_code == 422
    assert bad_mv.json()["error"]["code"] == "VALIDATION_ERROR"

    # Unknown product -> 404 envelope
    missing = client.get("/api/v1/inventory/products/DOES-NOT-EXIST")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"


def test_profitpilot_api_remains_healthy(client: TestClient) -> None:
    resp = client.get(
        "/api/v1/finance/summary",
        params={"start": "2025-01-01", "end": "2026-11-01", "as_of": "2026-10-31"},
    )
    assert resp.status_code == 200
    assert resp.json()["metrics"]["revenue"] == "4215292.50"
