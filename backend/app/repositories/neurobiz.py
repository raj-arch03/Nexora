"""SQLAlchemy repository for NeuroBiz read-only SKU sales ranking (`P08`).

All financial totals and inventory balances come from existing `finance` and `inventory`
services — this repository exists strictly for the cross-line top-products aggregation
not exposed by ProfitPilot or SupplyIQ.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.business import Product, Sale, SaleItem


def get_top_products_in_period(
    session: Session,
    organisation_id: uuid.UUID,
    start_date: date,
    end_date: date,
    limit: int = 6,
) -> list[tuple[str, str, Decimal, Decimal]]:
    """Aggregate completed minus refunded `line_net` and `quantity` per SKU in [start, end).

    Cancelled sales are excluded completely per `fin-defs-v1` (FD-01).
    """
    sign = case((Sale.status == "refund", Decimal("-1")), else_=Decimal("1"))
    net_rev = func.sum(sign * SaleItem.line_net).label("revenue")
    net_units = func.sum(sign * SaleItem.quantity).label("units")

    stmt = (
        select(Product.sku, Product.name, net_rev, net_units)
        .join(SaleItem, SaleItem.product_id == Product.id)
        .join(Sale, Sale.id == SaleItem.sale_id)
        .where(
            Product.organisation_id == organisation_id,
            SaleItem.organisation_id == organisation_id,
            Sale.organisation_id == organisation_id,
            Sale.sale_date >= start_date,
            Sale.sale_date < end_date,
            Sale.status.in_(("completed", "refund")),
        )
        .group_by(Product.sku, Product.name)
        .order_by(net_rev.desc(), Product.sku.asc())
        .limit(limit)
    )
    return [
        (str(sku), str(name), Decimal(rev), Decimal(units))
        for sku, name, rev, units in session.execute(stmt).all()
    ]
