"""Consolidated NeuroBiz KPI Engine (`P08`, Layer 6).

Reuses ProfitPilot (`finance_reporting`) and SupplyIQ (`inventory_reporting`)
services directly — zero duplicated financial or inventory formulas, zero
second source of truth.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailedError
from app.repositories import finance as finance_repo
from app.repositories import neurobiz as repo
from app.schemas.finance import PeriodInfo
from app.schemas.neurobiz import (
    ConsolidatedFinanceMetrics,
    ConsolidatedInventoryMetrics,
    DefinitionVersions,
    NeuroBizActivityResponse,
    NeuroBizSummaryResponse,
    NeuroBizTopProductsResponse,
    NeuroBizTrendsResponse,
    TopProductItem,
)
from app.services import finance_reporting, inventory_reporting
from app.services.finance import FIN_DEFS_VERSION, calculate_revenue
from app.services.inventory import INV_DEFS_VERSION

TWO_DP = Decimal("0.01")
THREE_DP = Decimal("0.001")
ZERO = Decimal("0.00")


def _q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _q3(val: Decimal) -> Decimal:
    return val.quantize(THREE_DP, rounding=ROUND_HALF_UP)


def _validate_period(start_date: date, end_date: date) -> None:
    if end_date <= start_date:
        raise ValidationFailedError(
            "Invalid reporting period: `end` (exclusive) must be after `start` (inclusive).",
            details={"start": start_date.isoformat(), "end": end_date.isoformat()},
        )


def get_neurobiz_summary(
    session: Session,
    start_date: date,
    end_date: date,
    as_of: date | None = None,
) -> NeuroBizSummaryResponse:
    """Consolidate ProfitPilot period metrics + SupplyIQ snapshot metrics."""
    _validate_period(start_date, end_date)
    effective_as_of = as_of or finance_reporting.get_reference_date()

    fin = finance_reporting.get_finance_summary(
        session, start_date, end_date, as_of=effective_as_of
    )
    inv = inventory_reporting.get_inventory_summary(session, as_of=effective_as_of)
    m = fin.metrics

    return NeuroBizSummaryResponse(
        period=fin.period,
        inventory_as_of=inv.as_of,
        reference_date=fin.period.reference_date,
        system_current_date=fin.period.system_current_date,
        date_semantics_note=(
            f"Financial KPIs aggregate activity in half-open period "
            f"[{start_date}, {end_date}). Inventory KPIs and AR/AP balances are "
            f"point-in-time snapshots as of {effective_as_of}."
        ),
        workspace_name=fin.workspace_name,
        is_synthetic=fin.is_synthetic,
        definition_versions=DefinitionVersions(
            finance=fin.definition_version,
            inventory=inv.definition_version,
        ),
        financials=ConsolidatedFinanceMetrics(
            status=fin.status,
            incomplete_reasons=fin.incomplete_reasons,
            revenue=m.get("revenue"),
            cogs=m.get("cogs"),
            gross_profit=m.get("gross_profit"),
            gross_margin_pct=m.get("gross_margin_pct"),
            operating_expenses=m.get("operating_expenses"),
            non_operating_expenses_excluded=m.get("non_operating_expenses_excluded"),
            net_profit_pre_tax=m.get("net_profit_pre_tax"),
            net_margin_pct=m.get("net_margin_pct"),
            refunds_subtracted=m.get("refunds_subtracted"),
            cancelled_sales_excluded=m.get("cancelled_sales_excluded"),
            cash_in=m.get("cash_in"),
            cash_out=m.get("cash_out"),
            net_cash_movement=m.get("net_cash_movement"),
            receivables_open=fin.receivables_open,
            receivables_overdue=fin.receivables_overdue,
            payables_open=fin.payables_open,
            payables_overdue=fin.payables_overdue,
            comparison=fin.comparison,
        ),
        inventory=ConsolidatedInventoryMetrics(
            as_of=inv.as_of,
            status=inv.status,
            total_skus=inv.total_skus,
            total_units_on_hand=inv.total_units_on_hand,
            total_units_on_order=inv.total_units_on_order,
            known_valuation=inv.known_valuation,
            complete_valuation=inv.complete_valuation,
            incomplete_valuation_count=inv.incomplete_valuation_count,
            incomplete_skus=inv.incomplete_skus,
            low_stock_count=inv.low_stock_count,
            stockout_count=inv.stockout_count,
            dead_stock_count=inv.dead_stock_count,
            new_item_count=inv.new_item_count,
            no_reorder_count=inv.no_reorder_count,
            open_purchase_order_value=inv.open_purchase_order_value,
            dead_stock_days=inv.dead_stock_days,
            cache_in_sync=inv.cache_in_sync,
            incomplete_reason=inv.incomplete_reason,
        ),
    )


def get_neurobiz_trends(
    session: Session,
    start_date: date,
    end_date: date,
    as_of: date | None = None,
) -> NeuroBizTrendsResponse:
    """Delegate monthly revenue, expense, profit, and cash trends to ProfitPilot."""
    cf = finance_reporting.get_cash_flow_report(session, start_date, end_date, as_of=as_of)
    return NeuroBizTrendsResponse(
        period=cf.period,
        as_of=cf.as_of,
        definition_version=FIN_DEFS_VERSION,
        totals=cf.totals,
        monthly=cf.monthly,
    )


def get_top_products(
    session: Session,
    start_date: date,
    end_date: date,
    limit: int = 6,
) -> NeuroBizTopProductsResponse:
    """Rank top SKUs by net sales revenue (completed minus refunds, cancelled excluded)."""
    _validate_period(start_date, end_date)
    org = finance_reporting.resolve_workspace(session)
    total_rev, _refunds, _cancelled = calculate_revenue(session, org.id, start_date, end_date)
    rows = repo.get_top_products_in_period(session, org.id, start_date, end_date, limit=limit)
    ref_date = finance_reporting.get_reference_date()
    db_today = finance_repo.get_db_current_date(session)

    items: list[TopProductItem] = []
    for sku, name, rev, units in rows:
        rev_q = _q2(rev)
        share: str | None = (
            str(_q2((rev_q / total_rev) * Decimal("100"))) if total_rev > ZERO else None
        )
        items.append(
            TopProductItem(
                sku=sku,
                name=name,
                revenue=str(rev_q),
                units=str(_q3(units)),
                share_of_revenue_pct=share,
            )
        )

    return NeuroBizTopProductsResponse(
        period=PeriodInfo(
            start=start_date,
            end_exclusive=end_date,
            timezone=org.timezone,
            reference_date=ref_date,
            system_current_date=db_today,
        ),
        definition_version=FIN_DEFS_VERSION,
        total_period_revenue=str(total_rev),
        items=items,
    )


def get_recent_activity(
    session: Session,
    limit: int = 8,
    as_of: date | None = None,
) -> NeuroBizActivityResponse:
    """Return latest `limit` sales/expenses records up to `as_of` via ProfitPilot service."""
    effective_as_of = as_of or finance_reporting.get_reference_date()
    ref_date = finance_reporting.get_reference_date()
    db_today = finance_repo.get_db_current_date(session)
    tx_res = finance_reporting.list_transactions(
        session,
        start_date=date(2000, 1, 1),
        end_date=effective_as_of + timedelta(days=1),
        kind="all",
        page=1,
        page_size=limit,
    )
    return NeuroBizActivityResponse(
        as_of=effective_as_of,
        reference_date=ref_date,
        system_current_date=db_today,
        definition_version=f"{FIN_DEFS_VERSION}/{INV_DEFS_VERSION}",
        note=(
            f"Latest {len(tx_res.items)} recorded sales and expense items up to "
            f"{effective_as_of} (independent of reporting period filter)."
        ),
        items=tx_res.items,
    )
