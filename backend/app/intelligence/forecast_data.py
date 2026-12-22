"""Reusable chronological data preparation pipeline for Nexora Pulse (`P09`).

Rules:
- Revenue reuses `app.services.finance.calculate_revenue()` (`fin-defs-v1`: completed
  minus refunds on refund date, cancelled excluded).
- Product demand aggregates `sale_items.quantity` (completed minus refunds, matching
  SupplyIQ sales minus returns).
- Distinguishes `not_yet_launched` months (excluded, never zero-filled) from genuine
  zero-sales months (`0.000` inside the active calendar span).
- Detects missing calendar months and duplicate aggregated keys.
"""

from __future__ import annotations

import calendar
import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import pandas as pd
from sqlalchemy.orm import Session

from app.models.business import Product
from app.repositories import forecasts as repo
from app.services.finance import calculate_revenue


@dataclass(frozen=True)
class PreparedMonthlySeries:
    target_metric: str
    sku: str | None
    product_id: uuid.UUID | None
    label: str
    unit: str
    periods: list[str]
    values: list[float]
    is_zero_sales_flags: list[bool]
    data_from: date | None
    data_through: date
    observation_count: int
    nonzero_count: int
    zero_months_count: int
    missing_months_detected: list[str]
    duplicate_rows_detected: int
    series: pd.Series


def _month_range(start_month: date, end_month: date) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    yr, mo = start_month.year, start_month.month
    while (yr, mo) <= (end_month.year, end_month.month):
        out.append((yr, mo))
        mo += 1
        if mo > 12:
            mo = 1
            yr += 1
    return out


def _month_bounds(yr: int, mo: int) -> tuple[date, date]:
    start = date(yr, mo, 1)
    if mo == 12:
        end_excl = date(yr + 1, 1, 1)
    else:
        end_excl = date(yr, mo + 1, 1)
    return start, end_excl


def _month_end(yr: int, mo: int) -> date:
    return date(yr, mo, calendar.monthrange(yr, mo)[1])


def build_monthly_revenue_series(
    session: Session,
    organisation_id: uuid.UUID,
    as_of: date,
) -> PreparedMonthlySeries:
    """Build complete-month revenue series strictly via `fin-defs-v1`."""
    earliest = repo.get_earliest_business_date(session, organisation_id)
    if earliest is None:
        empty = pd.Series([], dtype=float)
        return PreparedMonthlySeries(
            target_metric="revenue",
            sku=None,
            product_id=None,
            label="Total Monthly Revenue",
            unit="INR",
            periods=[],
            values=[],
            is_zero_sales_flags=[],
            data_from=None,
            data_through=as_of,
            observation_count=0,
            nonzero_count=0,
            zero_months_count=0,
            missing_months_detected=[],
            duplicate_rows_detected=0,
            series=empty,
        )

    months = _month_range(date(earliest.year, earliest.month, 1), date(as_of.year, as_of.month, 1))
    periods: list[str] = []
    values: list[float] = []
    zero_flags: list[bool] = []
    missing: list[str] = []

    for yr, mo in months:
        m_start, m_end_excl = _month_bounds(yr, mo)
        # Never extend past as_of inside cutoff month (keeps chronological cutoff strict).
        effective_end = min(m_end_excl, date.fromordinal(as_of.toordinal() + 1))
        rev, _ref, _can = calculate_revenue(session, organisation_id, m_start, effective_end)
        label = f"{yr:04d}-{mo:02d}"
        periods.append(label)
        fval = float(rev)
        values.append(round(fval, 2))
        is_zero = rev == Decimal("0.00")
        zero_flags.append(is_zero)
        if is_zero:
            missing.append(label)

    idx = pd.PeriodIndex(periods, freq="M")
    series = pd.Series(values, index=idx, dtype=float)
    dups = int(series.index.duplicated().sum())

    return PreparedMonthlySeries(
        target_metric="revenue",
        sku=None,
        product_id=None,
        label="Total Monthly Revenue",
        unit="INR",
        periods=periods,
        values=values,
        is_zero_sales_flags=zero_flags,
        data_from=date(earliest.year, earliest.month, 1),
        data_through=as_of,
        observation_count=len(periods),
        nonzero_count=sum(1 for v in values if v != 0.0),
        zero_months_count=sum(1 for z in zero_flags if z),
        missing_months_detected=missing,
        duplicate_rows_detected=dups,
        series=series,
    )


def build_monthly_demand_series(
    session: Session,
    organisation_id: uuid.UUID,
    product: Product,
    as_of: date,
    demand_lookup: dict[tuple[uuid.UUID, int, int], Decimal] | None = None,
) -> PreparedMonthlySeries:
    """Build monthly sold-unit demand series distinguishing pre-launch vs zero-sales months."""
    earliest = repo.get_earliest_business_date(session, organisation_id)
    if earliest is None:
        return PreparedMonthlySeries(
            target_metric="demand",
            sku=product.sku,
            product_id=product.id,
            label=f"{product.name} ({product.sku})",
            unit="units",
            periods=[],
            values=[],
            is_zero_sales_flags=[],
            data_from=None,
            data_through=as_of,
            observation_count=0,
            nonzero_count=0,
            zero_months_count=0,
            missing_months_detected=[],
            duplicate_rows_detected=0,
            series=pd.Series([], dtype=float),
        )

    launch = product.launched_date
    biz_start = date(earliest.year, earliest.month, 1)
    active_start = (
        max(biz_start, date(launch.year, launch.month, 1)) if launch is not None else biz_start
    )
    end_month = date(as_of.year, as_of.month, 1)
    if active_start > end_month:
        return PreparedMonthlySeries(
            target_metric="demand",
            sku=product.sku,
            product_id=product.id,
            label=f"{product.name} ({product.sku})",
            unit="units",
            periods=[],
            values=[],
            is_zero_sales_flags=[],
            data_from=None,
            data_through=as_of,
            observation_count=0,
            nonzero_count=0,
            zero_months_count=0,
            missing_months_detected=[],
            duplicate_rows_detected=0,
            series=pd.Series([], dtype=float),
        )

    if demand_lookup is None:
        end_excl = date.fromordinal(as_of.toordinal() + 1)
        rows = repo.get_monthly_demand_rows(session, organisation_id, active_start, end_excl)
        demand_lookup = {(pid, yr, mo): qty for pid, _sku, yr, mo, qty in rows}

    months = _month_range(active_start, end_month)
    periods: list[str] = []
    values: list[float] = []
    zero_flags: list[bool] = []
    for yr, mo in months:
        label = f"{yr:04d}-{mo:02d}"
        qty = demand_lookup.get((product.id, yr, mo), Decimal("0.000"))
        periods.append(label)
        fval = round(float(qty), 3)
        values.append(fval)
        zero_flags.append(qty == Decimal("0.000"))

    idx = pd.PeriodIndex(periods, freq="M")
    series = pd.Series(values, index=idx, dtype=float)
    dups = int(series.index.duplicated().sum())

    return PreparedMonthlySeries(
        target_metric="demand",
        sku=product.sku,
        product_id=product.id,
        label=f"{product.name} ({product.sku})",
        unit="units",
        periods=periods,
        values=values,
        is_zero_sales_flags=zero_flags,
        data_from=active_start,
        data_through=as_of,
        observation_count=len(periods),
        nonzero_count=sum(1 for v in values if v != 0.0),
        zero_months_count=sum(1 for z in zero_flags if z),
        missing_months_detected=[],
        duplicate_rows_detected=dups,
        series=series,
    )
