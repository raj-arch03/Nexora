"""Reproducible forecasting & rolling-origin backtesting engine (`P09`).

Models implemented:
1. `seasonal_naive` (`v1.0.0`): same calendar month 12 months earlier (`y[t - 12]`).
   Produces point forecasts only (no parametric prediction interval -> coverage = null).
2. `statsmodels_ets` (`v1.0.0`): `statsmodels.tsa.exponential_smoothing.ets.ETSModel`.
   - When history < 24 months (e.g., 22 months in Bluebird v1): uses non-seasonal damped
     additive trend (`error='add', trend='add', damped_trend=True, seasonal=None`) per
     `docs/ML_STRATEGY.md` M-02 — annual seasonality is NOT assumed reliably learnable.
   - When history >= 24 months: enables additive annual seasonality (`seasonal_periods=12`).
   - Returns genuine 80% prediction intervals (`alpha=0.20`), floored at 0.0.

Evaluation: strictly chronological rolling-origin expanding window (`min_train = 12`,
`h = 1`) so both models are scored on identical held-out observations with zero leakage.
"""

from __future__ import annotations

import math
import uuid
import warnings
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session
from statsmodels.tsa.exponential_smoothing.ets import ETSModel

from app.core.exceptions import NotFoundError, ValidationFailedError
from app.intelligence.forecast_data import (
    PreparedMonthlySeries,
    build_monthly_demand_series,
    build_monthly_revenue_series,
)
from app.models.business import ForecastRecord
from app.repositories import finance as finance_repo
from app.repositories import forecasts as repo
from app.schemas.forecasts import (
    BacktestFold,
    EvaluationMetrics,
    ForecastComparisonResponse,
    ForecastMetricsResponse,
    ForecastMetricsRow,
    ForecastPoint,
    ForecastRunDetailResponse,
    ForecastRunListResponse,
    ForecastRunSummary,
    ForecastSummaryResponse,
    ForecastTargetOption,
    HistoricalPoint,
    ModelComparisonRow,
    ModelForecastDetail,
    SeriesForecastResponse,
)
from app.services.finance import FIN_DEFS_VERSION
from app.services.finance_reporting import get_reference_date, resolve_workspace
from app.services.inventory import INV_DEFS_VERSION

SEASONAL_PERIOD = 12
MIN_TRAIN_MONTHS = 12
SEASONAL_MIN_MONTHS = 24
MIN_NONZERO_MONTHS = 3
MODEL_VERSION = "1.0.0"
DATASET_VERSION = "bluebird-v1.0.0"
INTERVAL_ALPHA = 0.20  # 80% prediction interval

TWO_DP = Decimal("0.01")
THREE_DP = Decimal("0.001")


def _fmt_val(val: float | None, unit: str) -> str | None:
    if val is None or not math.isfinite(val):
        return None
    dec = Decimal(str(round(val, 4)))
    if unit == "INR":
        return str(dec.quantize(TWO_DP, rounding=ROUND_HALF_UP))
    return str(dec.quantize(THREE_DP, rounding=ROUND_HALF_UP))


def _fmt_pct(val: float | None) -> str | None:
    if val is None or not math.isfinite(val):
        return None
    return str(Decimal(str(round(val, 2))).quantize(TWO_DP, rounding=ROUND_HALF_UP))


def _next_periods(last_period: str, horizon: int) -> list[str]:
    p = pd.Period(last_period, freq="M")
    return [str(p + step) for step in range(1, horizon + 1)]


def _forecast_seasonal_naive(
    values: list[float], horizon: int
) -> tuple[list[float], dict[str, Any]]:
    n = len(values)
    preds = [float(values[n - SEASONAL_PERIOD + (h % SEASONAL_PERIOD)]) for h in range(horizon)]
    return preds, {"seasonal_period": SEASONAL_PERIOD, "rule": "y_hat[t] = y[t-12]"}


def _fit_ets_and_predict(
    values: list[float], horizon: int
) -> tuple[list[float], list[float], list[float], dict[str, Any]]:
    """Fit Statsmodels ETSModel and return (point, lower_80, upper_80, params)."""
    arr = pd.Series(np.asarray(values, dtype=float), dtype="float64")
    use_seasonal = len(values) >= SEASONAL_MIN_MONTHS

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            model = ETSModel(
                arr,
                error="add",
                trend="add",
                damped_trend=True,
                seasonal="add" if use_seasonal else None,
                seasonal_periods=SEASONAL_PERIOD if use_seasonal else None,
            )
            fit = model.fit(disp=False)
            spec_used = {
                "error": "add",
                "trend": "add",
                "damped_trend": True,
                "seasonal": "add" if use_seasonal else None,
                "seasonal_periods": SEASONAL_PERIOD if use_seasonal else None,
                "alpha": round(float(fit.smoothing_level), 4),
                "aic": round(float(fit.aic), 2) if math.isfinite(float(fit.aic)) else None,
                "interval_level": "80%",
                "fallback_used": False,
            }
        except Exception:
            # Deterministic fallback to simple exponential smoothing if trend fit fails.
            model = ETSModel(arr, error="add", trend=None, seasonal=None)
            fit = model.fit(disp=False)
            spec_used = {
                "error": "add",
                "trend": None,
                "damped_trend": False,
                "seasonal": None,
                "seasonal_periods": None,
                "alpha": round(float(fit.smoothing_level), 4),
                "aic": round(float(fit.aic), 2) if math.isfinite(float(fit.aic)) else None,
                "interval_level": "80%",
                "fallback_used": True,
            }

        pred = fit.get_prediction(start=len(arr), end=len(arr) + horizon - 1)
        frame = pred.summary_frame(alpha=INTERVAL_ALPHA)

    pts: list[float] = []
    lows: list[float] = []
    highs: list[float] = []
    for i in range(horizon):
        mean_val = max(0.0, float(frame["mean"].iloc[i]))
        lo_val = max(0.0, float(frame["pi_lower"].iloc[i]))
        hi_val = max(mean_val, float(frame["pi_upper"].iloc[i]))
        lo_val = min(lo_val, mean_val)
        pts.append(mean_val)
        lows.append(lo_val)
        highs.append(hi_val)
    return pts, lows, highs, spec_used


def evaluate_rolling_origin(
    periods: list[str],
    values: list[float],
    method: str,
    unit: str,
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """Run expanding-window rolling-origin backtesting (`min_train = 12`, `h = 1`)."""
    n = len(values)
    if n <= MIN_TRAIN_MONTHS:
        return [], {
            "mae": None,
            "rmse": None,
            "wape_pct": None,
            "interval_coverage_pct": None,
            "eligible_folds": 0,
            "denominator_sum": None,
        }, {"folds": 0, "start": None, "end_inclusive": None}

    folds: list[dict[str, Any]] = []
    abs_errors: list[float] = []
    sq_errors: list[float] = []
    abs_actuals: list[float] = []
    in_interval_flags: list[bool] = []

    for cutoff in range(MIN_TRAIN_MONTHS, n):
        train_vals = values[:cutoff]
        actual = float(values[cutoff])
        target_period = periods[cutoff]

        if method == "seasonal_naive":
            pred_list, _ = _forecast_seasonal_naive(train_vals, 1)
            pred_val = pred_list[0]
            lo_val: float | None = None
            hi_val: float | None = None
            in_iv: bool | None = None
        else:
            pred_list, lo_list, hi_list, _ = _fit_ets_and_predict(train_vals, 1)
            pred_val = pred_list[0]
            lo_val = lo_list[0]
            hi_val = hi_list[0]
            in_iv = lo_val <= actual <= hi_val
            in_interval_flags.append(in_iv)

        err = actual - pred_val
        abs_errors.append(abs(err))
        sq_errors.append(err * err)
        abs_actuals.append(abs(actual))
        folds.append(
            {
                "period": target_period,
                "actual": _fmt_val(actual, unit),
                "predicted": _fmt_val(pred_val, unit),
                "error": _fmt_val(err, unit),
                "lower": _fmt_val(lo_val, unit),
                "upper": _fmt_val(hi_val, unit),
                "in_interval": in_iv,
            }
        )

    denom = sum(abs_actuals)
    mae = sum(abs_errors) / len(abs_errors)
    rmse = math.sqrt(sum(sq_errors) / len(sq_errors))
    wape_pct: float | None = (sum(abs_errors) / denom) * 100.0 if denom > 0 else None
    coverage_pct: float | None = (
        (sum(1 for flag in in_interval_flags if flag) / len(in_interval_flags)) * 100.0
        if in_interval_flags
        else None
    )

    metrics = {
        "mae": _fmt_val(mae, unit),
        "rmse": _fmt_val(rmse, unit),
        "wape_pct": _fmt_pct(wape_pct),
        "interval_coverage_pct": _fmt_pct(coverage_pct),
        "eligible_folds": len(folds),
        "denominator_sum": _fmt_val(denom, unit),
    }
    eval_period = {
        "start": periods[MIN_TRAIN_MONTHS],
        "end_inclusive": periods[n - 1],
        "folds": len(folds),
        "horizon_step": 1,
        "min_train_months": MIN_TRAIN_MONTHS,
    }
    return folds, metrics, eval_period


def _build_limitations(series: PreparedMonthlySeries, method: str) -> list[str]:
    notes: list[str] = []
    if series.observation_count < MIN_TRAIN_MONTHS:
        notes.append(
            f"Only {series.observation_count} month(s) available (minimum {MIN_TRAIN_MONTHS} "
            "months required for seasonal naive and rolling-origin evaluation)."
        )
    elif series.observation_count < SEASONAL_MIN_MONTHS:
        notes.append(
            f"{series.observation_count} months available (< 24 months): annual seasonality "
            "cannot be reliably learned. Statsmodels ETS uses non-seasonal damped trend."
        )
    if series.nonzero_count < MIN_NONZERO_MONTHS:
        notes.append(
            f"Sparse or zero demand ({series.nonzero_count} non-zero month(s)); "
            "model fitting suppressed to avoid fabricated forecasts."
        )
    if series.zero_months_count > 0 and series.nonzero_count >= MIN_NONZERO_MONTHS:
        notes.append(
            f"Contains {series.zero_months_count} genuine zero-sales month(s) inside active range."
        )
    if "2026-10" in series.periods:
        notes.append(
            "Synthetic dataset caveat: October 2026 intentionally contains concise "
            "worked-example orders (lower than prior months), which widens backtest error."
        )
    if method == "seasonal_naive":
        notes.append(
            "Seasonal naive provides point forecasts only (no parametric prediction interval)."
        )
    else:
        notes.append(
            "80% prediction intervals are model-based approximations on synthetic data; "
            "treat outputs as decision support, not guarantees."
        )
    return notes


def _build_records_for_series(
    org_id: uuid.UUID,
    run_id: uuid.UUID,
    series: PreparedMonthlySeries,
    horizon: int,
    now_utc: datetime,
) -> list[ForecastRecord]:
    hist_json = [
        {
            "period": p,
            "value": _fmt_val(v, series.unit),
            "is_zero_sales_month": z,
        }
        for p, v, z in zip(series.periods, series.values, series.is_zero_sales_flags, strict=True)
    ]
    is_sufficient = (
        series.observation_count >= MIN_TRAIN_MONTHS and series.nonzero_count >= MIN_NONZERO_MONTHS
    )
    train_period = {
        "start": series.periods[0] if series.periods else None,
        "end_inclusive": series.periods[-1] if series.periods else None,
        "observations": series.observation_count,
    }
    dq = {
        "nonzero_months": series.nonzero_count,
        "zero_months_count": series.zero_months_count,
        "missing_months_detected": series.missing_months_detected,
        "duplicate_rows_detected": series.duplicate_rows_detected,
    }

    records: list[ForecastRecord] = []
    for method in ("seasonal_naive", "statsmodels_ets"):
        limitations = _build_limitations(series, method)
        if not is_sufficient:
            records.append(
                ForecastRecord(
                    id=uuid.uuid4(),
                    run_id=run_id,
                    organisation_id=org_id,
                    target_metric=series.target_metric,
                    product_id=series.product_id,
                    method=method,
                    model_version=MODEL_VERSION,
                    dataset_version=DATASET_VERSION,
                    horizon=horizon,
                    data_from=series.data_from,
                    data_through=series.data_through,
                    observation_count=series.observation_count,
                    status="insufficient_data",
                    historical_points=hist_json,
                    points=[],
                    training_period=train_period,
                    evaluation_period={"folds": 0, "start": None, "end_inclusive": None},
                    parameters={},
                    metrics={
                        "mae": None,
                        "rmse": None,
                        "wape_pct": None,
                        "interval_coverage_pct": None,
                        "eligible_folds": 0,
                        "denominator_sum": None,
                    },
                    assumptions={"data_quality": dq, "unit": series.unit, "label": series.label},
                    validation={"folds": []},
                    limitations=limitations,
                    generated_at=now_utc,
                )
            )
            continue

        folds, metrics, eval_period = evaluate_rolling_origin(
            series.periods, series.values, method, series.unit
        )
        future_labels = _next_periods(series.periods[-1], horizon)
        if method == "seasonal_naive":
            pts, params = _forecast_seasonal_naive(series.values, horizon)
            points_json = [
                {
                    "period": lbl,
                    "point": _fmt_val(p, series.unit),
                    "lower": None,
                    "upper": None,
                }
                for lbl, p in zip(future_labels, pts, strict=True)
            ]
        else:
            pts, lows, highs, params = _fit_ets_and_predict(series.values, horizon)
            points_json = [
                {
                    "period": lbl,
                    "point": _fmt_val(p, series.unit),
                    "lower": _fmt_val(lo, series.unit),
                    "upper": _fmt_val(hi, series.unit),
                }
                for lbl, p, lo, hi in zip(future_labels, pts, lows, highs, strict=True)
            ]

        records.append(
            ForecastRecord(
                id=uuid.uuid4(),
                run_id=run_id,
                organisation_id=org_id,
                target_metric=series.target_metric,
                product_id=series.product_id,
                method=method,
                model_version=MODEL_VERSION,
                dataset_version=DATASET_VERSION,
                horizon=horizon,
                data_from=series.data_from,
                data_through=series.data_through,
                observation_count=series.observation_count,
                status="ok",
                historical_points=hist_json,
                points=points_json,
                training_period=train_period,
                evaluation_period=eval_period,
                parameters=params,
                metrics=metrics,
                assumptions={
                    "data_quality": dq,
                    "unit": series.unit,
                    "label": series.label,
                    "definition_version": (
                        FIN_DEFS_VERSION if series.target_metric == "revenue" else INV_DEFS_VERSION
                    ),
                },
                validation={"folds": folds},
                limitations=limitations,
                generated_at=now_utc,
            )
        )
    return records


def run_and_persist_forecasts(
    session: Session,
    horizon: int = 6,
    as_of: date | None = None,
) -> ForecastRunDetailResponse:
    """Execute reproducible forecast + backtest run across revenue and all products."""
    if horizon < 1 or horizon > 12:
        raise ValidationFailedError(
            "Invalid horizon: must be between 1 and 12 months.",
            details={"horizon": horizon},
        )
    org = resolve_workspace(session)
    effective_as_of = as_of or get_reference_date()
    run_id = uuid.uuid4()
    now_utc = datetime.now(UTC)

    all_records: list[ForecastRecord] = []
    rev_series = build_monthly_revenue_series(session, org.id, effective_as_of)
    all_records.extend(_build_records_for_series(org.id, run_id, rev_series, horizon, now_utc))

    products = repo.get_all_products(session, org.id)
    earliest = repo.get_earliest_business_date(session, org.id)
    demand_lookup: dict[tuple[uuid.UUID, int, int], Decimal] = {}
    if earliest is not None:
        end_excl = date.fromordinal(effective_as_of.toordinal() + 1)
        rows = repo.get_monthly_demand_rows(
            session, org.id, date(earliest.year, earliest.month, 1), end_excl
        )
        demand_lookup = {(pid, yr, mo): qty for pid, _sku, yr, mo, qty in rows}

    for prod in products:
        dem_series = build_monthly_demand_series(
            session, org.id, prod, effective_as_of, demand_lookup=demand_lookup
        )
        all_records.extend(_build_records_for_series(org.id, run_id, dem_series, horizon, now_utc))

    repo.insert_forecast_records(session, all_records)
    session.commit()
    return get_run_detail(session, run_id)


def _method_label(method: str) -> str:
    if method == "seasonal_naive":
        return "Seasonal Naive Baseline (m=12)"
    return "Statsmodels ETS (Exponential Smoothing)"


def _resolve_run_id(session: Session, org_id: uuid.UUID, run_id: uuid.UUID | None) -> uuid.UUID:
    rid = run_id or repo.get_latest_run_id(session, org_id)
    if rid is None:
        raise NotFoundError(
            "No forecast runs recorded yet. Call POST /api/v1/forecasts/run first.",
            details={},
        )
    return rid


def _winner_by_mae(models: list[ForecastRecord]) -> str | None:
    scored: list[tuple[Decimal, str]] = []
    for rec in models:
        mae = rec.metrics.get("mae")
        if rec.status == "ok" and mae is not None:
            scored.append((Decimal(str(mae)), rec.method))
    if not scored:
        return None
    scored.sort(key=lambda pair: (pair[0], pair[1]))
    return scored[0][1]


def get_forecast_summary(
    session: Session, run_id: uuid.UUID | None = None
) -> ForecastSummaryResponse:
    org = resolve_workspace(session)
    ref_date = get_reference_date()
    db_today = finance_repo.get_db_current_date(session)
    runs_raw = repo.list_run_ids(session, org.id)
    runs = [
        ForecastRunSummary(
            run_id=str(rid),
            generated_at=gen_at,
            record_count=cnt,
            data_through=d_thru,
            dataset_version=ds_ver,
            horizon=hor,
        )
        for rid, gen_at, cnt, d_thru, ds_ver, hor in runs_raw
    ]
    if not runs:
        return ForecastSummaryResponse(
            has_runs=False,
            reference_date=ref_date,
            system_current_date=db_today,
            dataset_version=DATASET_VERSION,
            runs=[],
        )

    target_run = run_id or uuid.UUID(runs[0].run_id)
    rows = repo.get_records_for_run(session, org.id, target_run)
    if not rows:
        raise NotFoundError("Forecast run not found.", details={"run_id": str(target_run)})

    grouped: dict[tuple[str, str | None], list[tuple[ForecastRecord, str | None, str | None]]] = {}
    for rec, sku, pname in rows:
        grouped.setdefault((rec.target_metric, sku), []).append((rec, sku, pname))

    targets: list[ForecastTargetOption] = []
    for (t_metric, sku), grp in grouped.items():
        first = grp[0][0]
        label = str(first.assumptions.get("label", sku or "Total Monthly Revenue"))
        unit_str = "INR" if t_metric == "revenue" else "units"
        status_str = "ok" if any(r.status == "ok" for r, _, _ in grp) else "insufficient_data"
        targets.append(
            ForecastTargetOption(
                target_metric="revenue" if t_metric == "revenue" else "demand",
                sku=sku,
                label=label,
                unit="INR" if unit_str == "INR" else "units",
                status="ok" if status_str == "ok" else "insufficient_data",
                observation_count=first.observation_count,
                winner_by_mae=_winner_by_mae([r for r, _, _ in grp]),
            )
        )

    targets.sort(key=lambda t: (0 if t.target_metric == "revenue" else 1, t.sku or ""))
    sample = rows[0][0]
    return ForecastSummaryResponse(
        has_runs=True,
        run_id=str(target_run),
        generated_at=sample.generated_at,
        data_through=sample.data_through,
        reference_date=ref_date,
        system_current_date=db_today,
        dataset_version=sample.dataset_version,
        targets=targets,
        runs=runs,
    )


def _format_series_response(
    records: list[ForecastRecord],
    sku: str | None,
    horizon: int,
    ref_date: date,
    db_today: date,
) -> SeriesForecastResponse:
    if horizon < 1 or horizon > 12:
        raise ValidationFailedError(
            "Invalid horizon: must be between 1 and 12 months.",
            details={"horizon": horizon},
        )
    first = records[0]
    if horizon > first.horizon:
        raise ValidationFailedError(
            f"Requested horizon ({horizon}) exceeds persisted run horizon ({first.horizon}). "
            "Trigger POST /api/v1/forecasts/run with a larger horizon.",
            details={"requested": horizon, "available": first.horizon},
        )

    models: list[ModelForecastDetail] = []
    for rec in sorted(records, key=lambda r: (0 if r.method == "seasonal_naive" else 1)):
        models.append(
            ModelForecastDetail(
                method=rec.method,
                label=_method_label(rec.method),
                model_version=rec.model_version,
                status="ok" if rec.status == "ok" else "insufficient_data",
                training_period=rec.training_period,
                evaluation_period=rec.evaluation_period,
                parameters=rec.parameters,
                metrics=EvaluationMetrics(**rec.metrics),
                points=[ForecastPoint(**p) for p in rec.points[:horizon]],
                folds=[BacktestFold(**f) for f in rec.validation.get("folds", [])],
                limitations=rec.limitations,
            )
        )

    status_val = "ok" if any(m.status == "ok" for m in models) else "insufficient_data"
    combined_lims = list(dict.fromkeys(lim for m in models for lim in m.limitations))
    unit_val = "INR" if first.target_metric == "revenue" else "units"

    return SeriesForecastResponse(
        run_id=str(first.run_id),
        generated_at=first.generated_at,
        target_metric="revenue" if first.target_metric == "revenue" else "demand",
        sku=sku,
        label=str(first.assumptions.get("label", sku or "Total Monthly Revenue")),
        unit="INR" if unit_val == "INR" else "units",
        horizon=horizon,
        data_from=first.data_from,
        data_through=first.data_through,
        reference_date=ref_date,
        system_current_date=db_today,
        dataset_version=first.dataset_version,
        definition_version=str(
            first.assumptions.get(
                "definition_version",
                FIN_DEFS_VERSION if first.target_metric == "revenue" else INV_DEFS_VERSION,
            )
        ),
        observation_count=first.observation_count,
        status="ok" if status_val == "ok" else "insufficient_data",
        data_quality=first.assumptions.get("data_quality", {}),
        historical_points=[HistoricalPoint(**p) for p in first.historical_points],
        models=models,
        limitations=combined_lims,
    )


def get_revenue_forecast(
    session: Session, horizon: int = 6, run_id: uuid.UUID | None = None
) -> SeriesForecastResponse:
    org = resolve_workspace(session)
    rid = _resolve_run_id(session, org.id, run_id)
    rows = [
        rec
        for rec, sku, _ in repo.get_records_for_run(session, org.id, rid)
        if rec.target_metric == "revenue" and sku is None
    ]
    if not rows:
        raise NotFoundError("Revenue forecast not found in run.", details={"run_id": str(rid)})
    return _format_series_response(
        rows, None, horizon, get_reference_date(), finance_repo.get_db_current_date(session)
    )


def get_demand_forecast(
    session: Session, sku: str, horizon: int = 6, run_id: uuid.UUID | None = None
) -> SeriesForecastResponse:
    org = resolve_workspace(session)
    prod = repo.get_product_by_sku(session, org.id, sku)
    if prod is None:
        raise NotFoundError("Product SKU not found.", details={"sku": sku})
    rid = _resolve_run_id(session, org.id, run_id)
    rows = [
        rec
        for rec, row_sku, _ in repo.get_records_for_run(session, org.id, rid)
        if rec.target_metric == "demand" and row_sku == prod.sku
    ]
    if not rows:
        raise NotFoundError(
            "Demand forecast not found for SKU in this run.",
            details={"sku": prod.sku, "run_id": str(rid)},
        )
    return _format_series_response(
        rows, prod.sku, horizon, get_reference_date(), finance_repo.get_db_current_date(session)
    )


def get_model_comparison(
    session: Session,
    run_id: uuid.UUID | None = None,
    target: str | None = None,
    sku: str | None = None,
) -> ForecastComparisonResponse:
    org = resolve_workspace(session)
    rid = _resolve_run_id(session, org.id, run_id)
    raw = repo.get_records_for_run(session, org.id, rid)
    grouped: dict[tuple[str, str | None], list[ForecastRecord]] = {}
    for rec, row_sku, _ in raw:
        if target and rec.target_metric != target:
            continue
        if sku and (row_sku or "").upper() != sku.upper():
            continue
        grouped.setdefault((rec.target_metric, row_sku), []).append(rec)

    rows: list[ModelComparisonRow] = []
    for (t_metric, row_sku), recs in grouped.items():
        by_method = {r.method: r for r in recs}
        base = by_method.get("seasonal_naive")
        stat = by_method.get("statsmodels_ets")
        first = recs[0]
        label = str(first.assumptions.get("label", row_sku or "Total Monthly Revenue"))
        status_val = "ok" if any(r.status == "ok" for r in recs) else "insufficient_data"
        winner = _winner_by_mae(recs)
        note = (
            "Insufficient observations or sparse demand — no accuracy computed."
            if status_val == "insufficient_data"
            else (
                "Both models scored on identical expanding-window rolling-origin folds."
                + (" (non-seasonal ETS: <24m history)" if first.observation_count < 24 else "")
            )
        )
        rows.append(
            ModelComparisonRow(
                target_metric="revenue" if t_metric == "revenue" else "demand",
                sku=row_sku,
                label=label,
                unit="INR" if t_metric == "revenue" else "units",
                observation_count=first.observation_count,
                status="ok" if status_val == "ok" else "insufficient_data",
                baseline_method="seasonal_naive",
                baseline_mae=base.metrics.get("mae") if base else None,
                baseline_rmse=base.metrics.get("rmse") if base else None,
                baseline_wape_pct=base.metrics.get("wape_pct") if base else None,
                statistical_method="statsmodels_ets",
                statistical_mae=stat.metrics.get("mae") if stat else None,
                statistical_rmse=stat.metrics.get("rmse") if stat else None,
                statistical_wape_pct=stat.metrics.get("wape_pct") if stat else None,
                statistical_coverage_pct=(
                    stat.metrics.get("interval_coverage_pct") if stat else None
                ),
                eligible_folds=(
                    int(metric_src.metrics.get("eligible_folds", 0))
                    if (metric_src := (stat or base)) is not None
                    else 0
                ),
                winner_by_mae=winner,
                note=note,
            )
        )

    rows.sort(key=lambda r: (0 if r.target_metric == "revenue" else 1, r.sku or ""))
    sample = raw[0][0]
    return ForecastComparisonResponse(
        run_id=str(rid),
        generated_at=sample.generated_at,
        data_through=sample.data_through,
        reference_date=get_reference_date(),
        system_current_date=finance_repo.get_db_current_date(session),
        dataset_version=sample.dataset_version,
        rows=rows,
    )


def get_backtest_metrics(
    session: Session, run_id: uuid.UUID | None = None
) -> ForecastMetricsResponse:
    org = resolve_workspace(session)
    rid = _resolve_run_id(session, org.id, run_id)
    raw = repo.get_records_for_run(session, org.id, rid)
    rows = [
        ForecastMetricsRow(
            target_metric="revenue" if rec.target_metric == "revenue" else "demand",
            sku=sku,
            label=str(rec.assumptions.get("label", sku or "Total Monthly Revenue")),
            method=rec.method,
            model_version=rec.model_version,
            status="ok" if rec.status == "ok" else "insufficient_data",
            observation_count=rec.observation_count,
            training_period=rec.training_period,
            evaluation_period=rec.evaluation_period,
            metrics=EvaluationMetrics(**rec.metrics),
            limitations=rec.limitations,
        )
        for rec, sku, _ in raw
    ]
    sample = raw[0][0]
    return ForecastMetricsResponse(
        run_id=str(rid),
        generated_at=sample.generated_at,
        data_through=sample.data_through,
        dataset_version=sample.dataset_version,
        rows=rows,
    )


def list_runs(session: Session) -> ForecastRunListResponse:
    org = resolve_workspace(session)
    runs = [
        ForecastRunSummary(
            run_id=str(rid),
            generated_at=gen_at,
            record_count=cnt,
            data_through=d_thru,
            dataset_version=ds_ver,
            horizon=hor,
        )
        for rid, gen_at, cnt, d_thru, ds_ver, hor in repo.list_run_ids(session, org.id)
    ]
    return ForecastRunListResponse(runs=runs)


def get_run_detail(session: Session, run_id: uuid.UUID) -> ForecastRunDetailResponse:
    summary = get_forecast_summary(session, run_id=run_id)
    metrics = get_backtest_metrics(session, run_id=run_id)
    matched = next((r for r in summary.runs if r.run_id == str(run_id)), None)
    if matched is None:
        raise NotFoundError("Forecast run not found.", details={"run_id": str(run_id)})
    return ForecastRunDetailResponse(
        run_id=matched.run_id,
        generated_at=matched.generated_at,
        data_through=matched.data_through,
        dataset_version=matched.dataset_version,
        horizon=matched.horizon,
        record_count=matched.record_count,
        targets=summary.targets,
        metrics=metrics.rows,
    )
