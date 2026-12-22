"""Finance structured retrieval wrapping `ProfitPilot` (`finance_reporting.py`).

Reuses `fin-defs-v1` directly — zero SQL, zero duplicated formulas.
Clearly separates half-open period metrics from point-in-time AR/AP snapshots.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.ai.evidence import DataStatus, EvidenceItem, EvidencePeriod, build_evidence
from app.services import finance_reporting

_MAX_OPEN_INVOICES = 25


def _is_zero_str(val: str | None) -> bool:
    if val is None:
        return True
    return Decimal(val) == Decimal("0")


def retrieve_finance_summary(
    session: Session,
    start_date: date,
    end_date: date,
    as_of: date | None = None,
) -> EvidenceItem:
    res = finance_reporting.get_finance_summary(session, start_date, end_date, as_of=as_of)
    m = res.metrics
    is_empty = _is_zero_str(m.get("revenue")) and _is_zero_str(m.get("operating_expenses"))
    limitations = [
        "Synthetic Bluebird Stationers dataset only.",
        "Net profit is pre-tax and simplified (excludes tax, interest, depreciation).",
        "Revenue excludes tax and subtracts refunds on refund date; cancelled sales excluded.",
    ]
    if is_empty:
        limitations.append("No sales or operating expenses recorded in this reporting period.")
    for r in res.incomplete_reasons:
        limitations.append(f"Incomplete metric `{r.metric}`: {r.reason} (count={r.count}).")

    status: DataStatus = "empty" if is_empty and res.status == "complete" else res.status
    return build_evidence(
        source_module="profitpilot",
        evidence_kind="period_metric",
        source_ref="finance.summary",
        period=EvidencePeriod(
            start=res.period.start,
            end_exclusive=res.period.end_exclusive,
            timezone=res.period.timezone,
        ),
        as_of=res.as_of,
        facts={
            "revenue": m.get("revenue"),
            "cogs": m.get("cogs"),
            "gross_profit": m.get("gross_profit"),
            "gross_margin_pct": m.get("gross_margin_pct"),
            "operating_expenses": m.get("operating_expenses"),
            "non_operating_expenses_excluded": m.get("non_operating_expenses_excluded"),
            "net_profit_pre_tax": m.get("net_profit_pre_tax"),
            "net_margin_pct": m.get("net_margin_pct"),
            "refunds_subtracted": m.get("refunds_subtracted"),
            "cancelled_sales_excluded": m.get("cancelled_sales_excluded"),
            "cash_in": m.get("cash_in"),
            "cash_out": m.get("cash_out"),
            "net_cash_movement": m.get("net_cash_movement"),
            "incomplete_reasons": [r.model_dump(mode="json") for r in res.incomplete_reasons],
            "comparison": res.comparison.model_dump(mode="json"),
        },
        units="INR",
        currency="INR",
        definition_version=res.definition_version,
        data_status=status,
        limitations=limitations,
        navigation_url="/profitpilot",
    )


def retrieve_cash_movement(
    session: Session,
    start_date: date,
    end_date: date,
    as_of: date | None = None,
) -> EvidenceItem:
    res = finance_reporting.get_cash_flow_report(session, start_date, end_date, as_of=as_of)
    totals = res.totals
    is_empty = _is_zero_str(totals.get("cash_in")) and _is_zero_str(totals.get("cash_out"))
    limitations = [
        "Synthetic Bluebird Stationers dataset only.",
        "Cash movement counts paid financial transactions; profit is accrual-like (COGS-based).",
    ]
    if is_empty:
        limitations.append("No cash inflows or outflows recorded in this reporting period.")
    return build_evidence(
        source_module="profitpilot",
        evidence_kind="period_metric",
        source_ref="finance.cash_flow",
        period=EvidencePeriod(
            start=res.period.start,
            end_exclusive=res.period.end_exclusive,
            timezone=res.period.timezone,
        ),
        as_of=res.as_of,
        facts={
            "cash_in": totals.get("cash_in"),
            "cash_out": totals.get("cash_out"),
            "net_cash_movement": totals.get("net_cash_flow"),
            "months_count": len(res.monthly),
            "monthly": [pt.model_dump(mode="json") for pt in res.monthly],
        },
        units="INR",
        currency="INR",
        definition_version=res.definition_version,
        data_status="empty" if is_empty else "complete",
        limitations=limitations,
        navigation_url="/profitpilot",
    )


def retrieve_receivables(session: Session, as_of: date | None = None) -> EvidenceItem:
    res = finance_reporting.get_receivables_report(session, as_of=as_of)
    items = [it.model_dump(mode="json") for it in res.items[:_MAX_OPEN_INVOICES]]
    limitations = [
        "Point-in-time snapshot of open sales invoices minus payments allocated <= as_of.",
        f"Aging source: {res.aging_source}. Cancelled invoices excluded.",
    ]
    if len(res.items) > _MAX_OPEN_INVOICES:
        limitations.append(f"Open invoice list capped to {_MAX_OPEN_INVOICES} of {len(res.items)}.")
    return build_evidence(
        source_module="profitpilot",
        evidence_kind="point_in_time_snapshot",
        source_ref="finance.receivables",
        as_of=res.as_of,
        facts={
            "total_open": res.total_open,
            "overdue_total": res.overdue_total,
            "by_bucket": res.by_bucket,
            "open_invoice_count": len(res.items),
            "aging_source": res.aging_source,
            "open_invoices": items,
        },
        units="INR",
        currency="INR",
        definition_version=res.definition_version,
        data_status="complete" if res.items else "empty",
        limitations=limitations,
        navigation_url="/profitpilot",
    )


def retrieve_payables(session: Session, as_of: date | None = None) -> EvidenceItem:
    res = finance_reporting.get_payables_report(session, as_of=as_of)
    items = [it.model_dump(mode="json") for it in res.items[:_MAX_OPEN_INVOICES]]
    limitations = [
        "Point-in-time snapshot of open purchase invoices minus payments allocated <= as_of.",
        f"Aging source: {res.aging_source}. Cancelled invoices excluded.",
    ]
    if len(res.items) > _MAX_OPEN_INVOICES:
        limitations.append(f"Open invoice list capped to {_MAX_OPEN_INVOICES} of {len(res.items)}.")
    return build_evidence(
        source_module="profitpilot",
        evidence_kind="point_in_time_snapshot",
        source_ref="finance.payables",
        as_of=res.as_of,
        facts={
            "total_open": res.total_open,
            "overdue_total": res.overdue_total,
            "by_bucket": res.by_bucket,
            "open_invoice_count": len(res.items),
            "aging_source": res.aging_source,
            "open_invoices": items,
        },
        units="INR",
        currency="INR",
        definition_version=res.definition_version,
        data_status="complete" if res.items else "empty",
        limitations=limitations,
        navigation_url="/profitpilot",
    )
