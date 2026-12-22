"""Integration tests for P05 schema, seed, views, append-only ledger, and ground truth.

Connects to PostgreSQL using the restricted runtime role (`DATABASE_URL` / `nexora_app`).
Verifies all 11 checks from P05 Part 6 against the seeded Bluebird Stationers dataset.
"""

from __future__ import annotations

import json
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.models.business import (
    Organisation,
    Product,
    Sale,
    SaleItem,
    StockBalance,
    StockMovement,
)
from app.services.finance import (
    calculate_cash_movement,
    calculate_payables_as_of,
    calculate_profit_summary,
    calculate_receivables_as_of,
)
from app.services.inventory import (
    calculate_inventory_valuation,
    calculate_stock_balances,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
TRUTH_PATH = REPO_ROOT / "data" / "synthetic" / "generated" / "bluebird_v1_ground_truth.json"


@pytest.fixture(scope="module")
def ground_truth() -> dict[str, object]:
    if not TRUTH_PATH.exists():
        pytest.skip("Generated ground-truth JSON missing; run data/synthetic/generator.py first.")
    data: dict[str, object] = json.loads(TRUTH_PATH.read_text(encoding="utf-8"))
    return data


@pytest.fixture()
def db_session() -> Session:
    engine = create_engine(get_settings().database_url, pool_pre_ping=True)
    session = Session(engine)
    try:
        yield session
    finally:
        session.rollback()
        session.close()
        engine.dispose()


@pytest.fixture()
def bluebird_org_id(db_session: Session) -> uuid.UUID:
    org_id = db_session.execute(
        select(Organisation.id).where(Organisation.slug == "bluebird-stationers")
    ).scalar_one_or_none()
    if org_id is None:
        pytest.skip("Bluebird dataset not seeded; run backend/scripts/seed_bluebird.py first.")
    return org_id


def test_revenue_and_profit_match_ground_truth(
    db_session: Session, bluebird_org_id: uuid.UUID, ground_truth: dict[str, object]
) -> None:
    fin_gt = ground_truth["finance_totals"]
    assert isinstance(fin_gt, dict)
    start = date.fromisoformat(str(ground_truth["period_start"]))
    end = date.fromisoformat(str(ground_truth["period_end_exclusive"]))

    summary = calculate_profit_summary(db_session, bluebird_org_id, start, end)
    assert summary.status == fin_gt["status"]
    assert summary.revenue == Decimal(str(fin_gt["revenue"]))
    assert summary.cogs == Decimal(str(fin_gt["cogs"]))
    assert summary.gross_profit == Decimal(str(fin_gt["gross_profit"]))
    assert summary.operating_expenses == Decimal(str(fin_gt["operating_expenses"]))
    assert summary.non_operating_expenses_excluded == Decimal(
        str(fin_gt["non_operating_expenses_excluded"])
    )
    assert summary.net_profit_pre_tax_simplified == Decimal(
        str(fin_gt["net_profit_pre_tax_simplified"])
    )
    assert summary.refunds_subtracted == Decimal(str(fin_gt["refunds_subtracted"]))
    assert summary.cancelled_sales_excluded == Decimal(str(fin_gt["cancelled_sales_excluded"]))

    cash = calculate_cash_movement(db_session, bluebird_org_id, start, end)
    assert cash.cash_in == Decimal(str(fin_gt["cash_in_transactions"]))
    assert cash.cash_out == Decimal(str(fin_gt["cash_out_transactions"]))
    assert cash.net_cash_movement == Decimal(str(fin_gt["net_cash_transactions"]))


def test_refund_and_cancellation_rules_oct_2026(
    db_session: Session, bluebird_org_id: uuid.UUID
) -> None:
    # In October 2026, BS-202610-R201 refunds ₹240.00 (2 x ₹120) and BS-202610-S202 cancels ₹600.00.
    oct_summary = calculate_profit_summary(
        db_session, bluebird_org_id, date(2026, 10, 1), date(2026, 11, 1)
    )
    assert oct_summary.refunds_subtracted == Decimal("240.00")
    assert oct_summary.cancelled_sales_excluded == Decimal("600.00")

    # Cross-month refund BS-202609-R101 reduces September 2026, not August 2026.
    sep_summary = calculate_profit_summary(
        db_session, bluebird_org_id, date(2026, 9, 1), date(2026, 10, 1)
    )
    assert sep_summary.refunds_subtracted > Decimal("0.00")
    aug_summary = calculate_profit_summary(
        db_session, bluebird_org_id, date(2026, 8, 1), date(2026, 9, 1)
    )
    assert aug_summary.refunds_subtracted == Decimal("0.00")


def test_stock_balances_cache_matches_ledger_and_worked_examples(
    db_session: Session, bluebird_org_id: uuid.UUID, ground_truth: dict[str, object]
) -> None:
    inv_gt = ground_truth["inventory_summary"]
    sku_gt = ground_truth["sku_balances"]
    assert isinstance(inv_gt, dict) and isinstance(sku_gt, dict)
    as_of = date.fromisoformat(str(ground_truth["as_of_date"]))

    inv = calculate_inventory_valuation(db_session, bluebird_org_id, as_of)
    assert inv.status == "incomplete"
    assert inv.known_stock_value == Decimal(str(inv_gt["known_stock_value"]))
    assert list(inv.incomplete_skus) == inv_gt["incomplete_skus"]
    assert list(inv.stockout_skus) == inv_gt["stockout_skus"]
    assert list(inv.low_stock_skus) == inv_gt["low_stock_skus"]
    assert list(inv.dead_stock_skus) == inv_gt["dead_stock_skus"]
    assert list(inv.new_item_skus) == inv_gt["new_item_skus"]
    assert list(inv.no_reorder_skus) == inv_gt["no_reorder_skus"]

    balances = calculate_stock_balances(db_session, bluebird_org_id, as_of)
    by_sku = {item.sku: item for item in balances}
    # Verify exact worked example BB-PEN-001
    pen = by_sku["BB-PEN-001"]
    assert pen.quantity == Decimal("42.000")
    assert pen.avg_cost == Decimal("77.8571")
    assert pen.value == Decimal("3270.00")
    assert "low_stock" in pen.flags

    # Verify missing cost SKU stays None / incomplete (never 0)
    spc = by_sku["BB-SPC-021"]
    assert spc.quantity == Decimal("12.000")
    assert spc.avg_cost is None
    assert spc.value is None
    assert spc.cost_status == "incomplete"
    assert "incomplete_cost" in spc.flags
    assert "no_reorder" in spc.flags

    # Verify new product grace period vs dead stock
    new_item = by_sku["BB-NEW-050"]
    assert "new_item" in new_item.flags
    assert "dead_stock" not in new_item.flags
    dead_item = by_sku["BB-CRT-088"]
    assert "dead_stock" in dead_item.flags
    assert dead_item.inventory_aging_bucket == "91_to_180"

    # Cache table stock_balances matches ledger replay row-for-row
    cached_rows = db_session.execute(
        select(StockBalance).where(StockBalance.organisation_id == bluebird_org_id)
    ).scalars().all()
    assert len(cached_rows) == len(by_sku)
    cached_by_pid = {r.product_id: r for r in cached_rows}
    for item in by_sku.values():
        cached = cached_by_pid[item.product_id]
        assert cached.quantity == item.quantity
        assert cached.avg_cost == item.avg_cost
        assert cached.value == item.value
        assert cached.status == item.cost_status


def test_missing_sale_cost_makes_profit_incomplete_in_rolled_back_tx(
    db_session: Session, bluebird_org_id: uuid.UUID
) -> None:
    """Insert a temporary sale with unit_cost_at_sale=NULL and verify incomplete profit."""
    prod_id = db_session.execute(
        select(Product.id).where(
            Product.organisation_id == bluebird_org_id,
            Product.sku == "BB-PEN-001",
        )
    ).scalar_one()
    tmp_sale_id = uuid.uuid4()
    db_session.add(
        Sale(
            id=tmp_sale_id,
            organisation_id=bluebird_org_id,
            sale_number="TMP-MISSING-COST-TEST",
            sale_date=date(2026, 10, 29),
            status="completed",
            payment_status="paid",
            currency="INR",
            source_type="system",
        )
    )
    db_session.add(
        SaleItem(
            id=uuid.uuid4(),
            organisation_id=bluebird_org_id,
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
    db_session.flush()

    summary = calculate_profit_summary(
        db_session, bluebird_org_id, date(2026, 10, 1), date(2026, 11, 1)
    )
    assert summary.status == "incomplete"
    assert summary.cogs is None
    assert summary.gross_profit is None
    assert summary.net_profit_pre_tax_simplified is None
    assert summary.incomplete_reasons == ("missing_unit_cost_at_sale:1",)


def test_ar_ap_views_match_service_and_ground_truth(
    db_session: Session, bluebird_org_id: uuid.UUID, ground_truth: dict[str, object]
) -> None:
    ar_gt = ground_truth["receivables_as_of"]
    ap_gt = ground_truth["payables_as_of"]
    assert isinstance(ar_gt, dict) and isinstance(ap_gt, dict)
    as_of = date.fromisoformat(str(ground_truth["as_of_date"]))

    ar = calculate_receivables_as_of(db_session, bluebird_org_id, as_of)
    ap = calculate_payables_as_of(db_session, bluebird_org_id, as_of)
    assert ar.total_open == Decimal(str(ar_gt["total_open"]))
    assert ap.total_open == Decimal(str(ap_gt["total_open"]))
    assert {k: str(v) for k, v in ar.by_bucket.items()} == ar_gt["by_bucket"]
    assert {k: str(v) for k, v in ap.by_bucket.items()} == ap_gt["by_bucket"]

    # Compare live PostgreSQL views v_receivables / v_payables against service as of DB CURRENT_DATE
    db_today: date = db_session.execute(text("SELECT CURRENT_DATE")).scalar_one()
    ar_today = calculate_receivables_as_of(db_session, bluebird_org_id, db_today)
    ap_today = calculate_payables_as_of(db_session, bluebird_org_id, db_today)

    ar_view_rows = db_session.execute(
        text(
            "SELECT invoice_number, paid_amount, open_balance, aging_bucket "
            "FROM v_receivables WHERE organisation_id = :org_id ORDER BY invoice_number"
        ),
        {"org_id": bluebird_org_id},
    ).all()
    assert len(ar_view_rows) == len(ar_today.rows)
    ar_map = {r.invoice_number: r for r in ar_today.rows}
    for inv_no, paid, open_bal, bucket in ar_view_rows:
        assert Decimal(paid) == ar_map[inv_no].paid_amount
        assert Decimal(open_bal) == ar_map[inv_no].open_balance
        assert bucket == ar_map[inv_no].aging_bucket

    ap_view_rows = db_session.execute(
        text(
            "SELECT invoice_number, paid_amount, open_balance, aging_bucket "
            "FROM v_payables WHERE organisation_id = :org_id ORDER BY invoice_number"
        ),
        {"org_id": bluebird_org_id},
    ).all()
    assert len(ap_view_rows) == len(ap_today.rows)
    ap_map = {r.invoice_number: r for r in ap_today.rows}
    for inv_no, paid, open_bal, bucket in ap_view_rows:
        assert Decimal(paid) == ap_map[inv_no].paid_amount
        assert Decimal(open_bal) == ap_map[inv_no].open_balance
        assert bucket == ap_map[inv_no].aging_bucket


def test_stock_movements_is_append_only_for_nexora_app(
    db_session: Session, bluebird_org_id: uuid.UUID
) -> None:
    sample_id = db_session.execute(
        select(StockMovement.id)
        .where(StockMovement.organisation_id == bluebird_org_id)
        .limit(1)
    ).scalar_one()

    with pytest.raises(DBAPIError):
        db_session.execute(
            text("UPDATE stock_movements SET quantity_signed = 999 WHERE id = :id"),
            {"id": sample_id},
        )
    db_session.rollback()

    with pytest.raises(DBAPIError):
        db_session.execute(
            text("DELETE FROM stock_movements WHERE id = :id"),
            {"id": sample_id},
        )
    db_session.rollback()


def test_seeded_row_counts_match_ground_truth(
    db_session: Session, bluebird_org_id: uuid.UUID, ground_truth: dict[str, object]
) -> None:
    counts_gt = ground_truth["record_counts"]
    assert isinstance(counts_gt, dict)
    mv_cnt = db_session.execute(
        select(func.count())
        .select_from(StockMovement)
        .where(StockMovement.organisation_id == bluebird_org_id)
    ).scalar_one()
    assert int(mv_cnt) == counts_gt["stock_movements"]
    sale_cnt = db_session.execute(
        select(func.count())
        .select_from(Sale)
        .where(Sale.organisation_id == bluebird_org_id)
    ).scalar_one()
    assert int(sale_cnt) == counts_gt["sales"]
