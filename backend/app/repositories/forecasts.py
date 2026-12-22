"""SQLAlchemy repository queries for Nexora Pulse forecasting (`P09`).

Layer rule: repositories build parameterised SQLAlchemy queries only.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.business import Expense, ForecastRecord, Product, Sale, SaleItem


def get_earliest_business_date(session: Session, organisation_id: uuid.UUID) -> date | None:
    min_sale = session.execute(
        select(func.min(Sale.sale_date)).where(Sale.organisation_id == organisation_id)
    ).scalar_one_or_none()
    min_exp = session.execute(
        select(func.min(Expense.expense_date)).where(Expense.organisation_id == organisation_id)
    ).scalar_one_or_none()
    dates = [d for d in (min_sale, min_exp) if isinstance(d, date)]
    return min(dates) if dates else None


def get_monthly_demand_rows(
    session: Session,
    organisation_id: uuid.UUID,
    start_date: date,
    end_date_exclusive: date,
) -> list[tuple[uuid.UUID, str, int, int, Decimal]]:
    """Aggregate completed minus refunded sold quantities per (product, year, month)."""
    sign = case((Sale.status == "refund", Decimal("-1")), else_=Decimal("1"))
    year_col = func.extract("year", Sale.sale_date).label("yr")
    month_col = func.extract("month", Sale.sale_date).label("mo")
    qty_sum = func.sum(sign * SaleItem.quantity).label("net_qty")

    stmt = (
        select(Product.id, Product.sku, year_col, month_col, qty_sum)
        .join(SaleItem, SaleItem.product_id == Product.id)
        .join(Sale, Sale.id == SaleItem.sale_id)
        .where(
            Product.organisation_id == organisation_id,
            SaleItem.organisation_id == organisation_id,
            Sale.organisation_id == organisation_id,
            Sale.sale_date >= start_date,
            Sale.sale_date < end_date_exclusive,
            Sale.status.in_(("completed", "refund")),
        )
        .group_by(Product.id, Product.sku, year_col, month_col)
        .order_by(Product.sku.asc(), year_col.asc(), month_col.asc())
    )
    return [
        (pid, str(sku), int(yr), int(mo), Decimal(net_qty))
        for pid, sku, yr, mo, net_qty in session.execute(stmt).all()
    ]


def get_all_products(session: Session, organisation_id: uuid.UUID) -> list[Product]:
    return list(
        session.execute(
            select(Product)
            .where(Product.organisation_id == organisation_id)
            .order_by(Product.sku.asc())
        )
        .scalars()
        .all()
    )


def get_product_by_sku(
    session: Session, organisation_id: uuid.UUID, sku: str
) -> Product | None:
    return session.execute(
        select(Product).where(
            Product.organisation_id == organisation_id,
            func.upper(Product.sku) == sku.strip().upper(),
        )
    ).scalar_one_or_none()


def insert_forecast_records(session: Session, records: list[ForecastRecord]) -> None:
    session.add_all(records)
    session.flush()


def get_latest_run_id(session: Session, organisation_id: uuid.UUID) -> uuid.UUID | None:
    return session.execute(
        select(ForecastRecord.run_id)
        .where(ForecastRecord.organisation_id == organisation_id)
        .order_by(ForecastRecord.generated_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def get_records_for_run(
    session: Session,
    organisation_id: uuid.UUID,
    run_id: uuid.UUID,
) -> list[tuple[ForecastRecord, str | None, str | None]]:
    """Return forecast rows for `run_id` joined with optional product SKU and name."""
    stmt = (
        select(ForecastRecord, Product.sku, Product.name)
        .outerjoin(Product, Product.id == ForecastRecord.product_id)
        .where(
            ForecastRecord.organisation_id == organisation_id,
            ForecastRecord.run_id == run_id,
        )
        .order_by(
            ForecastRecord.target_metric.asc(),
            Product.sku.asc().nulls_first(),
            ForecastRecord.method.asc(),
        )
    )
    return [(rec, sku, name) for rec, sku, name in session.execute(stmt).all()]


def list_run_ids(
    session: Session, organisation_id: uuid.UUID
) -> list[tuple[uuid.UUID, object, int, date, str, int]]:
    """Return distinct forecast runs ordered newest first."""
    stmt = (
        select(
            ForecastRecord.run_id,
            func.max(ForecastRecord.generated_at).label("gen_at"),
            func.count(ForecastRecord.id).label("row_count"),
            func.max(ForecastRecord.data_through).label("data_through"),
            func.max(ForecastRecord.dataset_version).label("ds_ver"),
            func.max(ForecastRecord.horizon).label("horizon"),
        )
        .where(ForecastRecord.organisation_id == organisation_id)
        .group_by(ForecastRecord.run_id)
        .order_by(func.max(ForecastRecord.generated_at).desc())
    )
    return [
        (rid, gen_at, int(cnt), d_thru, str(ds_ver), int(hor))
        for rid, gen_at, cnt, d_thru, ds_ver, hor in session.execute(stmt).all()
    ]
