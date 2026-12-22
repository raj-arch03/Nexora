"""Deterministic finance calculations implementing fin-defs-v1 (O-2, O-9, O-13).

Rules enforced:
- Exact Decimal arithmetic only (never float).
- Half-open periods [start_date, end_date): start included, end excluded.
- Currency INR only.
- Revenue is computed strictly from `sales` + `sale_items` (never summed with `invoices`).
  - `completed` adds `line_net` (after discounts, excluding tax).
  - `refund` subtracts `line_net` on the refund's own `sale_date`.
  - `cancelled` is excluded completely.
- Missing `unit_cost_at_sale` produces `status="incomplete"` and `None` for COGS / Gross Profit /
  Simplified Net Profit (never treats unknown cost as zero).
- Expenses are read strictly from `expenses` (never double-counted with `financial_transactions`).
  - Simplified Net Profit (pre-tax) = Gross Profit - Operating Expenses (`is_operating=True`).
- AR/AP balances are computed from non-cancelled `invoices` minus allocated `payments` of the
  matching direction dated on or before `as_of` (O-13 / D8).
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business import (
    Customer,
    Expense,
    FinancialTransaction,
    Invoice,
    Payment,
    PaymentAllocation,
    Sale,
    SaleItem,
    Supplier,
)

FIN_DEFS_VERSION = "fin-defs-v1"
TWO_DP = Decimal("0.01")
ZERO = Decimal("0.00")

MetricStatus = Literal["complete", "incomplete"]
AgingBucket = Literal["not_yet_due", "1_to_30", "31_to_60", "61_to_90", "over_90", "no_due_date"]


def _q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _validate_period(start_date: date, end_date: date) -> None:
    if end_date <= start_date:
        raise ValueError(
            f"Half-open period [start_date, end_date) requires end_date > start_date; "
            f"got [{start_date}, {end_date})."
        )


def classify_aging_bucket(due_date: date | None, as_of: date) -> tuple[int | None, AgingBucket]:
    """Classify days past due according to accepted prototype decision O-9."""
    if due_date is None:
        return None, "no_due_date"
    days_past = (as_of - due_date).days
    if days_past <= 0:
        return 0, "not_yet_due"
    if days_past <= 30:
        return days_past, "1_to_30"
    if days_past <= 60:
        return days_past, "31_to_60"
    if days_past <= 90:
        return days_past, "61_to_90"
    return days_past, "over_90"


@dataclass(frozen=True)
class CogsResult:
    status: MetricStatus
    amount: Decimal | None
    missing_cost_line_count: int
    definition_version: str = FIN_DEFS_VERSION


@dataclass(frozen=True)
class ExpenseBreakdown:
    operating_expenses: Decimal
    non_operating_expenses: Decimal
    total_recorded_expenses: Decimal
    definition_version: str = FIN_DEFS_VERSION


@dataclass(frozen=True)
class ProfitSummary:
    period_start: date
    period_end_exclusive: date
    status: MetricStatus
    revenue: Decimal
    refunds_subtracted: Decimal
    cancelled_sales_excluded: Decimal
    cogs: Decimal | None
    gross_profit: Decimal | None
    gross_margin_pct: Decimal | None
    operating_expenses: Decimal
    non_operating_expenses_excluded: Decimal
    net_profit_pre_tax_simplified: Decimal | None
    net_margin_pct: Decimal | None
    incomplete_reasons: tuple[str, ...]
    currency: str = "INR"
    definition_version: str = FIN_DEFS_VERSION


@dataclass(frozen=True)
class CashMovementSummary:
    period_start: date
    period_end_exclusive: date
    cash_in: Decimal
    cash_out: Decimal
    net_cash_movement: Decimal
    unpaid_recorded_amount: Decimal
    invoice_payments_in: Decimal
    invoice_payments_out: Decimal
    currency: str = "INR"
    definition_version: str = FIN_DEFS_VERSION


@dataclass(frozen=True)
class OpenInvoiceRow:
    invoice_id: uuid.UUID
    invoice_number: str
    party_id: uuid.UUID
    party_name: str
    issue_date: date
    due_date: date | None
    total_amount: Decimal
    paid_amount: Decimal
    open_balance: Decimal
    days_past_due: int | None
    aging_bucket: AgingBucket
    currency: str


@dataclass(frozen=True)
class AgingSummary:
    direction: Literal["receivables", "payables"]
    as_of: date
    total_open: Decimal
    by_bucket: dict[str, Decimal]
    rows: tuple[OpenInvoiceRow, ...]
    currency: str = "INR"
    definition_version: str = FIN_DEFS_VERSION


def calculate_revenue(
    session: Session,
    organisation_id: uuid.UUID,
    start_date: date,
    end_date: date,
) -> tuple[Decimal, Decimal, Decimal]:
    """Return (net_revenue, refunds_subtracted, cancelled_excluded) for [start_date, end_date)."""
    _validate_period(start_date, end_date)
    stmt = (
        select(Sale.status, SaleItem.line_net)
        .join(SaleItem, SaleItem.sale_id == Sale.id)
        .where(
            Sale.organisation_id == organisation_id,
            SaleItem.organisation_id == organisation_id,
            Sale.sale_date >= start_date,
            Sale.sale_date < end_date,
        )
    )
    revenue = ZERO
    refunds = ZERO
    cancelled = ZERO
    for status, line_net in session.execute(stmt).all():
        net = Decimal(line_net)
        if status == "cancelled":
            cancelled += net
        elif status == "refund":
            revenue -= net
            refunds += net
        elif status == "completed":
            revenue += net
    return _q2(revenue), _q2(refunds), _q2(cancelled)


def calculate_cogs(
    session: Session,
    organisation_id: uuid.UUID,
    start_date: date,
    end_date: date,
) -> CogsResult:
    """Compute COGS for [start_date, end_date); returns incomplete if any line lacks unit cost."""
    _validate_period(start_date, end_date)
    stmt = (
        select(Sale.status, SaleItem.quantity, SaleItem.unit_cost_at_sale)
        .join(SaleItem, SaleItem.sale_id == Sale.id)
        .where(
            Sale.organisation_id == organisation_id,
            SaleItem.organisation_id == organisation_id,
            Sale.sale_date >= start_date,
            Sale.sale_date < end_date,
            Sale.status.in_(("completed", "refund")),
        )
    )
    total = ZERO
    missing_count = 0
    for status, qty, unit_cost in session.execute(stmt).all():
        if unit_cost is None:
            missing_count += 1
            continue
        line_cost = _q2(Decimal(qty) * Decimal(unit_cost))
        if status == "refund":
            total -= line_cost
        else:
            total += line_cost
    if missing_count > 0:
        return CogsResult(
            status="incomplete",
            amount=None,
            missing_cost_line_count=missing_count,
        )
    return CogsResult(status="complete", amount=_q2(total), missing_cost_line_count=0)


def calculate_expenses(
    session: Session,
    organisation_id: uuid.UUID,
    start_date: date,
    end_date: date,
) -> ExpenseBreakdown:
    """Compute operating vs non-operating expenses from `expenses` table only."""
    _validate_period(start_date, end_date)
    stmt = select(Expense.is_operating, Expense.amount).where(
        Expense.organisation_id == organisation_id,
        Expense.expense_date >= start_date,
        Expense.expense_date < end_date,
    )
    operating = ZERO
    non_operating = ZERO
    for is_operating, amount in session.execute(stmt).all():
        val = Decimal(amount)
        if is_operating:
            operating += val
        else:
            non_operating += val
    operating = _q2(operating)
    non_operating = _q2(non_operating)
    return ExpenseBreakdown(
        operating_expenses=operating,
        non_operating_expenses=non_operating,
        total_recorded_expenses=_q2(operating + non_operating),
    )


def calculate_profit_summary(
    session: Session,
    organisation_id: uuid.UUID,
    start_date: date,
    end_date: date,
) -> ProfitSummary:
    """Compute revenue, COGS, gross profit, operating expenses, and simplified pre-tax net."""
    revenue, refunds, cancelled = calculate_revenue(session, organisation_id, start_date, end_date)
    cogs_res = calculate_cogs(session, organisation_id, start_date, end_date)
    exp = calculate_expenses(session, organisation_id, start_date, end_date)

    reasons: list[str] = []
    if cogs_res.status == "incomplete" or cogs_res.amount is None:
        reasons.append(f"missing_unit_cost_at_sale:{cogs_res.missing_cost_line_count}")
        return ProfitSummary(
            period_start=start_date,
            period_end_exclusive=end_date,
            status="incomplete",
            revenue=revenue,
            refunds_subtracted=refunds,
            cancelled_sales_excluded=cancelled,
            cogs=None,
            gross_profit=None,
            gross_margin_pct=None,
            operating_expenses=exp.operating_expenses,
            non_operating_expenses_excluded=exp.non_operating_expenses,
            net_profit_pre_tax_simplified=None,
            net_margin_pct=None,
            incomplete_reasons=tuple(reasons),
        )

    gross_profit = _q2(revenue - cogs_res.amount)
    net_profit = _q2(gross_profit - exp.operating_expenses)
    gross_margin_pct = _q2((gross_profit / revenue) * Decimal("100")) if revenue != ZERO else None
    net_margin_pct = _q2((net_profit / revenue) * Decimal("100")) if revenue != ZERO else None
    return ProfitSummary(
        period_start=start_date,
        period_end_exclusive=end_date,
        status="complete",
        revenue=revenue,
        refunds_subtracted=refunds,
        cancelled_sales_excluded=cancelled,
        cogs=cogs_res.amount,
        gross_profit=gross_profit,
        gross_margin_pct=gross_margin_pct,
        operating_expenses=exp.operating_expenses,
        non_operating_expenses_excluded=exp.non_operating_expenses,
        net_profit_pre_tax_simplified=net_profit,
        net_margin_pct=net_margin_pct,
        incomplete_reasons=(),
    )


def calculate_cash_movement(
    session: Session,
    organisation_id: uuid.UUID,
    start_date: date,
    end_date: date,
) -> CashMovementSummary:
    """Compute paid cash inflows/outflows from `financial_transactions` plus invoice `payments`."""
    _validate_period(start_date, end_date)
    tx_stmt = select(
        FinancialTransaction.kind,
        FinancialTransaction.payment_status,
        FinancialTransaction.amount,
    ).where(
        FinancialTransaction.organisation_id == organisation_id,
        FinancialTransaction.transaction_date >= start_date,
        FinancialTransaction.transaction_date < end_date,
    )
    cash_in = ZERO
    cash_out = ZERO
    unpaid = ZERO
    for kind, pay_status, amount in session.execute(tx_stmt).all():
        val = Decimal(amount)
        if pay_status != "paid":
            unpaid += val
            continue
        if kind == "income":
            cash_in += val
        elif kind == "expense":
            cash_out += val

    pmt_stmt = select(Payment.direction, Payment.amount).where(
        Payment.organisation_id == organisation_id,
        Payment.payment_date >= start_date,
        Payment.payment_date < end_date,
    )
    pmt_in = ZERO
    pmt_out = ZERO
    for direction, amount in session.execute(pmt_stmt).all():
        if direction == "in":
            pmt_in += Decimal(amount)
        elif direction == "out":
            pmt_out += Decimal(amount)

    cash_in = _q2(cash_in)
    cash_out = _q2(cash_out)
    return CashMovementSummary(
        period_start=start_date,
        period_end_exclusive=end_date,
        cash_in=cash_in,
        cash_out=cash_out,
        net_cash_movement=_q2(cash_in - cash_out),
        unpaid_recorded_amount=_q2(unpaid),
        invoice_payments_in=_q2(pmt_in),
        invoice_payments_out=_q2(pmt_out),
    )


def _compute_aging(
    session: Session,
    organisation_id: uuid.UUID,
    as_of: date,
    direction: Literal["sales", "purchase"],
) -> AgingSummary:
    payment_dir = "in" if direction == "sales" else "out"
    alloc_stmt = (
        select(PaymentAllocation.invoice_id, PaymentAllocation.amount_allocated)
        .join(Payment, Payment.id == PaymentAllocation.payment_id)
        .where(
            PaymentAllocation.organisation_id == organisation_id,
            Payment.organisation_id == organisation_id,
            Payment.direction == payment_dir,
            Payment.payment_date <= as_of,
        )
    )
    paid_by_invoice: dict[uuid.UUID, Decimal] = defaultdict(lambda: ZERO)
    for inv_id, amount_alloc in session.execute(alloc_stmt).all():
        paid_by_invoice[inv_id] += Decimal(amount_alloc)

    if direction == "sales":
        inv_stmt = (
            select(
                Invoice.id,
                Invoice.invoice_number,
                Customer.id,
                Customer.name,
                Invoice.issue_date,
                Invoice.due_date,
                Invoice.total_amount,
                Invoice.currency,
            )
            .join(Customer, Customer.id == Invoice.customer_id)
            .where(
                Invoice.organisation_id == organisation_id,
                Invoice.direction == "sales",
                Invoice.status != "cancelled",
                Invoice.issue_date <= as_of,
            )
            .order_by(Invoice.due_date.asc().nulls_last(), Invoice.invoice_number.asc())
        )
    else:
        inv_stmt = (
            select(
                Invoice.id,
                Invoice.invoice_number,
                Supplier.id,
                Supplier.name,
                Invoice.issue_date,
                Invoice.due_date,
                Invoice.total_amount,
                Invoice.currency,
            )
            .join(Supplier, Supplier.id == Invoice.supplier_id)
            .where(
                Invoice.organisation_id == organisation_id,
                Invoice.direction == "purchase",
                Invoice.status != "cancelled",
                Invoice.issue_date <= as_of,
            )
            .order_by(Invoice.due_date.asc().nulls_last(), Invoice.invoice_number.asc())
        )

    rows: list[OpenInvoiceRow] = []
    bucket_totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    total_open = ZERO

    for inv_id, inv_no, party_id, party_name, issue_dt, due_dt, total_amt, curr in session.execute(
        inv_stmt
    ).all():
        total = _q2(Decimal(total_amt))
        paid = _q2(paid_by_invoice[inv_id])
        balance = _q2(total - paid)
        if balance <= ZERO:
            continue
        dpd, bucket = classify_aging_bucket(due_dt, as_of)
        total_open += balance
        bucket_totals[bucket] += balance
        rows.append(
            OpenInvoiceRow(
                invoice_id=inv_id,
                invoice_number=inv_no,
                party_id=party_id,
                party_name=party_name,
                issue_date=issue_dt,
                due_date=due_dt,
                total_amount=total,
                paid_amount=paid,
                open_balance=balance,
                days_past_due=dpd,
                aging_bucket=bucket,
                currency=curr,
            )
        )

    summary_dir: Literal["receivables", "payables"] = (
        "receivables" if direction == "sales" else "payables"
    )
    return AgingSummary(
        direction=summary_dir,
        as_of=as_of,
        total_open=_q2(total_open),
        by_bucket={k: _q2(v) for k, v in sorted(bucket_totals.items())},
        rows=tuple(rows),
    )


def calculate_receivables_as_of(
    session: Session,
    organisation_id: uuid.UUID,
    as_of: date,
) -> AgingSummary:
    """Compute open receivables and O-9 due-date ageing buckets as of `as_of`."""
    return _compute_aging(session, organisation_id, as_of, direction="sales")


def calculate_payables_as_of(
    session: Session,
    organisation_id: uuid.UUID,
    as_of: date,
) -> AgingSummary:
    """Compute open payables and O-9 due-date ageing buckets as of `as_of`."""
    return _compute_aging(session, organisation_id, as_of, direction="purchase")
