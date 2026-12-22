"""Nexora Pulse forecasting API endpoints (`/api/v1/forecasts/*`, P09).

Layer rule: thin routers only — delegate to `app.intelligence.forecasting`.
Serves persisted PostgreSQL forecast runs and rolling-origin evaluation metrics.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.intelligence import forecasting
from app.schemas.forecasts import (
    ForecastComparisonResponse,
    ForecastMetricsResponse,
    ForecastRunDetailResponse,
    ForecastRunListResponse,
    ForecastSummaryResponse,
    SeriesForecastResponse,
)

router = APIRouter(prefix="/forecasts", tags=["forecasts"])

DbSession = Annotated[Session, Depends(get_db)]
RunIdParam = Annotated[
    uuid.UUID | None,
    Query(description="Specific run UUID; defaults to latest."),
]
HorizonParam = Annotated[int, Query(ge=1, le=12, description="Forecast horizon in months (1–12).")]


@router.get("/summary", response_model=ForecastSummaryResponse)
def get_summary(db: DbSession, run_id: RunIdParam = None) -> ForecastSummaryResponse:
    return forecasting.get_forecast_summary(db, run_id=run_id)


@router.get("/revenue", response_model=SeriesForecastResponse)
def get_revenue(
    db: DbSession,
    horizon: HorizonParam = 6,
    run_id: RunIdParam = None,
) -> SeriesForecastResponse:
    return forecasting.get_revenue_forecast(db, horizon=horizon, run_id=run_id)


@router.get("/demand/{sku}", response_model=SeriesForecastResponse)
def get_demand(
    sku: str,
    db: DbSession,
    horizon: HorizonParam = 6,
    run_id: RunIdParam = None,
) -> SeriesForecastResponse:
    return forecasting.get_demand_forecast(db, sku=sku, horizon=horizon, run_id=run_id)


@router.get("/comparison", response_model=ForecastComparisonResponse)
def get_comparison(
    db: DbSession,
    run_id: RunIdParam = None,
    target: Annotated[str | None, Query()] = None,
    sku: Annotated[str | None, Query()] = None,
) -> ForecastComparisonResponse:
    return forecasting.get_model_comparison(db, run_id=run_id, target=target, sku=sku)


@router.get("/metrics", response_model=ForecastMetricsResponse)
def get_metrics(db: DbSession, run_id: RunIdParam = None) -> ForecastMetricsResponse:
    return forecasting.get_backtest_metrics(db, run_id=run_id)


@router.get("/runs", response_model=ForecastRunListResponse)
def list_runs(db: DbSession) -> ForecastRunListResponse:
    return forecasting.list_runs(db)


@router.get("/runs/{run_id}", response_model=ForecastRunDetailResponse)
def get_run(run_id: uuid.UUID, db: DbSession) -> ForecastRunDetailResponse:
    return forecasting.get_run_detail(db, run_id)


@router.post("/run", response_model=ForecastRunDetailResponse)
def trigger_run(
    db: DbSession,
    horizon: HorizonParam = 6,
    as_of: Annotated[
        date | None,
        Query(description="Training cutoff date (default 2026-10-31)."),
    ] = None,
) -> ForecastRunDetailResponse:
    return forecasting.run_and_persist_forecasts(db, horizon=horizon, as_of=as_of)
