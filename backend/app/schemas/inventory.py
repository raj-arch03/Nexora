"""Pydantic v2 response schemas for SupplyIQ inventory endpoints (`inv-defs-v1`, P07).

All monetary values are serialized as 2-decimal strings, unit costs as 4-decimal strings,
and quantities as 3-decimal strings — never JSON floats — per docs/API_CONTRACTS.md.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

PrimaryStockStatus = Literal[
    "stockout",
    "incomplete_cost",
    "dead_stock",
    "low_stock",
    "new_item",
    "no_reorder",
    "healthy",
]


class MovementBreakdown(BaseModel):
    opening_qty: str
    receipts_qty: str
    issues_qty: str
    returns_qty: str
    adjustments_qty: str
    closing_qty: str


class InventorySummaryResponse(BaseModel):
    as_of: date
    reference_date: date
    system_current_date: date
    workspace_name: str
    is_synthetic: bool = True
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "inv-defs-v1"
    costing_method: Literal["weighted_average"] = "weighted_average"
    dead_stock_days: int
    currency: Literal["INR"] = "INR"
    status: Literal["complete", "incomplete"]
    total_skus: int
    total_units_on_hand: str
    total_units_available: str
    total_units_on_order: str
    known_valuation: str
    complete_valuation: str | None = None
    incomplete_valuation_count: int
    incomplete_skus: list[str]
    stockout_count: int
    low_stock_count: int
    dead_stock_count: int
    new_item_count: int
    no_reorder_count: int
    open_purchase_order_value: str
    movement_totals: MovementBreakdown
    cache_in_sync: bool | None = None
    incomplete_reason: str | None = None


class ProductCatalogItem(BaseModel):
    product_id: str
    sku: str
    name: str
    category: str
    supplier_code: str | None = None
    supplier_name: str | None = None
    unit: str
    unit_price: str | None = None
    reorder_level: str | None = None
    launched_date: date | None = None
    is_active: bool
    on_hand: str
    available_stock: str
    on_order: str
    avg_cost: str | None = None
    inventory_value: str | None = None
    cost_status: Literal["complete", "incomplete"]
    primary_status: PrimaryStockStatus
    flags: list[str]
    first_stocked_date: date | None = None
    last_sale_date: date | None = None
    last_movement_date: date | None = None
    days_idle: int | None = None
    inventory_aging_bucket: str | None = None
    source_type: str
    source_ref: str | None = None


class ProductListResponse(BaseModel):
    as_of: date
    reference_date: date
    system_current_date: date
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "inv-defs-v1"
    currency: Literal["INR"] = "INR"
    categories: list[str]
    page: int
    page_size: int
    total: int
    items: list[ProductCatalogItem]


class StockMovementItem(BaseModel):
    id: str
    sku: str
    product_name: str
    movement_ref: str
    movement_date: date
    movement_type: str
    quantity_signed: str
    unit_cost: str | None = None
    reason: str | None = None
    reference_type: str | None = None
    reference_id: str | None = None
    source_type: str
    source_ref: str | None = None


class StockMovementListResponse(BaseModel):
    as_of: date | None = None
    reference_date: date
    system_current_date: date
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "inv-defs-v1"
    page: int
    page_size: int
    total: int
    items: list[StockMovementItem]


class PurchaseOrderItemRow(BaseModel):
    id: str
    po_number: str
    supplier_code: str
    supplier_name: str
    order_date: date
    expected_date: date | None = None
    status: str
    sku: str
    product_name: str
    quantity_ordered: str
    quantity_received: str
    quantity_pending: str
    unit_cost: str
    total_amount: str
    currency: Literal["INR"] = "INR"
    source_type: str
    source_ref: str | None = None


class PurchaseOrderListResponse(BaseModel):
    as_of: date
    reference_date: date
    system_current_date: date
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "inv-defs-v1"
    currency: Literal["INR"] = "INR"
    page: int
    page_size: int
    total: int
    open_po_value: str
    items: list[PurchaseOrderItemRow]


class ProductDetailResponse(BaseModel):
    as_of: date
    reference_date: date
    system_current_date: date
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "inv-defs-v1"
    currency: Literal["INR"] = "INR"
    product: ProductCatalogItem
    movement_breakdown: MovementBreakdown
    movements: list[StockMovementItem]
    purchase_orders: list[PurchaseOrderItemRow]


class StockBalanceComparisonRow(BaseModel):
    product_id: str
    sku: str
    name: str
    ledger_quantity: str
    ledger_avg_cost: str | None = None
    ledger_value: str | None = None
    cost_status: Literal["complete", "incomplete"]
    cached_quantity: str | None = None
    cached_avg_cost: str | None = None
    cached_value: str | None = None
    cache_matches_ledger: bool | None = None


class StockBalancesResponse(BaseModel):
    as_of: date
    reference_date: date
    system_current_date: date
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "inv-defs-v1"
    currency: Literal["INR"] = "INR"
    cache_checked: bool
    cache_in_sync: bool | None = None
    items: list[StockBalanceComparisonRow]


class InventoryAlertItem(BaseModel):
    sku: str
    name: str
    alert_type: Literal["stockout", "low_stock", "dead_stock", "incomplete_cost", "no_reorder"]
    severity: Literal["critical", "warning", "info"]
    on_hand: str
    reorder_level: str | None = None
    on_order: str
    days_idle: int | None = None
    message: str


class InventoryAlertsResponse(BaseModel):
    as_of: date
    reference_date: date
    system_current_date: date
    dead_stock_days: int
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "inv-defs-v1"
    counts: dict[str, int]
    new_item_grace_skus: list[str]
    items: list[InventoryAlertItem]


class ValuationSkuItem(BaseModel):
    sku: str
    name: str
    category: str
    on_hand: str
    avg_cost: str | None = None
    inventory_value: str | None = None
    cost_status: Literal["complete", "incomplete"]


class InventoryValuationResponse(BaseModel):
    as_of: date
    reference_date: date
    system_current_date: date
    costing_method: Literal["weighted_average"] = "weighted_average"
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "inv-defs-v1"
    currency: Literal["INR"] = "INR"
    status: Literal["complete", "incomplete"]
    known_stock_value: str
    complete_stock_value: str | None = None
    valued_sku_count: int
    incomplete_sku_count: int
    incomplete_skus: list[str]
    explanation: str
    items: list[ValuationSkuItem]


class AgingBucketSummary(BaseModel):
    bucket: str
    label: str
    sku_count: int
    units_on_hand: str
    known_value: str
    skus: list[str] = Field(default_factory=list)


class InventoryAgingResponse(BaseModel):
    as_of: date
    reference_date: date
    system_current_date: date
    dead_stock_days: int
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "inv-defs-v1"
    currency: Literal["INR"] = "INR"
    dead_stock_skus: list[str]
    new_item_grace_skus: list[str]
    buckets: list[AgingBucketSummary]
