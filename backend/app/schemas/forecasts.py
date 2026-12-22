"""Pydantic v2 response schemas for Nexora Pulse forecasting endpoints (`P09`).

Every metric is computed from real chronological rolling-origin folds — unavailable
metrics (e.g., WAPE when denominator is 0, interval coverage for seasonal naive,
or insufficient data) are serialized honestly as `null`.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ForecastStatus = Literal["ok", "insufficient_data"]


class HistoricalPoint(BaseModel):
    period: str
    value: str
    is_zero_sales_month: bool = False


class ForecastPoint(BaseModel):
    period: str
    point: str
    lower: str | None = None
    upper: str | None = None


class BacktestFold(BaseModel):
    period: str
    actual: str
    predicted: str
    error: str
    lower: str | None = None
    upper: str | None = None
    in_interval: bool | None = None


class EvaluationMetrics(BaseModel):
    mae: str | None = None
    rmse: str | None = None
    wape_pct: str | None = None
    interval_coverage_pct: str | None = None
    eligible_folds: int = 0
    denominator_sum: str | None = None


class ModelForecastDetail(BaseModel):
    method: str
    label: str
    model_version: str
    status: ForecastStatus
    training_period: dict[str, Any]
    evaluation_period: dict[str, Any]
    parameters: dict[str, Any]
    metrics: EvaluationMetrics
    points: list[ForecastPoint]
    folds: list[BacktestFold]
    limitations: list[str] = Field(default_factory=list)


class SeriesForecastResponse(BaseModel):
    run_id: str
    generated_at: datetime
    target_metric: Literal["revenue", "demand"]
    sku: str | None = None
    label: str
    unit: Literal["INR", "units"]
    horizon: int
    data_from: date | None
    data_through: date
    reference_date: date
    system_current_date: date
    dataset_version: str
    definition_version: str
    observation_count: int
    status: ForecastStatus
    data_quality: dict[str, Any]
    historical_points: list[HistoricalPoint]
    models: list[ModelForecastDetail]
    limitations: list[str] = Field(default_factory=list)
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"


class ForecastTargetOption(BaseModel):
    target_metric: Literal["revenue", "demand"]
    sku: str | None = None
    label: str
    unit: Literal["INR", "units"]
    status: ForecastStatus
    observation_count: int
    winner_by_mae: str | None = None


class ForecastRunSummary(BaseModel):
    run_id: str
    generated_at: datetime
    record_count: int
    data_through: date
    dataset_version: str
    horizon: int


class ForecastSummaryResponse(BaseModel):
    has_runs: bool
    run_id: str | None = None
    generated_at: datetime | None = None
    data_through: date | None = None
    reference_date: date
    system_current_date: date
    dataset_version: str
    targets: list[ForecastTargetOption] = Field(default_factory=list)
    runs: list[ForecastRunSummary] = Field(default_factory=list)
    data_source: Literal["postgresql_synthetic"] = "postgresql_synthetic"


class ModelComparisonRow(BaseModel):
    target_metric: Literal["revenue", "demand"]
    sku: str | None = None
    label: str
    unit: Literal["INR", "units"]
    observation_count: int
    status: ForecastStatus
    baseline_method: str
    baseline_mae: str | None = None
    baseline_rmse: str | None = None
    baseline_wape_pct: str | None = None
    statistical_method: str
    statistical_mae: str | None = None
    statistical_rmse: str | None = None
    statistical_wape_pct: str | None = None
    statistical_coverage_pct: str | None = None
    eligible_folds: int = 0
    winner_by_mae: str | None = None
    note: str


class ForecastComparisonResponse(BaseModel):
    run_id: str
    generated_at: datetime
    data_through: date
    reference_date: date
    system_current_date: date
    dataset_version: str
    rows: list[ModelComparisonRow]


class ForecastMetricsRow(BaseModel):
    target_metric: Literal["revenue", "demand"]
    sku: str | None = None
    label: str
    method: str
    model_version: str
    status: ForecastStatus
    observation_count: int
    training_period: dict[str, Any]
    evaluation_period: dict[str, Any]
    metrics: EvaluationMetrics
    limitations: list[str]


class ForecastMetricsResponse(BaseModel):
    run_id: str
    generated_at: datetime
    data_through: date
    dataset_version: str
    rows: list[ForecastMetricsRow]


class ForecastRunDetailResponse(BaseModel):
    run_id: str
    generated_at: datetime
    data_through: date
    dataset_version: str
    horizon: int
    record_count: int
    targets: list[ForecastTargetOption]
    metrics: list[ForecastMetricsRow]


class ForecastRunListResponse(BaseModel):
    runs: list[ForecastRunSummary]
