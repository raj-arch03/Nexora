"""ProfitPilot REST API endpoints (`/api/v1/finance/*`, P06).

Layer rule: thin routers only — delegate all logic to `app.services.finance_reporting`.
Single-workspace synthetic prototype mode (auth/RBAC/RLS deferred to long-term M2).
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.schemas.finance import (
    AgingListResponse,
    CashFlowResponse,
    FinanceSummaryResponse,
    InvoiceDetailResponse,
    InvoiceListResponse,
    TransactionDetailResponse,
    TransactionListResponse,
)
from app.services import finance_reporting

router = APIRouter(prefix="/finance", tags=["finance"])

DbSession = Annotated[Session, Depends(get_db)]
StartParam = Annotated[date, Query(description="Period start date (inclusive, YYYY-MM-DD).")]
EndParam = Annotated[date, Query(description="Period end date (exclusive, YYYY-MM-DD).")]
AsOfParam = Annotated[
    date | None,
    Query(
        description=(
            "Point-in-time as-of date for AR/AP balances. Defaults to the configured "
            "synthetic dataset reference date (2026-10-31)."
        )
    ),
]


@router.get("/summary", response_model=FinanceSummaryResponse)
def get_finance_summary(
    start: StartParam,
    end: EndParam,
    db: DbSession,
    as_of: AsOfParam = None,
) -> FinanceSummaryResponse:
    return finance_reporting.get_finance_summary(db, start, end, as_of=as_of)


@router.get("/cash-flow", response_model=CashFlowResponse)
def get_cash_flow(
    start: StartParam,
    end: EndParam,
    db: DbSession,
    as_of: AsOfParam = None,
) -> CashFlowResponse:
    return finance_reporting.get_cash_flow_report(db, start, end, as_of=as_of)


@router.get("/transactions", response_model=TransactionListResponse)
def list_transactions(
    start: StartParam,
    end: EndParam,
    db: DbSession,
    kind: Annotated[Literal["all", "sale", "expense"], Query()] = "all",
    search: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> TransactionListResponse:
    return finance_reporting.list_transactions(
        db, start, end, kind=kind, search=search, page=page, page_size=page_size
    )


@router.get("/transactions/{tx_source}/{tx_id}", response_model=TransactionDetailResponse)
def get_transaction_detail(
    tx_source: Literal["sale", "expense"],
    tx_id: uuid.UUID,
    db: DbSession,
) -> TransactionDetailResponse:
    return finance_reporting.get_transaction_detail(db, tx_source, tx_id)


@router.get("/receivables", response_model=AgingListResponse)
def get_receivables(
    db: DbSession,
    as_of: AsOfParam = None,
) -> AgingListResponse:
    return finance_reporting.get_receivables_report(db, as_of=as_of)


@router.get("/payables", response_model=AgingListResponse)
def get_payables(
    db: DbSession,
    as_of: AsOfParam = None,
) -> AgingListResponse:
    return finance_reporting.get_payables_report(db, as_of=as_of)


@router.get("/invoices", response_model=InvoiceListResponse)
def list_invoices(
    db: DbSession,
    direction: Annotated[Literal["all", "sales", "purchase"], Query()] = "all",
    as_of: AsOfParam = None,
    include_paid: Annotated[bool, Query()] = True,
    include_cancelled: Annotated[bool, Query()] = False,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> InvoiceListResponse:
    return finance_reporting.list_invoices(
        db,
        direction=direction,
        as_of=as_of,
        include_paid=include_paid,
        include_cancelled=include_cancelled,
        page=page,
        page_size=page_size,
    )


@router.get("/invoices/{invoice_id}", response_model=InvoiceDetailResponse)
def get_invoice_detail(
    invoice_id: uuid.UUID,
    db: DbSession,
    as_of: AsOfParam = None,
) -> InvoiceDetailResponse:
    return finance_reporting.get_invoice_detail(db, invoice_id, as_of=as_of)
