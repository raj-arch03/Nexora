"""Application service orchestration for ProfitPilot API endpoints (P06).

Reuses deterministic P05 calculation functions from `app.services.finance` and
SQLAlchemy queries from `app.repositories.finance`. Never duplicates formulas.
"""

from __future__ import annotations

import calendar
import uuid
from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.core.exceptions import NotFoundError, ValidationFailedError
from app.models.business import Organisation
from app.repositories import finance as repo
from app.schemas.finance import (
    AgingListResponse,
    CashFlowResponse,
    FinanceSummaryResponse,
    IncompleteReason,
    InvoiceAllocationDetail,
    InvoiceDetailLine,
    InvoiceDetailResponse,
    InvoiceListItem,
    InvoiceListResponse,
    MonthlyCashFlowPoint,
    OpenInvoiceItem,
    PeriodComparisonInfo,
    PeriodInfo,
    SaleDetailLine,
    TransactionDetailResponse,
    TransactionListItem,
    TransactionListResponse,
)
from app.services.finance import (
    FIN_DEFS_VERSION,
    calculate_cash_movement,
    calculate_payables_as_of,
    calculate_profit_summary,
    calculate_receivables_as_of,
    classify_aging_bucket,
)

TWO_DP = Decimal("0.01")
THREE_DP = Decimal("0.001")
FOUR_DP = Decimal("0.0001")
ZERO = Decimal("0.00")
OVERDUE_BUCKETS = frozenset({"1_to_30", "31_to_60", "61_to_90", "over_90"})


def _q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _fmt2(val: Decimal | None) -> str | None:
    return None if val is None else str(_q2(val))


def _fmt3(val: Decimal) -> str:
    return str(val.quantize(THREE_DP, rounding=ROUND_HALF_UP))


def _fmt4(val: Decimal | None) -> str | None:
    return None if val is None else str(val.quantize(FOUR_DP, rounding=ROUND_HALF_UP))


def get_reference_date() -> date:
    """Return the configured synthetic reference date (distinct from wall-clock CURRENT_DATE)."""
    return date.fromisoformat(get_settings().demo_reference_date)


def resolve_workspace(session: Session) -> Organisation:
    """Resolve the single configured synthetic prototype workspace (replaced by auth in M2)."""
    slug = get_settings().demo_org_slug
    org = repo.get_organisation_by_slug(session, slug)
    if org is None:
        raise NotFoundError(
            "Configured workspace organisation not found. Run the synthetic seed script first.",
            details={"workspace_slug": slug},
        )
    return org


def _validate_period(start_date: date, end_date: date) -> None:
    if end_date <= start_date:
        raise ValidationFailedError(
            "Invalid reporting period: `end` (exclusive) must be after `start` (inclusive).",
            details={"start": start_date.isoformat(), "end": end_date.isoformat()},
        )


def _shift_months(d: date, delta_months: int) -> date:
    total = (d.year * 12 + (d.month - 1)) + delta_months
    year, month_idx = divmod(total, 12)
    month = month_idx + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _previous_period(start_date: date, end_date: date) -> tuple[date, date]:
    """Use calendar-month shifts for full-month ranges, equal day span otherwise."""
    if start_date.day == 1 and end_date.day == 1:
        months = (end_date.year - start_date.year) * 12 + (end_date.month - start_date.month)
        if months >= 1:
            return _shift_months(start_date, -months), start_date
    span_days = (end_date - start_date).days
    return start_date - timedelta(days=span_days), start_date


def _build_period_info(session: Session, org: Organisation, start: date, end: date) -> PeriodInfo:
    return PeriodInfo(
        start=start,
        end_exclusive=end,
        timezone=org.timezone,
        reference_date=get_reference_date(),
        system_current_date=repo.get_db_current_date(session),
    )


def _parse_incomplete_reasons(raw_reasons: tuple[str, ...]) -> list[IncompleteReason]:
    parsed: list[IncompleteReason] = []
    for entry in raw_reasons:
        if ":" in entry:
            code, count_str = entry.split(":", 1)
            count = int(count_str) if count_str.isdigit() else 1
        else:
            code, count = entry, 1
        parsed.append(IncompleteReason(metric="cogs", reason=code, count=count))
    return parsed


def _get_aging_response(
    session: Session,
    org: Organisation,
    direction: Literal["receivables", "payables"],
    as_of: date,
) -> AgingListResponse:
    db_today = repo.get_db_current_date(session)
    ref_date = get_reference_date()
    inv_dir: Literal["sales", "purchase"] = "sales" if direction == "receivables" else "purchase"

    items: list[OpenInvoiceItem] = []
    by_bucket: dict[str, Decimal] = defaultdict(lambda: ZERO)
    total_open = ZERO
    overdue_total = ZERO

    if as_of == db_today:
        aging_source: Literal["pg_view_current_date", "historical_as_of_allocations"] = (
            "pg_view_current_date"
        )
        rows = (
            repo.get_ar_view_rows(session, org.id)
            if direction == "receivables"
            else repo.get_ap_view_rows(session, org.id)
        )
        for r in rows:
            bal = _q2(Decimal(r["open_balance"]))
            bucket = str(r["aging_bucket"])
            total_open += bal
            by_bucket[bucket] += bal
            if bucket in OVERDUE_BUCKETS:
                overdue_total += bal
            party_id = r["customer_id"] if direction == "receivables" else r["supplier_id"]
            party_name = r["customer_name"] if direction == "receivables" else r["supplier_name"]
            status_label = "overdue" if bucket in OVERDUE_BUCKETS else "open"
            items.append(
                OpenInvoiceItem(
                    invoice_id=str(r["invoice_id"]),
                    invoice_number=str(r["invoice_number"]),
                    direction=inv_dir,
                    party_id=str(party_id),
                    party_name=str(party_name),
                    issue_date=r["issue_date"],
                    due_date=r["due_date"],
                    total_amount=str(_q2(Decimal(r["total_amount"]))),
                    paid_amount=str(_q2(Decimal(r["paid_amount"]))),
                    open_balance=str(bal),
                    days_past_due=(
                        int(r["days_past_due"]) if r["days_past_due"] is not None else None
                    ),
                    aging_bucket=bucket,
                    status=status_label,
                    reference_note=r["reference_note"],
                )
            )
    else:
        aging_source = "historical_as_of_allocations"
        summary = (
            calculate_receivables_as_of(session, org.id, as_of)
            if direction == "receivables"
            else calculate_payables_as_of(session, org.id, as_of)
        )
        total_open = summary.total_open
        for k, v in summary.by_bucket.items():
            by_bucket[k] = v
            if k in OVERDUE_BUCKETS:
                overdue_total += v
        for row in summary.rows:
            status_label = "overdue" if row.aging_bucket in OVERDUE_BUCKETS else "open"
            items.append(
                OpenInvoiceItem(
                    invoice_id=str(row.invoice_id),
                    invoice_number=row.invoice_number,
                    direction=inv_dir,
                    party_id=str(row.party_id),
                    party_name=row.party_name,
                    issue_date=row.issue_date,
                    due_date=row.due_date,
                    total_amount=str(row.total_amount),
                    paid_amount=str(row.paid_amount),
                    open_balance=str(row.open_balance),
                    days_past_due=row.days_past_due,
                    aging_bucket=row.aging_bucket,
                    status=status_label,
                )
            )

    return AgingListResponse(
        direction=direction,
        as_of=as_of,
        reference_date=ref_date,
        system_current_date=db_today,
        aging_source=aging_source,
        definition_version=FIN_DEFS_VERSION,
        total_open=str(_q2(total_open)),
        overdue_total=str(_q2(overdue_total)),
        by_bucket={k: str(_q2(v)) for k, v in sorted(by_bucket.items())},
        items=items,
    )


def get_receivables_report(session: Session, as_of: date | None = None) -> AgingListResponse:
    org = resolve_workspace(session)
    effective_as_of = as_of or get_reference_date()
    return _get_aging_response(session, org, "receivables", effective_as_of)


def get_payables_report(session: Session, as_of: date | None = None) -> AgingListResponse:
    org = resolve_workspace(session)
    effective_as_of = as_of or get_reference_date()
    return _get_aging_response(session, org, "payables", effective_as_of)


def get_finance_summary(
    session: Session,
    start_date: date,
    end_date: date,
    as_of: date | None = None,
) -> FinanceSummaryResponse:
    _validate_period(start_date, end_date)
    org = resolve_workspace(session)
    effective_as_of = as_of or get_reference_date()

    profit = calculate_profit_summary(session, org.id, start_date, end_date)
    cash = calculate_cash_movement(session, org.id, start_date, end_date)
    ar = _get_aging_response(session, org, "receivables", effective_as_of)
    ap = _get_aging_response(session, org, "payables", effective_as_of)

    prev_start, prev_end = _previous_period(start_date, end_date)
    prev_profit = calculate_profit_summary(session, org.id, prev_start, prev_end)
    rev_delta = _q2(profit.revenue - prev_profit.revenue)
    rev_pct: str | None = None
    if prev_profit.revenue != ZERO:
        rev_pct = str(_q2((rev_delta / prev_profit.revenue) * Decimal("100")))
    net_delta: str | None = None
    if (
        profit.net_profit_pre_tax_simplified is not None
        and prev_profit.net_profit_pre_tax_simplified is not None
    ):
        net_delta = str(
            _q2(profit.net_profit_pre_tax_simplified - prev_profit.net_profit_pre_tax_simplified)
        )

    return FinanceSummaryResponse(
        period=_build_period_info(session, org, start_date, end_date),
        workspace_name=org.name,
        is_synthetic=org.is_synthetic,
        definition_version=profit.definition_version,
        as_of=effective_as_of,
        status=profit.status,
        incomplete_reasons=_parse_incomplete_reasons(profit.incomplete_reasons),
        metrics={
            "revenue": _fmt2(profit.revenue),
            "cogs": _fmt2(profit.cogs),
            "gross_profit": _fmt2(profit.gross_profit),
            "gross_margin_pct": _fmt2(profit.gross_margin_pct),
            "operating_expenses": _fmt2(profit.operating_expenses),
            "non_operating_expenses_excluded": _fmt2(profit.non_operating_expenses_excluded),
            "net_profit_pre_tax": _fmt2(profit.net_profit_pre_tax_simplified),
            "net_margin_pct": _fmt2(profit.net_margin_pct),
            "refunds_subtracted": _fmt2(profit.refunds_subtracted),
            "cancelled_sales_excluded": _fmt2(profit.cancelled_sales_excluded),
            "cash_in": _fmt2(cash.cash_in),
            "cash_out": _fmt2(cash.cash_out),
            "net_cash_movement": _fmt2(cash.net_cash_movement),
            "unpaid_recorded_amount": _fmt2(cash.unpaid_recorded_amount),
            "invoice_payments_in": _fmt2(cash.invoice_payments_in),
            "invoice_payments_out": _fmt2(cash.invoice_payments_out),
        },
        receivables_open=ar.total_open,
        receivables_overdue=ar.overdue_total,
        payables_open=ap.total_open,
        payables_overdue=ap.overdue_total,
        comparison=PeriodComparisonInfo(
            previous_start=prev_start,
            previous_end_exclusive=prev_end,
            current_revenue=str(profit.revenue),
            previous_revenue=str(prev_profit.revenue),
            revenue_delta=str(rev_delta),
            revenue_change_pct=rev_pct,
            previous_net_profit_pre_tax=_fmt2(prev_profit.net_profit_pre_tax_simplified),
            net_profit_delta=net_delta,
        ),
    )


def get_cash_flow_report(
    session: Session,
    start_date: date,
    end_date: date,
    as_of: date | None = None,
) -> CashFlowResponse:
    _validate_period(start_date, end_date)
    org = resolve_workspace(session)
    effective_as_of = as_of or get_reference_date()

    # Clamp slice boundaries to calendar months inside [start_date, end_date).
    monthly: list[MonthlyCashFlowPoint] = []
    cursor = date(start_date.year, start_date.month, 1)
    while cursor < end_date:
        next_month = _shift_months(cursor, 1)
        slice_start = max(cursor, start_date)
        slice_end = min(next_month, end_date)
        p_sum = calculate_profit_summary(session, org.id, slice_start, slice_end)
        c_sum = calculate_cash_movement(session, org.id, slice_start, slice_end)
        monthly.append(
            MonthlyCashFlowPoint(
                month=f"{cursor.year:04d}-{cursor.month:02d}",
                start=slice_start,
                end_exclusive=slice_end,
                status=p_sum.status,
                revenue=str(p_sum.revenue),
                cogs=_fmt2(p_sum.cogs),
                gross_profit=_fmt2(p_sum.gross_profit),
                operating_expenses=str(p_sum.operating_expenses),
                net_profit_pre_tax=_fmt2(p_sum.net_profit_pre_tax_simplified),
                cash_in=str(c_sum.cash_in),
                cash_out=str(c_sum.cash_out),
                net_cash_flow=str(c_sum.net_cash_movement),
            )
        )
        cursor = next_month

    totals = calculate_cash_movement(session, org.id, start_date, end_date)
    return CashFlowResponse(
        period=_build_period_info(session, org, start_date, end_date),
        definition_version=FIN_DEFS_VERSION,
        as_of=effective_as_of,
        totals={
            "cash_in": str(totals.cash_in),
            "cash_out": str(totals.cash_out),
            "net_cash_movement": str(totals.net_cash_movement),
            "unpaid_recorded_amount": str(totals.unpaid_recorded_amount),
            "invoice_payments_in": str(totals.invoice_payments_in),
            "invoice_payments_out": str(totals.invoice_payments_out),
        },
        monthly=monthly,
    )


def list_transactions(
    session: Session,
    start_date: date,
    end_date: date,
    kind: Literal["all", "sale", "expense"] = "all",
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> TransactionListResponse:
    _validate_period(start_date, end_date)
    org = resolve_workspace(session)
    items: list[TransactionListItem] = []

    if kind in ("all", "sale"):
        for sale, cust_name, branch_code, net_total, cogs_val, line_cnt, missing_cnt in (
            repo.get_sales_in_period(session, org.id, start_date, end_date, search=search)
        ):
            if sale.status == "refund":
                cat = "Sales Refund"
                op_flag = "Included · Refund (FD-01)"
                display_amt = -_q2(net_total)
                display_cogs = None if missing_cnt > 0 or cogs_val is None else -_q2(cogs_val)
            elif sale.status == "cancelled":
                cat = "Cancelled Sale"
                op_flag = "Excluded (FD-01)"
                display_amt = _q2(net_total)
                display_cogs = None
            else:
                cat = "Sales Order"
                op_flag = "Included (FD-01)"
                display_amt = _q2(net_total)
                display_cogs = None if missing_cnt > 0 or cogs_val is None else _q2(cogs_val)

            cust_label = cust_name or "Walk-in / Unassigned"
            items.append(
                TransactionListItem(
                    id=str(sale.id),
                    source="sale",
                    date=sale.sale_date,
                    reference=sale.sale_number,
                    category=cat,
                    status=sale.status,
                    payment_status=sale.payment_status,
                    operating_flag=op_flag,
                    amount=str(display_amt),
                    cogs=_fmt2(display_cogs),
                    cost_status=(
                        None
                        if sale.status == "cancelled"
                        else ("incomplete" if missing_cnt > 0 else "complete")
                    ),
                    detail=f"{line_cnt} line item(s) · {cust_label} · branch {branch_code or '—'}",
                    branch_code=branch_code,
                )
            )

    if kind in ("all", "expense"):
        for exp, cat_name, branch_code, _tx_ref in repo.get_expenses_in_period(
            session, org.id, start_date, end_date, search=search
        ):
            op_flag = "Operating (FD-04)" if exp.is_operating else "Non-operating (Excluded)"
            items.append(
                TransactionListItem(
                    id=str(exp.id),
                    source="expense",
                    date=exp.expense_date,
                    reference=exp.expense_ref,
                    category=cat_name,
                    status="recorded",
                    payment_status=exp.payment_status,
                    operating_flag=op_flag,
                    amount=str(-_q2(Decimal(exp.amount))),
                    cogs=None,
                    cost_status=None,
                    detail=f"{exp.description} · branch {branch_code or '—'}",
                    branch_code=branch_code,
                )
            )

    items.sort(key=lambda r: (r.date, r.reference), reverse=True)
    total = len(items)
    offset = (page - 1) * page_size
    page_items = items[offset : offset + page_size]

    return TransactionListResponse(
        period=_build_period_info(session, org, start_date, end_date),
        page=page,
        page_size=page_size,
        total=total,
        items=page_items,
    )


def get_transaction_detail(
    session: Session,
    tx_source: Literal["sale", "expense"],
    tx_id: uuid.UUID,
) -> TransactionDetailResponse:
    org = resolve_workspace(session)
    if tx_source == "sale":
        found = repo.get_sale_detail(session, org.id, tx_id)
        if found is None:
            raise NotFoundError("Sale record not found.", details={"id": str(tx_id)})
        sale, cust_name, branch_code, refund_of_num, raw_lines = found

        net_total = ZERO
        tax_total = ZERO
        cogs_total = ZERO
        missing_cost = False
        detail_lines: list[SaleDetailLine] = []

        for item, sku, pname in raw_lines:
            lnet = _q2(Decimal(item.line_net))
            ltax = _q2(Decimal(item.tax_amount))
            net_total += lnet
            tax_total += ltax
            if item.unit_cost_at_sale is None:
                missing_cost = True
            else:
                cogs_total += _q2(Decimal(item.quantity) * Decimal(item.unit_cost_at_sale))
            detail_lines.append(
                SaleDetailLine(
                    line_number=item.line_number,
                    sku=sku,
                    product_name=pname,
                    quantity=_fmt3(Decimal(item.quantity)),
                    unit_price=str(_q2(Decimal(item.unit_price))),
                    discount=str(_q2(Decimal(item.discount))),
                    line_net=str(lnet),
                    tax_amount=str(ltax),
                    unit_cost_at_sale=(
                        _fmt4(Decimal(item.unit_cost_at_sale))
                        if item.unit_cost_at_sale is not None
                        else None
                    ),
                )
            )

        sign = Decimal("-1") if sale.status == "refund" else Decimal("1")
        display_amt = _q2(sign * net_total)
        cogs_out: str | None = None
        if sale.status != "cancelled" and not missing_cost:
            cogs_out = str(_q2(sign * cogs_total))
        op_flag = (
            "Excluded (FD-01)"
            if sale.status == "cancelled"
            else ("Included · Refund (FD-01)" if sale.status == "refund" else "Included (FD-01)")
        )
        cat = (
            "Sales Refund"
            if sale.status == "refund"
            else ("Cancelled Sale" if sale.status == "cancelled" else "Sales Order")
        )
        return TransactionDetailResponse(
            id=str(sale.id),
            source="sale",
            reference=sale.sale_number,
            date=sale.sale_date,
            status=sale.status,
            payment_status=sale.payment_status,
            operating_flag=op_flag,
            category=cat,
            branch_code=branch_code,
            party_name=cust_name,
            amount=str(display_amt),
            tax_amount=str(_q2(sign * tax_total)),
            cogs=cogs_out,
            cost_status=(
                None
                if sale.status == "cancelled"
                else ("incomplete" if missing_cost else "complete")
            ),
            description=f"{len(detail_lines)} line item(s) recorded under {sale.sale_number}.",
            source_type=sale.source_type,
            source_ref=sale.source_ref,
            linked_refund_of_sale_number=refund_of_num,
            lines=detail_lines,
        )

    found_exp = repo.get_expense_detail(session, org.id, tx_id)
    if found_exp is None:
        raise NotFoundError("Expense record not found.", details={"id": str(tx_id)})
    exp, cat_name, branch_code, tx_ref = found_exp
    return TransactionDetailResponse(
        id=str(exp.id),
        source="expense",
        reference=exp.expense_ref,
        date=exp.expense_date,
        status="recorded",
        payment_status=exp.payment_status,
        operating_flag="Operating (FD-04)" if exp.is_operating else "Non-operating (Excluded)",
        category=cat_name,
        branch_code=branch_code,
        amount=str(-_q2(Decimal(exp.amount))),
        description=exp.description,
        source_type=exp.source_type,
        source_ref=exp.source_ref,
        linked_financial_transaction_ref=tx_ref,
    )


def _derive_invoice_status(
    invoice_status: str,
    paid: Decimal,
    open_bal: Decimal,
    aging_bucket: str | None,
) -> Literal["open", "partial", "paid", "overdue", "cancelled"]:
    if invoice_status == "cancelled":
        return "cancelled"
    if open_bal <= ZERO:
        return "paid"
    if aging_bucket in OVERDUE_BUCKETS:
        return "overdue"
    if paid > ZERO:
        return "partial"
    return "open"


def list_invoices(
    session: Session,
    direction: Literal["all", "sales", "purchase"] = "all",
    as_of: date | None = None,
    include_paid: bool = True,
    include_cancelled: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> InvoiceListResponse:
    org = resolve_workspace(session)
    effective_as_of = as_of or get_reference_date()
    db_today = repo.get_db_current_date(session)
    aging_source: Literal["pg_view_current_date", "historical_as_of_allocations"] = (
        "pg_view_current_date" if effective_as_of == db_today else "historical_as_of_allocations"
    )

    dir_filter = None if direction == "all" else direction
    invoices = repo.get_invoices_with_parties(
        session,
        org.id,
        as_of=effective_as_of,
        direction=dir_filter,
        include_cancelled=include_cancelled,
    )
    allocs = repo.get_allocations_as_of(session, org.id, as_of=effective_as_of)
    paid_in: dict[uuid.UUID, Decimal] = defaultdict(lambda: ZERO)
    paid_out: dict[uuid.UUID, Decimal] = defaultdict(lambda: ZERO)
    for inv_id, pmt, pa in allocs:
        if pmt.direction == "in":
            paid_in[inv_id] += Decimal(pa.amount_allocated)
        elif pmt.direction == "out":
            paid_out[inv_id] += Decimal(pa.amount_allocated)

    rows: list[InvoiceListItem] = []
    ar_open = ZERO
    ar_overdue = ZERO
    ap_open = ZERO
    ap_overdue = ZERO

    for inv, party_name, _sale_num, _po_num in invoices:
        total_amt = _q2(Decimal(inv.total_amount))
        paid_amt = _q2(paid_in[inv.id] if inv.direction == "sales" else paid_out[inv.id])
        open_bal = ZERO if inv.status == "cancelled" else _q2(max(ZERO, total_amt - paid_amt))
        dpd: int | None = None
        bucket: str | None = None
        if inv.status != "cancelled" and open_bal > ZERO:
            dpd, bucket = classify_aging_bucket(inv.due_date, effective_as_of)
            if inv.direction == "sales":
                ar_open += open_bal
                if bucket in OVERDUE_BUCKETS:
                    ar_overdue += open_bal
            else:
                ap_open += open_bal
                if bucket in OVERDUE_BUCKETS:
                    ap_overdue += open_bal

        derived = _derive_invoice_status(inv.status, paid_amt, open_bal, bucket)
        if not include_paid and derived == "paid":
            continue

        inv_dir: Literal["sales", "purchase"] = (
            "sales" if inv.direction == "sales" else "purchase"
        )
        rows.append(
            InvoiceListItem(
                id=str(inv.id),
                invoice_number=inv.invoice_number,
                direction=inv_dir,
                party_name=party_name,
                issue_date=inv.issue_date,
                due_date=inv.due_date,
                total_amount=str(total_amt),
                paid_amount=str(paid_amt),
                open_balance=str(open_bal),
                days_past_due=dpd,
                aging_bucket=bucket,
                invoice_status=inv.status,
                derived_status=derived,
                reference_note=inv.reference_note,
            )
        )

    total_rows = len(rows)
    offset = (page - 1) * page_size
    page_items = rows[offset : offset + page_size]

    return InvoiceListResponse(
        as_of=effective_as_of,
        reference_date=get_reference_date(),
        system_current_date=db_today,
        aging_source=aging_source,
        page=page,
        page_size=page_size,
        total=total_rows,
        totals={
            "receivables_open": str(_q2(ar_open)),
            "receivables_overdue": str(_q2(ar_overdue)),
            "payables_open": str(_q2(ap_open)),
            "payables_overdue": str(_q2(ap_overdue)),
        },
        items=page_items,
    )


def get_invoice_detail(
    session: Session,
    invoice_id: uuid.UUID,
    as_of: date | None = None,
) -> InvoiceDetailResponse:
    org = resolve_workspace(session)
    found = repo.get_invoice_detail_record(session, org.id, invoice_id)
    if found is None:
        raise NotFoundError("Invoice not found.", details={"id": str(invoice_id)})
    inv, party_name, sale_num, po_num, raw_items = found

    effective_as_of = as_of or get_reference_date()
    db_today = repo.get_db_current_date(session)
    expected_dir = "in" if inv.direction == "sales" else "out"

    alloc_rows = repo.get_allocations_as_of(session, org.id, effective_as_of, invoice_id=inv.id)
    paid_amt = ZERO
    alloc_details: list[InvoiceAllocationDetail] = []
    for _inv_id, pmt, pa in alloc_rows:
        if pmt.direction != expected_dir:
            continue
        amt_alloc = _q2(Decimal(pa.amount_allocated))
        paid_amt += amt_alloc
        alloc_details.append(
            InvoiceAllocationDetail(
                payment_id=str(pmt.id),
                payment_ref=pmt.payment_ref,
                payment_date=pmt.payment_date,
                direction=pmt.direction,
                method=pmt.method,
                payment_amount=str(_q2(Decimal(pmt.amount))),
                amount_allocated=str(amt_alloc),
                note=pmt.note,
            )
        )

    total_amt = _q2(Decimal(inv.total_amount))
    open_bal = ZERO if inv.status == "cancelled" else _q2(max(ZERO, total_amt - paid_amt))
    dpd: int | None = None
    bucket: str | None = None
    if inv.status != "cancelled" and open_bal > ZERO:
        dpd, bucket = classify_aging_bucket(inv.due_date, effective_as_of)

    inv_dir: Literal["sales", "purchase"] = "sales" if inv.direction == "sales" else "purchase"
    return InvoiceDetailResponse(
        id=str(inv.id),
        invoice_number=inv.invoice_number,
        direction=inv_dir,
        party_name=party_name,
        issue_date=inv.issue_date,
        due_date=inv.due_date,
        as_of=effective_as_of,
        reference_date=get_reference_date(),
        system_current_date=db_today,
        total_amount=str(total_amt),
        tax_amount=str(_q2(Decimal(inv.tax_amount))),
        paid_amount=str(_q2(paid_amt)),
        open_balance=str(open_bal),
        days_past_due=dpd,
        aging_bucket=bucket,
        invoice_status=inv.status,
        derived_status=_derive_invoice_status(inv.status, paid_amt, open_bal, bucket),
        reference_note=inv.reference_note,
        linked_sale_number=sale_num,
        linked_po_number=po_num,
        source_type=inv.source_type,
        source_ref=inv.source_ref,
        lines=[
            InvoiceDetailLine(
                line_number=ii.line_number,
                sku=sku,
                description=ii.description,
                quantity=_fmt3(Decimal(ii.quantity)),
                unit_price=str(_q2(Decimal(ii.unit_price))),
                line_total=str(_q2(Decimal(ii.line_total))),
                tax_amount=str(_q2(Decimal(ii.tax_amount))),
            )
            for ii, sku in raw_items
        ],
        allocations=alloc_details,
    )
