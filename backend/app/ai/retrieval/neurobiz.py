"""Consolidated KPI structured retrieval wrapping `NeuroBiz` (`kpi_engine.py`).

Returns clearly separated `period_metric` (financials) and `point_in_time_snapshot`
(inventory/AR-AP) evidence items so periods and snapshots are never conflated.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.ai.evidence import EvidenceItem, EvidencePeriod, build_evidence
from app.intelligence import kpi_engine


def retrieve_neurobiz_kpis(
    session: Session,
    start_date: date,
    end_date: date,
    as_of: date | None = None,
) -> list[EvidenceItem]:
    res = kpi_engine.get_neurobiz_summary(session, start_date, end_date, as_of=as_of)
    fin = res.financials
    inv = res.inventory
    is_empty = (fin.revenue is None or Decimal(fin.revenue) == Decimal("0")) and (
        fin.operating_expenses is None or Decimal(fin.operating_expenses) == Decimal("0")
    )

    fin_ev = build_evidence(
        source_module="neurobiz",
        evidence_kind="period_metric",
        source_ref="neurobiz.summary.financials",
        period=EvidencePeriod(
            start=res.period.start,
            end_exclusive=res.period.end_exclusive,
            timezone=res.period.timezone,
        ),
        as_of=res.inventory_as_of,
        facts={
            "revenue": fin.revenue,
            "cogs": fin.cogs,
            "gross_profit": fin.gross_profit,
            "gross_margin_pct": fin.gross_margin_pct,
            "operating_expenses": fin.operating_expenses,
            "non_operating_expenses_excluded": fin.non_operating_expenses_excluded,
            "net_profit_pre_tax": fin.net_profit_pre_tax,
            "net_margin_pct": fin.net_margin_pct,
            "cash_in": fin.cash_in,
            "cash_out": fin.cash_out,
            "net_cash_movement": fin.net_cash_movement,
            "receivables_open": fin.receivables_open,
            "receivables_overdue": fin.receivables_overdue,
            "payables_open": fin.payables_open,
            "payables_overdue": fin.payables_overdue,
            "comparison": fin.comparison.model_dump(mode="json"),
        },
        units="INR",
        currency="INR",
        definition_version=res.definition_versions.finance,
        data_status="empty" if is_empty and fin.status == "complete" else fin.status,
        limitations=[res.date_semantics_note, "Synthetic Bluebird Stationers dataset only."],
        navigation_url="/neurobiz",
    )

    inv_ev = build_evidence(
        source_module="neurobiz",
        evidence_kind="point_in_time_snapshot",
        source_ref="neurobiz.summary.inventory",
        as_of=inv.as_of,
        facts={
            "total_skus": inv.total_skus,
            "total_units_on_hand": inv.total_units_on_hand,
            "total_units_on_order": inv.total_units_on_order,
            "known_valuation": inv.known_valuation,
            "complete_valuation": inv.complete_valuation,
            "incomplete_valuation_count": inv.incomplete_valuation_count,
            "incomplete_skus": inv.incomplete_skus,
            "low_stock_count": inv.low_stock_count,
            "stockout_count": inv.stockout_count,
            "dead_stock_count": inv.dead_stock_count,
            "new_item_count": inv.new_item_count,
            "open_purchase_order_value": inv.open_purchase_order_value,
            "cache_in_sync": inv.cache_in_sync,
        },
        units="INR",
        currency="INR",
        definition_version=res.definition_versions.inventory,
        data_status=inv.status,
        limitations=[
            res.date_semantics_note,
            *(
                [inv.incomplete_reason]
                if inv.incomplete_reason
                else []
            ),
        ],
        navigation_url="/neurobiz",
    )
    return [fin_ev, inv_ev]


def retrieve_neurobiz_trends(
    session: Session,
    start_date: date,
    end_date: date,
    as_of: date | None = None,
) -> EvidenceItem:
    res = kpi_engine.get_neurobiz_trends(session, start_date, end_date, as_of=as_of)
    has_rows = len(res.monthly) > 0 and any(
        Decimal(pt.revenue) != Decimal("0") or Decimal(pt.operating_expenses) != Decimal("0")
        for pt in res.monthly
    )
    return build_evidence(
        source_module="neurobiz",
        evidence_kind="period_metric",
        source_ref="neurobiz.trends",
        period=EvidencePeriod(
            start=res.period.start,
            end_exclusive=res.period.end_exclusive,
            timezone=res.period.timezone,
        ),
        as_of=res.as_of,
        facts={
            "totals": res.totals,
            "months_count": len(res.monthly),
            "monthly": [pt.model_dump(mode="json") for pt in res.monthly],
        },
        units="INR",
        currency="INR",
        definition_version=res.definition_version,
        data_status="complete" if has_rows else "empty",
        limitations=["Monthly trend delegated identically to ProfitPilot cash-flow service."],
        navigation_url="/neurobiz",
    )


def retrieve_top_products(
    session: Session,
    start_date: date,
    end_date: date,
    limit: int = 5,
) -> EvidenceItem:
    capped = max(1, min(limit, 13))
    res = kpi_engine.get_top_products(session, start_date, end_date, limit=capped)
    return build_evidence(
        source_module="neurobiz",
        evidence_kind="period_metric",
        source_ref="neurobiz.top_products",
        period=EvidencePeriod(
            start=res.period.start,
            end_exclusive=res.period.end_exclusive,
            timezone=res.period.timezone,
        ),
        facts={
            "total_period_revenue": res.total_period_revenue,
            "limit": capped,
            "items": [it.model_dump(mode="json") for it in res.items],
        },
        units="INR",
        currency="INR",
        definition_version=res.definition_version,
        data_status="complete" if res.items else "empty",
        limitations=["Net billed sales revenue (completed minus refunds, cancelled excluded)."],
        navigation_url="/neurobiz",
    )
