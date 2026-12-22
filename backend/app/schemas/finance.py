"""Pydantic v2 response schemas for ProfitPilot finance endpoints (`fin-defs-v1`, P06).

All money values are serialized as 2-decimal strings (e.g. "4215292.50") and
quantities as 3-decimal strings — never JSON floats — per docs/API_CONTRACTS.md.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class PeriodInfo(BaseModel):
    start: date
    end_exclusive: date
    timezone: str = "Asia/Kolkata"
    reference_date: date
    system_current_date: date


class IncompleteReason(BaseModel):
    metric: str
    reason: str
    count: int


class PeriodComparisonInfo(BaseModel):
    previous_start: date
    previous_end_exclusive: date
    current_revenue: str
    previous_revenue: str
    revenue_delta: str
    revenue_change_pct: str | None = None
    previous_net_profit_pre_tax: str | None = None
    net_profit_delta: str | None = None


class FinanceSummaryResponse(BaseModel):
    period: PeriodInfo
    currency: Literal["INR"] = "INR"
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    workspace_name: str
    is_synthetic: bool = True
    definition_version: str = "fin-defs-v1"
    as_of: date
    status: Literal["complete", "incomplete"]
    incomplete_reasons: list[IncompleteReason] = Field(default_factory=list)
    metrics: dict[str, str | None]
    receivables_open: str
    receivables_overdue: str
    payables_open: str
    payables_overdue: str
    comparison: PeriodComparisonInfo


class MonthlyCashFlowPoint(BaseModel):
    month: str
    start: date
    end_exclusive: date
    status: Literal["complete", "incomplete"]
    revenue: str
    cogs: str | None
    gross_profit: str | None
    operating_expenses: str
    net_profit_pre_tax: str | None
    cash_in: str
    cash_out: str
    net_cash_flow: str


class CashFlowResponse(BaseModel):
    period: PeriodInfo
    currency: Literal["INR"] = "INR"
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "fin-defs-v1"
    as_of: date
    totals: dict[str, str]
    monthly: list[MonthlyCashFlowPoint]


class TransactionListItem(BaseModel):
    id: str
    source: Literal["sale", "expense"]
    date: date
    reference: str
    category: str
    status: str
    payment_status: str
    operating_flag: str
    amount: str
    cogs: str | None = None
    cost_status: Literal["complete", "incomplete"] | None = None
    detail: str
    branch_code: str | None = None


class TransactionListResponse(BaseModel):
    period: PeriodInfo
    currency: Literal["INR"] = "INR"
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "fin-defs-v1"
    page: int
    page_size: int
    total: int
    items: list[TransactionListItem]


class SaleDetailLine(BaseModel):
    line_number: int
    sku: str
    product_name: str
    quantity: str
    unit_price: str
    discount: str
    line_net: str
    tax_amount: str
    unit_cost_at_sale: str | None


class TransactionDetailResponse(BaseModel):
    id: str
    source: Literal["sale", "expense"]
    reference: str
    date: date
    status: str
    payment_status: str
    operating_flag: str
    category: str
    branch_code: str | None = None
    party_name: str | None = None
    currency: Literal["INR"] = "INR"
    amount: str
    tax_amount: str | None = None
    cogs: str | None = None
    cost_status: Literal["complete", "incomplete"] | None = None
    description: str
    source_type: str
    source_ref: str | None = None
    linked_refund_of_sale_number: str | None = None
    linked_financial_transaction_ref: str | None = None
    lines: list[SaleDetailLine] = Field(default_factory=list)
    definition_version: str = "fin-defs-v1"
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"


class OpenInvoiceItem(BaseModel):
    invoice_id: str
    invoice_number: str
    direction: Literal["sales", "purchase"]
    party_id: str
    party_name: str
    issue_date: date
    due_date: date | None
    total_amount: str
    paid_amount: str
    open_balance: str
    days_past_due: int | None
    aging_bucket: str
    status: str
    currency: Literal["INR"] = "INR"
    reference_note: str | None = None


class AgingListResponse(BaseModel):
    direction: Literal["receivables", "payables"]
    as_of: date
    reference_date: date
    system_current_date: date
    aging_source: Literal["pg_view_current_date", "historical_as_of_allocations"]
    currency: Literal["INR"] = "INR"
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "fin-defs-v1"
    total_open: str
    overdue_total: str
    by_bucket: dict[str, str]
    items: list[OpenInvoiceItem]


class InvoiceListItem(BaseModel):
    id: str
    invoice_number: str
    direction: Literal["sales", "purchase"]
    party_name: str
    issue_date: date
    due_date: date | None
    total_amount: str
    paid_amount: str
    open_balance: str
    days_past_due: int | None
    aging_bucket: str | None
    invoice_status: str
    derived_status: Literal["open", "partial", "paid", "overdue", "cancelled"]
    currency: Literal["INR"] = "INR"
    reference_note: str | None = None


class InvoiceListResponse(BaseModel):
    as_of: date
    reference_date: date
    system_current_date: date
    aging_source: Literal["pg_view_current_date", "historical_as_of_allocations"]
    currency: Literal["INR"] = "INR"
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
    definition_version: str = "fin-defs-v1"
    page: int
    page_size: int
    total: int
    totals: dict[str, str]
    items: list[InvoiceListItem]


class InvoiceDetailLine(BaseModel):
    line_number: int
    sku: str | None
    description: str
    quantity: str
    unit_price: str
    line_total: str
    tax_amount: str


class InvoiceAllocationDetail(BaseModel):
    payment_id: str
    payment_ref: str
    payment_date: date
    direction: str
    method: str
    payment_amount: str
    amount_allocated: str
    note: str | None = None


class InvoiceDetailResponse(BaseModel):
    id: str
    invoice_number: str
    direction: Literal["sales", "purchase"]
    party_name: str
    issue_date: date
    due_date: date | None
    as_of: date
    reference_date: date
    system_current_date: date
    total_amount: str
    tax_amount: str
    paid_amount: str
    open_balance: str
    days_past_due: int | None
    aging_bucket: str | None
    invoice_status: str
    derived_status: Literal["open", "partial", "paid", "overdue", "cancelled"]
    currency: Literal["INR"] = "INR"
    reference_note: str | None = None
    linked_sale_number: str | None = None
    linked_po_number: str | None = None
    source_type: str
    source_ref: str | None = None
    lines: list[InvoiceDetailLine]
    allocations: list[InvoiceAllocationDetail]
    definition_version: str = "fin-defs-v1"
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"
