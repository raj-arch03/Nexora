"""Read-only SQLAlchemy queries for SupplyIQ (`inv-defs-v1`, P07).

Layer rule: repositories build parameterised SQLAlchemy queries only; no business formulas.
Every query takes an explicit `organisation_id` argument (no global tenant state).
"""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.business import (
    Product,
    ProductCategory,
    PurchaseOrder,
    PurchaseOrderItem,
    StockBalance,
    StockMovement,
    Supplier,
)


def get_products_with_refs(
    session: Session,
    organisation_id: uuid.UUID,
) -> list[tuple[Product, str, str | None, str | None]]:
    """Return all products with category name, supplier code, and supplier name."""
    stmt = (
        select(Product, ProductCategory.name, Supplier.code, Supplier.name)
        .join(ProductCategory, ProductCategory.id == Product.category_id)
        .outerjoin(Supplier, Supplier.id == Product.supplier_id)
        .where(Product.organisation_id == organisation_id)
        .order_by(Product.sku.asc())
    )
    return [
        (prod, cat_name, sup_code, sup_name)
        for prod, cat_name, sup_code, sup_name in session.execute(stmt).all()
    ]


def get_product_by_sku_or_id(
    session: Session,
    organisation_id: uuid.UUID,
    identifier: str,
) -> tuple[Product, str, str | None, str | None] | None:
    """Lookup a product by UUID string or case-insensitive SKU."""
    parsed_uuid: uuid.UUID | None = None
    try:
        parsed_uuid = uuid.UUID(identifier)
    except ValueError:
        parsed_uuid = None

    stmt = (
        select(Product, ProductCategory.name, Supplier.code, Supplier.name)
        .join(ProductCategory, ProductCategory.id == Product.category_id)
        .outerjoin(Supplier, Supplier.id == Product.supplier_id)
        .where(Product.organisation_id == organisation_id)
    )
    if parsed_uuid is not None:
        stmt = stmt.where(Product.id == parsed_uuid)
    else:
        stmt = stmt.where(func.upper(Product.sku) == identifier.strip().upper())

    row = session.execute(stmt).first()
    if row is None:
        return None
    prod, cat_name, sup_code, sup_name = row
    return prod, cat_name, sup_code, sup_name


def get_stock_balances_cache(
    session: Session,
    organisation_id: uuid.UUID,
) -> dict[uuid.UUID, StockBalance]:
    rows = (
        session.execute(
            select(StockBalance).where(StockBalance.organisation_id == organisation_id)
        )
        .scalars()
        .all()
    )
    return {r.product_id: r for r in rows}


def get_stock_movements_filtered(
    session: Session,
    organisation_id: uuid.UUID,
    *,
    as_of: date | None = None,
    sku: str | None = None,
    movement_type: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    search: str | None = None,
) -> list[tuple[StockMovement, str, str]]:
    """Return stock movements joined with product SKU and name (newest first)."""
    stmt = (
        select(StockMovement, Product.sku, Product.name)
        .join(Product, Product.id == StockMovement.product_id)
        .where(StockMovement.organisation_id == organisation_id)
    )
    if as_of is not None:
        stmt = stmt.where(StockMovement.movement_date <= as_of)
    if sku and sku.strip():
        stmt = stmt.where(func.upper(Product.sku) == sku.strip().upper())
    if movement_type and movement_type != "all":
        stmt = stmt.where(StockMovement.movement_type == movement_type)
    if start_date is not None:
        stmt = stmt.where(StockMovement.movement_date >= start_date)
    if end_date is not None:
        stmt = stmt.where(StockMovement.movement_date < end_date)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Product.sku.ilike(pattern),
                Product.name.ilike(pattern),
                StockMovement.movement_ref.ilike(pattern),
                StockMovement.reference_id.ilike(pattern),
                StockMovement.reason.ilike(pattern),
            )
        )
    stmt = stmt.order_by(
        StockMovement.movement_date.desc(), StockMovement.movement_ref.desc()
    )
    return [(mv, prod_sku, prod_name) for mv, prod_sku, prod_name in session.execute(stmt).all()]


def get_purchase_order_lines(
    session: Session,
    organisation_id: uuid.UUID,
    *,
    as_of: date | None = None,
    sku: str | None = None,
    supplier_code: str | None = None,
    status: str | None = None,
) -> list[tuple[PurchaseOrder, PurchaseOrderItem, str, str, str, str]]:
    """Return purchase order header+item rows with supplier and product references."""
    stmt = (
        select(
            PurchaseOrder,
            PurchaseOrderItem,
            Supplier.code,
            Supplier.name,
            Product.sku,
            Product.name,
        )
        .join(
            PurchaseOrderItem,
            PurchaseOrderItem.purchase_order_id == PurchaseOrder.id,
        )
        .join(Supplier, Supplier.id == PurchaseOrder.supplier_id)
        .join(Product, Product.id == PurchaseOrderItem.product_id)
        .where(
            PurchaseOrder.organisation_id == organisation_id,
            PurchaseOrderItem.organisation_id == organisation_id,
        )
    )
    if as_of is not None:
        stmt = stmt.where(PurchaseOrder.order_date <= as_of)
    if sku and sku.strip():
        stmt = stmt.where(func.upper(Product.sku) == sku.strip().upper())
    if supplier_code and supplier_code.strip():
        stmt = stmt.where(func.upper(Supplier.code) == supplier_code.strip().upper())
    if status and status != "all":
        stmt = stmt.where(PurchaseOrder.status == status)

    stmt = stmt.order_by(PurchaseOrder.order_date.desc(), PurchaseOrder.po_number.desc())
    return [
        (po, item, sup_code, sup_name, prod_sku, prod_name)
        for po, item, sup_code, sup_name, prod_sku, prod_name in session.execute(stmt).all()
    ]
