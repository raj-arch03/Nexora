"""Integration tests for P06 ProfitPilot FastAPI endpoints against live PostgreSQL.

Uses the restricted runtime role (`DATABASE_URL` / `nexora_app`) via FastAPI TestClient.
Verifies exact Decimal strings, ground-truth reconciliation, date filters, refunds,
cancellations, missing costs -> incomplete, zero-revenue margin, AR/AP historical as-of
vs live `v_receivables`/`v_payables` view, transaction detail, and invoice detail.
"""

from __future__ import annotations

import json
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.config.settings import get_settings
from app.main import app
from app.models.business import Organisation, Product, Sale, SaleItem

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


def test_finance_summary_matches_p05_ground_truth_and_strings(
    client: TestClient, ground_truth: dict[str, object]
) -> None:
    fin_gt = ground_truth["finance_totals"]
    ar_gt = ground_truth["receivables_as_of"]
    ap_gt = ground_truth["payables_as_of"]
    assert isinstance(fin_gt, dict) and isinstance(ar_gt, dict) and isinstance(ap_gt, dict)

    resp = client.get(
        "/api/v1/finance/summary",
        params={"start": "2025-01-01", "end": "2026-11-01", "as_of": "2026-10-31"},
    )
    assert resp.status_code == 200
    body = resp.json()

    assert body["definition_version"] == "fin-defs-v1"
    assert body["currency"] == "INR"
    assert body["status"] == "complete"
    assert body["data_source"] == "postgresql_synthetic"
    assert body["period"]["start"] == "2025-01-01"
    assert body["period"]["end_exclusive"] == "2026-11-01"
    assert body["period"]["reference_date"] == "2026-10-31"

    m = body["metrics"]
    for key in (
        "revenue",
        "cogs",
        "gross_profit",
        "operating_expenses",
        "net_profit_pre_tax",
        "cash_in",
        "cash_out",
        "net_cash_movement",
    ):
        assert isinstance(m[key], str), f"{key} must be serialized as JSON string"

    assert m["revenue"] == fin_gt["revenue"] == "4215292.50"
    assert m["cogs"] == fin_gt["cogs"] == "2871791.01"
    assert m["gross_profit"] == fin_gt["gross_profit"] == "1343501.49"
    assert m["operating_expenses"] == fin_gt["operating_expenses"] == "1271083.70"
    assert m["net_profit_pre_tax"] == fin_gt["net_profit_pre_tax_simplified"] == "72417.79"
    assert m["refunds_subtracted"] == fin_gt["refunds_subtracted"]
    assert m["cancelled_sales_excluded"] == fin_gt["cancelled_sales_excluded"]
    assert m["non_operating_expenses_excluded"] == fin_gt["non_operating_expenses_excluded"]
    assert body["receivables_open"] == ar_gt["total_open"] == "73100.00"
    assert body["payables_open"] == ap_gt["total_open"] == "31600.00"


def test_date_filters_zero_revenue_and_validation(
    client: TestClient, ground_truth: dict[str, object]
) -> None:
    monthly_gt = ground_truth["monthly_revenue"]
    assert isinstance(monthly_gt, dict)

    # Selected month (Oct 2026) compares cleanly against Sep 2026.
    oct_resp = client.get(
        "/api/v1/finance/summary",
        params={"start": "2026-10-01", "end": "2026-11-01", "as_of": "2026-10-31"},
    )
    assert oct_resp.status_code == 200
    oct_body = oct_resp.json()
    assert oct_body["metrics"]["revenue"] == monthly_gt["2026-10"]
    assert oct_body["metrics"]["refunds_subtracted"] == "240.00"
    assert oct_body["metrics"]["cancelled_sales_excluded"] == "600.00"
    assert oct_body["comparison"]["previous_start"] == "2026-09-01"
    assert oct_body["comparison"]["previous_end_exclusive"] == "2026-10-01"
    assert oct_body["comparison"]["previous_revenue"] == monthly_gt["2026-09"]

    # Empty future period -> zero revenue, null margins (no divide-by-zero).
    empty_resp = client.get(
        "/api/v1/finance/summary",
        params={"start": "2027-01-01", "end": "2027-02-01", "as_of": "2026-10-31"},
    )
    assert empty_resp.status_code == 200
    em = empty_resp.json()["metrics"]
    assert em["revenue"] == "0.00"
    assert em["gross_margin_pct"] is None
    assert em["net_margin_pct"] is None
    assert empty_resp.json()["comparison"]["revenue_change_pct"] is None

    # Invalid half-open period end <= start -> 422 envelope.
    bad_resp = client.get(
        "/api/v1/finance/summary",
        params={"start": "2026-10-15", "end": "2026-10-15"},
    )
    assert bad_resp.status_code == 422
    assert bad_resp.json()["error"]["code"] == "VALIDATION_ERROR"


def test_cash_flow_monthly_series_matches_summary(
    client: TestClient, ground_truth: dict[str, object]
) -> None:
    monthly_gt = ground_truth["monthly_revenue"]
    assert isinstance(monthly_gt, dict)

    resp = client.get(
        "/api/v1/finance/cash-flow",
        params={"start": "2025-01-01", "end": "2026-11-01", "as_of": "2026-10-31"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["monthly"]) == 22
    by_month = {m["month"]: m for m in body["monthly"]}
    assert by_month["2026-10"]["revenue"] == monthly_gt["2026-10"]
    assert by_month["2026-09"]["revenue"] == monthly_gt["2026-09"]
    total_rev = sum(Decimal(m["revenue"]) for m in body["monthly"])
    assert str(total_rev) == "4215292.50"


def test_ar_ap_historical_as_of_vs_live_view(client: TestClient) -> None:
    # INV-2026-0311 issued 2026-10-12 (2400.00); PMT-2026-101 paid 1000.00 on 2026-10-25.
    before_resp = client.get("/api/v1/finance/receivables", params={"as_of": "2026-10-20"})
    assert before_resp.status_code == 200
    before_body = before_resp.json()
    assert before_body["aging_source"] == "historical_as_of_allocations"
    before_inv = {i["invoice_number"]: i for i in before_body["items"]}
    assert before_inv["INV-2026-0311"]["paid_amount"] == "0.00"
    assert before_inv["INV-2026-0311"]["open_balance"] == "2400.00"
    # INV-2026-0318 issued 2026-10-24 must not appear as of 2026-10-20.
    assert "INV-2026-0318" not in before_inv

    after_resp = client.get("/api/v1/finance/receivables", params={"as_of": "2026-10-31"})
    assert after_resp.status_code == 200
    after_body = after_resp.json()
    assert after_body["total_open"] == "73100.00"
    after_inv = {i["invoice_number"]: i for i in after_body["items"]}
    assert after_inv["INV-2026-0311"]["paid_amount"] == "1000.00"
    assert after_inv["INV-2026-0311"]["open_balance"] == "1400.00"
    assert after_inv["INV-2026-0311"]["aging_bucket"] == "not_yet_due"
    # Cancelled INV-2026-0300 and fully paid INV-2026-0318 excluded.
    assert "INV-2026-0300" not in after_inv
    assert "INV-2026-0318" not in after_inv

    # Query with DB CURRENT_DATE exercises live PostgreSQL view v_receivables / v_payables.
    engine = create_engine(get_settings().database_url, pool_pre_ping=True)
    with Session(engine) as s:
        db_today: date = s.execute(text("SELECT CURRENT_DATE")).scalar_one()
    engine.dispose()

    live_ar = client.get("/api/v1/finance/receivables", params={"as_of": db_today.isoformat()})
    live_ap = client.get("/api/v1/finance/payables", params={"as_of": db_today.isoformat()})
    assert live_ar.status_code == 200 and live_ap.status_code == 200
    assert live_ar.json()["aging_source"] == "pg_view_current_date"
    assert live_ap.json()["aging_source"] == "pg_view_current_date"
    assert live_ar.json()["total_open"] == "73100.00"
    assert live_ap.json()["total_open"] == "31600.00"


def test_transaction_and_invoice_detail_match_source_records(client: TestClient) -> None:
    tx_resp = client.get(
        "/api/v1/finance/transactions",
        params={"start": "2026-10-01", "end": "2026-11-01", "search": "BS-202610-R201"},
    )
    assert tx_resp.status_code == 200
    tx_items = tx_resp.json()["items"]
    assert len(tx_items) == 1
    assert tx_items[0]["amount"] == "-240.00"

    detail_resp = client.get(f"/api/v1/finance/transactions/sale/{tx_items[0]['id']}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["reference"] == "BS-202610-R201"
    assert detail["linked_refund_of_sale_number"] == "BS-202610-S201"
    assert len(detail["lines"]) == 1
    assert detail["lines"][0]["sku"] == "BB-PEN-001"

    # Invoice detail with partial payment allocation before vs after payment date.
    inv_resp = client.get(
        "/api/v1/finance/invoices",
        params={"direction": "sales", "as_of": "2026-10-31"},
    )
    assert inv_resp.status_code == 200
    inv_map = {i["invoice_number"]: i for i in inv_resp.json()["items"]}
    inv_id = inv_map["INV-2026-0311"]["id"]

    inv_det_after = client.get(f"/api/v1/finance/invoices/{inv_id}", params={"as_of": "2026-10-31"})
    assert inv_det_after.status_code == 200
    assert inv_det_after.json()["open_balance"] == "1400.00"
    assert len(inv_det_after.json()["allocations"]) == 1
    assert inv_det_after.json()["allocations"][0]["payment_ref"] == "PMT-2026-101"

    inv_det_before = client.get(
        f"/api/v1/finance/invoices/{inv_id}", params={"as_of": "2026-10-20"}
    )
    assert inv_det_before.status_code == 200
    assert inv_det_before.json()["open_balance"] == "2400.00"
    assert len(inv_det_before.json()["allocations"]) == 0

    # Unknown ID returns standard 404 envelope.
    missing = client.get(f"/api/v1/finance/invoices/{uuid.uuid4()}")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"


def test_missing_cost_sale_returns_incomplete_via_api() -> None:
    engine = create_engine(get_settings().database_url, pool_pre_ping=True)
    session = Session(engine)
    try:
        org_id = session.execute(
            select(Organisation.id).where(Organisation.slug == "bluebird-stationers")
        ).scalar_one_or_none()
        if org_id is None:
            pytest.skip("Bluebird dataset not seeded.")
        prod_id = session.execute(
            select(Product.id).where(
                Product.organisation_id == org_id, Product.sku == "BB-PEN-001"
            )
        ).scalar_one()

        tmp_sale_id = uuid.uuid4()
        session.add(
            Sale(
                id=tmp_sale_id,
                organisation_id=org_id,
                sale_number="TMP-API-MISSING-COST",
                sale_date=date(2026, 10, 29),
                status="completed",
                payment_status="paid",
                currency="INR",
                source_type="system",
            )
        )
        session.add(
            SaleItem(
                id=uuid.uuid4(),
                organisation_id=org_id,
                sale_id=tmp_sale_id,
                product_id=prod_id,
                line_number=1,
                quantity=Decimal("1.000"),
                unit_price=Decimal("120.00"),
                discount=Decimal("0.00"),
                line_net=Decimal("120.00"),
                tax_amount=Decimal("0.00"),
                unit_cost_at_sale=None,
                source_type="system",
            )
        )
        session.flush()

        def _override_session() -> Session:  # type: ignore[misc]
            yield session

        app.dependency_overrides[get_db] = _override_session
        with TestClient(app) as tc:
            resp = tc.get(
                "/api/v1/finance/summary",
                params={"start": "2026-10-01", "end": "2026-11-01", "as_of": "2026-10-31"},
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "incomplete"
        assert body["metrics"]["cogs"] is None
        assert body["metrics"]["gross_profit"] is None
        assert body["metrics"]["net_profit_pre_tax"] is None
        assert len(body["incomplete_reasons"]) == 1
    finally:
        app.dependency_overrides.clear()
        session.rollback()
        session.close()
        engine.dispose()
