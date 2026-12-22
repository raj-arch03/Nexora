"""Pydantic v2 response schemas for NeuroBiz consolidated analytics (`/api/v1/neurobiz/*`, P08).

All monetary values are serialized as 2-decimal strings and quantities as 3-decimal strings.
Explicitly distinguishes period-based financials (`[start, end_exclusive)`) from point-in-time
inventory snapshots (`as_of`).
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.finance import (
    IncompleteReason,
    MonthlyCashFlowPoint,
    PeriodComparisonInfo,
    PeriodInfo,
    TransactionListItem,
)


class DefinitionVersions(BaseModel):
    finance: str = "fin-defs-v1"
    inventory: str = "inv-defs-v1"


class ConsolidatedFinanceMetrics(BaseModel):
    status: Literal["complete", "incomplete"]
    incomplete_reasons: list[IncompleteReason] = Field(default_factory=list)
    revenue: str | None
    cogs: str | None
    gross_profit: str | None
    gross_margin_pct: str | None
    operating_expenses: str | None
    non_operating_expenses_excluded: str | None
    net_profit_pre_tax: str | None
    net_margin_pct: str | None
    refunds_subtracted: str | None
    cancelled_sales_excluded: str | None
    cash_in: str | None
    cash_out: str | None
    net_cash_movement: str | None
    receivables_open: str
    receivables_overdue: str
    payables_open: str
    payables_overdue: str
    comparison: PeriodComparisonInfo


class ConsolidatedInventoryMetrics(BaseModel):
    as_of: date
    status: Literal["complete", "incomplete"]
    total_skus: int
    total_units_on_hand: str
    total_units_on_order: str
    known_valuation: str
    complete_valuation: str | None
    incomplete_valuation_count: int
    incomplete_skus: list[str]
    low_stock_count: int
    stockout_count: int
    dead_stock_count: int
    new_item_count: int
    no_reorder_count: int
    open_purchase_order_value: str
    dead_stock_days: int
    cache_in_sync: bool | None
    incomplete_reason: str | None = None


class NeuroBizSummaryResponse(BaseModel):
    period: PeriodInfo
    inventory_as_of: date
    reference_date: date
    system_current_date: date
    date_semantics_note: str
    workspace_name: str
    is_synthetic: bool = True
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_versions: DefinitionVersions
    currency: Literal["INR"] = "INR"
    financials: ConsolidatedFinanceMetrics
    inventory: ConsolidatedInventoryMetrics


class NeuroBizTrendsResponse(BaseModel):
    period: PeriodInfo
    as_of: date
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "fin-defs-v1"
    currency: Literal["INR"] = "INR"
    totals: dict[str, str]
    monthly: list[MonthlyCashFlowPoint]


class TopProductItem(BaseModel):
    sku: str
    name: str
    revenue: str
    units: str
    share_of_revenue_pct: str | None


class NeuroBizTopProductsResponse(BaseModel):
    period: PeriodInfo
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "fin-defs-v1"
    currency: Literal["INR"] = "INR"
    total_period_revenue: str
    items: list[TopProductItem]


class NeuroBizActivityResponse(BaseModel):
    as_of: date
    reference_date: date
    system_current_date: date
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "fin-defs-v1"
    currency: Literal["INR"] = "INR"
    note: str
    items: list[TransactionListItem]
