/**
 * Shared TypeScript types matching backend `/api/v1/forecasts/*` Pydantic schemas (`P09`).
 *
 * Unavailable metrics (e.g. WAPE when denominator is 0, seasonal naive interval coverage,
 * or insufficient-data series) are typed honestly as `string | null`.
 */

export type ForecastStatus = "ok" | "insufficient_data";

export interface HistoricalPoint {
  period: string;
  value: string;
  is_zero_sales_month: boolean;
}

export interface ForecastPoint {
  period: string;
  point: string;
  lower: string | null;
  upper: string | null;
}

export interface BacktestFold {
  period: string;
  actual: string;
  predicted: string;
  error: string;
  lower: string | null;
  upper: string | null;
  in_interval: boolean | null;
}

export interface EvaluationMetrics {
  mae: string | null;
  rmse: string | null;
  wape_pct: string | null;
  interval_coverage_pct: string | null;
  eligible_folds: number;
  denominator_sum: string | null;
}

export interface ModelForecastDetail {
  method: string;
  label: string;
  model_version: string;
  status: ForecastStatus;
  training_period: Record<string, string | number | null>;
  evaluation_period: Record<string, string | number | null>;
  parameters: Record<string, string | number | boolean | null>;
  metrics: EvaluationMetrics;
  points: ForecastPoint[];
  folds: BacktestFold[];
  limitations: string[];
}

export interface SeriesForecastResponse {
  run_id: string;
  generated_at: string;
  target_metric: "revenue" | "demand";
  sku: string | null;
  label: string;
  unit: "INR" | "units";
  horizon: number;
  data_from: string | null;
  data_through: string;
  reference_date: string;
  system_current_date: string;
  dataset_version: string;
  definition_version: string;
  observation_count: number;
  status: ForecastStatus;
  data_quality: Record<string, unknown>;
  historical_points: HistoricalPoint[];
  models: ModelForecastDetail[];
  limitations: string[];
  data_source: "postgresql_synthetic";
}

export interface ForecastTargetOption {
  target_metric: "revenue" | "demand";
  sku: string | null;
  label: string;
  unit: "INR" | "units";
  status: ForecastStatus;
  observation_count: number;
  winner_by_mae: string | null;
}

export interface ForecastRunSummary {
  run_id: string;
  generated_at: string;
  record_count: number;
  data_through: string;
  dataset_version: string;
  horizon: number;
}

export interface ForecastSummaryResponse {
  has_runs: boolean;
  run_id: string | null;
  generated_at: string | null;
  data_through: string | null;
  reference_date: string;
  system_current_date: string;
  dataset_version: string;
  targets: ForecastTargetOption[];
  runs: ForecastRunSummary[];
  data_source: "postgresql_synthetic";
}

export interface ModelComparisonRow {
  target_metric: "revenue" | "demand";
  sku: string | null;
  label: string;
  unit: "INR" | "units";
  observation_count: number;
  status: ForecastStatus;
  baseline_method: string;
  baseline_mae: string | null;
  baseline_rmse: string | null;
  baseline_wape_pct: string | null;
  statistical_method: string;
  statistical_mae: string | null;
  statistical_rmse: string | null;
  statistical_wape_pct: string | null;
  statistical_coverage_pct: string | null;
  eligible_folds: number;
  winner_by_mae: string | null;
  note: string;
}

export interface ForecastComparisonResponse {
  run_id: string;
  generated_at: string;
  data_through: string;
  reference_date: string;
  system_current_date: string;
  dataset_version: string;
  rows: ModelComparisonRow[];
}

export interface ForecastRunDetailResponse {
  run_id: string;
  generated_at: string;
  data_through: string;
  dataset_version: string;
  horizon: number;
  record_count: number;
  targets: ForecastTargetOption[];
}
