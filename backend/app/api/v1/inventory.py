"""SupplyIQ REST API endpoints (`/api/v1/inventory/*`, P07).

Layer rule: thin routers only — delegate all logic to `app.services.inventory_reporting`.
Single-workspace synthetic prototype mode (auth/RBAC/RLS deferred to long-term M2).
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.schemas.inventory import (
    InventoryAgingResponse,
    InventoryAlertsResponse,
    InventorySummaryResponse,
    InventoryValuationResponse,
    ProductDetailResponse,
    ProductListResponse,
    PurchaseOrderListResponse,
    StockBalancesResponse,
    StockMovementListResponse,
)
from app.services import inventory_reporting

router = APIRouter(prefix="/inventory", tags=["inventory"])

DbSession = Annotated[Session, Depends(get_db)]
AsOfParam = Annotated[
    date | None,
    Query(
        description=(
            "Stock snapshot date (inclusive). Replays append-only `stock_movements` dated "
            "<= `as_of`. Defaults to synthetic reference date (2026-10-31)."
        )
    ),
]


@router.get("/summary", response_model=InventorySummaryResponse)
def get_inventory_summary(
    db: DbSession,
    as_of: AsOfParam = None,
) -> InventorySummaryResponse:
    return inventory_reporting.get_inventory_summary(db, as_of=as_of)


@router.get("/products", response_model=ProductListResponse)
def list_products(
    db: DbSession,
    as_of: AsOfParam = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
    category: Annotated[str | None, Query(max_length=80)] = None,
    status: Annotated[str | None, Query(max_length=40)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> ProductListResponse:
    return inventory_reporting.list_products(
        db,
        as_of=as_of,
        search=search,
        category=category,
        status_filter=status,
        page=page,
        page_size=page_size,
    )


@router.get("/products/{identifier}", response_model=ProductDetailResponse)
def get_product_detail(
    identifier: str,
    db: DbSession,
    as_of: AsOfParam = None,
) -> ProductDetailResponse:
    return inventory_reporting.get_product_detail(db, identifier, as_of=as_of)


@router.get("/balances", response_model=StockBalancesResponse)
def get_stock_balances(
    db: DbSession,
    as_of: AsOfParam = None,
) -> StockBalancesResponse:
    return inventory_reporting.get_stock_balances_report(db, as_of=as_of)


@router.get("/stock-movements", response_model=StockMovementListResponse)
def list_stock_movements(
    db: DbSession,
    as_of: AsOfParam = None,
    sku: Annotated[str | None, Query(max_length=60)] = None,
    movement_type: Annotated[str | None, Query(max_length=40)] = None,
    start: Annotated[date | None, Query()] = None,
    end: Annotated[date | None, Query()] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> StockMovementListResponse:
    return inventory_reporting.list_stock_movements(
        db,
        as_of=as_of,
        sku=sku,
        movement_type=movement_type,
        start_date=start,
        end_date=end,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.get("/alerts", response_model=InventoryAlertsResponse)
def get_inventory_alerts(
    db: DbSession,
    as_of: AsOfParam = None,
) -> InventoryAlertsResponse:
    return inventory_reporting.get_inventory_alerts(db, as_of=as_of)


@router.get("/purchase-orders", response_model=PurchaseOrderListResponse)
def list_purchase_orders(
    db: DbSession,
    as_of: AsOfParam = None,
    sku: Annotated[str | None, Query(max_length=60)] = None,
    supplier_code: Annotated[str | None, Query(max_length=40)] = None,
    status: Annotated[str | None, Query(max_length=40)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> PurchaseOrderListResponse:
    return inventory_reporting.list_purchase_orders(
        db,
        as_of=as_of,
        sku=sku,
        supplier_code=supplier_code,
        status=status,
        page=page,
        page_size=page_size,
    )


@router.get("/valuation", response_model=InventoryValuationResponse)
def get_inventory_valuation(
    db: DbSession,
    as_of: AsOfParam = None,
) -> InventoryValuationResponse:
    return inventory_reporting.get_inventory_valuation_report(db, as_of=as_of)


@router.get("/aging", response_model=InventoryAgingResponse)
def get_inventory_aging(
    db: DbSession,
    as_of: AsOfParam = None,
) -> InventoryAgingResponse:
    return inventory_reporting.get_inventory_aging_report(db, as_of=as_of)
