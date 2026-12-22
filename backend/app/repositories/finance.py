"""Read-only SQLAlchemy queries for ProfitPilot (`fin-defs-v1`, P06).

Layer rule: repositories build parameterised SQLAlchemy queries only; no business formulas.
Every query takes an explicit `organisation_id` argument (no global tenant state).
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from app.models.business import (
    Branch,
    Customer,
    Expense,
    FinancialTransaction,
    Invoice,
    InvoiceItem,
    Organisation,
    Payment,
    PaymentAllocation,
    Product,
    PurchaseOrder,
    Sale,
    SaleItem,
    Supplier,
    TransactionCategory,
)


def get_organisation_by_slug(session: Session, slug: str) -> Organisation | None:
    return session.execute(
        select(Organisation).where(Organisation.slug == slug)
    ).scalar_one_or_none()


def get_db_current_date(session: Session) -> date:
    val = session.execute(text("SELECT CURRENT_DATE")).scalar_one()
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val))


def get_sales_in_period(
    session: Session,
    organisation_id: uuid.UUID,
    start_date: date,
    end_date: date,
    search: str | None = None,
) -> list[tuple[Sale, str | None, str | None, Decimal, Decimal | None, int, int]]:
    """Return sales in [start_date, end_date) with line totals, COGS, line count, missing count."""
    line_agg = (
        select(
            SaleItem.sale_id.label("sale_id"),
            func.coalesce(func.sum(SaleItem.line_net), 0).label("net_total"),
            func.coalesce(
                func.sum(SaleItem.quantity * SaleItem.unit_cost_at_sale), 0
            ).label("cogs_known"),
            func.count(SaleItem.id).label("line_count"),
            func.count(SaleItem.id)
            .filter(SaleItem.unit_cost_at_sale.is_(None))
            .label("missing_cost_count"),
        )
        .where(SaleItem.organisation_id == organisation_id)
        .group_by(SaleItem.sale_id)
        .subquery()
    )

    stmt = (
        select(
            Sale,
            Customer.name,
            Branch.code,
            line_agg.c.net_total,
            line_agg.c.cogs_known,
            line_agg.c.line_count,
            line_agg.c.missing_cost_count,
        )
        .join(line_agg, line_agg.c.sale_id == Sale.id)
        .outerjoin(Customer, Customer.id == Sale.customer_id)
        .outerjoin(Branch, Branch.id == Sale.branch_id)
        .where(
            Sale.organisation_id == organisation_id,
            Sale.sale_date >= start_date,
            Sale.sale_date < end_date,
        )
    )

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Sale.sale_number.ilike(pattern),
                Sale.status.ilike(pattern),
                Customer.name.ilike(pattern),
                Branch.code.ilike(pattern),
            )
        )

    rows: list[tuple[Sale, str | None, str | None, Decimal, Decimal | None, int, int]] = []
    for sale, cust_name, branch_code, net_total, cogs_known, line_count, missing_cnt in (
        session.execute(stmt).all()
    ):
        cogs_val: Decimal | None = None if int(missing_cnt) > 0 else Decimal(cogs_known)
        rows.append(
            (
                sale,
                cust_name,
                branch_code,
                Decimal(net_total),
                cogs_val,
                int(line_count),
                int(missing_cnt),
            )
        )
    return rows


def get_expenses_in_period(
    session: Session,
    organisation_id: uuid.UUID,
    start_date: date,
    end_date: date,
    search: str | None = None,
) -> list[tuple[Expense, str, str | None, str | None]]:
    """Return expenses in [start_date, end_date) joined with category, branch, and fin_tx ref."""
    stmt = (
        select(Expense, TransactionCategory.name, Branch.code, FinancialTransaction.transaction_ref)
        .join(TransactionCategory, TransactionCategory.id == Expense.category_id)
        .outerjoin(Branch, Branch.id == Expense.branch_id)
        .outerjoin(
            FinancialTransaction, FinancialTransaction.id == Expense.financial_transaction_id
        )
        .where(
            Expense.organisation_id == organisation_id,
            Expense.expense_date >= start_date,
            Expense.expense_date < end_date,
        )
    )
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Expense.expense_ref.ilike(pattern),
                Expense.description.ilike(pattern),
                TransactionCategory.name.ilike(pattern),
                Branch.code.ilike(pattern),
            )
        )

    return [
        (exp, cat_name, branch_code, tx_ref)
        for exp, cat_name, branch_code, tx_ref in session.execute(stmt).all()
    ]


def get_sale_detail(
    session: Session,
    organisation_id: uuid.UUID,
    sale_id: uuid.UUID,
) -> tuple[Sale, str | None, str | None, str | None, list[tuple[SaleItem, str, str]]] | None:
    """Return sale header, customer, branch, refunded sale_number, and line items."""
    sale = session.execute(
        select(Sale).where(Sale.organisation_id == organisation_id, Sale.id == sale_id)
    ).scalar_one_or_none()
    if sale is None:
        return None

    cust_name: str | None = None
    if sale.customer_id is not None:
        cust_name = session.execute(
            select(Customer.name).where(
                Customer.organisation_id == organisation_id, Customer.id == sale.customer_id
            )
        ).scalar_one_or_none()

    branch_code: str | None = None
    if sale.branch_id is not None:
        branch_code = session.execute(
            select(Branch.code).where(
                Branch.organisation_id == organisation_id, Branch.id == sale.branch_id
            )
        ).scalar_one_or_none()

    refund_of_number: str | None = None
    if sale.refund_of_sale_id is not None:
        refund_of_number = session.execute(
            select(Sale.sale_number).where(
                Sale.organisation_id == organisation_id, Sale.id == sale.refund_of_sale_id
            )
        ).scalar_one_or_none()

    items_stmt = (
        select(SaleItem, Product.sku, Product.name)
        .join(Product, Product.id == SaleItem.product_id)
        .where(SaleItem.organisation_id == organisation_id, SaleItem.sale_id == sale.id)
        .order_by(SaleItem.line_number.asc())
    )
    items = [(item, sku, pname) for item, sku, pname in session.execute(items_stmt).all()]
    return sale, cust_name, branch_code, refund_of_number, items


def get_expense_detail(
    session: Session,
    organisation_id: uuid.UUID,
    expense_id: uuid.UUID,
) -> tuple[Expense, str, str | None, str | None] | None:
    stmt = (
        select(Expense, TransactionCategory.name, Branch.code, FinancialTransaction.transaction_ref)
        .join(TransactionCategory, TransactionCategory.id == Expense.category_id)
        .outerjoin(Branch, Branch.id == Expense.branch_id)
        .outerjoin(
            FinancialTransaction, FinancialTransaction.id == Expense.financial_transaction_id
        )
        .where(Expense.organisation_id == organisation_id, Expense.id == expense_id)
    )
    row = session.execute(stmt).first()
    if row is None:
        return None
    exp, cat_name, branch_code, tx_ref = row
    return exp, cat_name, branch_code, tx_ref


def get_ar_view_rows(session: Session, organisation_id: uuid.UUID) -> list[dict[str, Any]]:
    """Query live PostgreSQL view `v_receivables` (CURRENT_DATE aging, O-13 / D8)."""
    stmt = text(
        """
        SELECT invoice_id, invoice_number, customer_id, customer_name, issue_date, due_date,
               total_amount, paid_amount, open_balance, days_past_due, aging_bucket,
               currency, reference_note
        FROM v_receivables
        WHERE organisation_id = :org_id
        ORDER BY due_date ASC NULLS LAST, invoice_number ASC
        """
    )
    return [dict(row._mapping) for row in session.execute(stmt, {"org_id": organisation_id}).all()]


def get_ap_view_rows(session: Session, organisation_id: uuid.UUID) -> list[dict[str, Any]]:
    """Query live PostgreSQL view `v_payables` (CURRENT_DATE aging, O-13 / D8)."""
    stmt = text(
        """
        SELECT invoice_id, invoice_number, supplier_id, supplier_name, issue_date, due_date,
               total_amount, paid_amount, open_balance, days_past_due, aging_bucket,
               currency, reference_note
        FROM v_payables
        WHERE organisation_id = :org_id
        ORDER BY due_date ASC NULLS LAST, invoice_number ASC
        """
    )
    return [dict(row._mapping) for row in session.execute(stmt, {"org_id": organisation_id}).all()]


def get_invoices_with_parties(
    session: Session,
    organisation_id: uuid.UUID,
    as_of: date,
    direction: str | None = None,
    include_cancelled: bool = False,
) -> list[tuple[Invoice, str, str | None, str | None]]:
    """Return invoices issued on or before `as_of` with party name and linked sale/PO ref."""
    stmt = (
        select(Invoice, Customer.name, Supplier.name, Sale.sale_number, PurchaseOrder.po_number)
        .outerjoin(Customer, Customer.id == Invoice.customer_id)
        .outerjoin(Supplier, Supplier.id == Invoice.supplier_id)
        .outerjoin(Sale, Sale.id == Invoice.sale_id)
        .outerjoin(PurchaseOrder, PurchaseOrder.id == Invoice.purchase_order_id)
        .where(
            Invoice.organisation_id == organisation_id,
            Invoice.issue_date <= as_of,
        )
        .order_by(Invoice.issue_date.desc(), Invoice.invoice_number.desc())
    )
    if direction in ("sales", "purchase"):
        stmt = stmt.where(Invoice.direction == direction)
    if not include_cancelled:
        stmt = stmt.where(Invoice.status != "cancelled")

    out: list[tuple[Invoice, str, str | None, str | None]] = []
    for inv, cust_name, sup_name, sale_num, po_num in session.execute(stmt).all():
        party_name = cust_name if inv.direction == "sales" else sup_name
        out.append((inv, party_name or "Unknown Party", sale_num, po_num))
    return out


def get_allocations_as_of(
    session: Session,
    organisation_id: uuid.UUID,
    as_of: date,
    invoice_id: uuid.UUID | None = None,
) -> list[tuple[uuid.UUID, Payment, PaymentAllocation]]:
    """Return payment allocations whose payment_date <= as_of."""
    stmt = (
        select(PaymentAllocation.invoice_id, Payment, PaymentAllocation)
        .join(Payment, Payment.id == PaymentAllocation.payment_id)
        .where(
            PaymentAllocation.organisation_id == organisation_id,
            Payment.organisation_id == organisation_id,
            Payment.payment_date <= as_of,
        )
        .order_by(Payment.payment_date.asc(), Payment.payment_ref.asc())
    )
    if invoice_id is not None:
        stmt = stmt.where(PaymentAllocation.invoice_id == invoice_id)
    return [(inv_id, pmt, pa) for inv_id, pmt, pa in session.execute(stmt).all()]


def get_invoice_detail_record(
    session: Session,
    organisation_id: uuid.UUID,
    invoice_id: uuid.UUID,
) -> tuple[Invoice, str, str | None, str | None, list[tuple[InvoiceItem, str | None]]] | None:
    stmt = (
        select(Invoice, Customer.name, Supplier.name, Sale.sale_number, PurchaseOrder.po_number)
        .outerjoin(Customer, Customer.id == Invoice.customer_id)
        .outerjoin(Supplier, Supplier.id == Invoice.supplier_id)
        .outerjoin(Sale, Sale.id == Invoice.sale_id)
        .outerjoin(PurchaseOrder, PurchaseOrder.id == Invoice.purchase_order_id)
        .where(Invoice.organisation_id == organisation_id, Invoice.id == invoice_id)
    )
    row = session.execute(stmt).first()
    if row is None:
        return None
    inv, cust_name, sup_name, sale_num, po_num = row
    party_name = (cust_name if inv.direction == "sales" else sup_name) or "Unknown Party"

    item_stmt = (
        select(InvoiceItem, Product.sku)
        .outerjoin(Product, Product.id == InvoiceItem.product_id)
        .where(InvoiceItem.organisation_id == organisation_id, InvoiceItem.invoice_id == inv.id)
        .order_by(InvoiceItem.line_number.asc())
    )
    items = [(ii, sku) for ii, sku in session.execute(item_stmt).all()]
    return inv, party_name, sale_num, po_num, items
