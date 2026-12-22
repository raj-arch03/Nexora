"use client";

import * as React from "react";
import { AlertTriangle, Play } from "lucide-react";
import { ForecastBandChart } from "@/components/charts/recharts-widgets";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ChartContainer } from "@/components/ui/chart-container";
import { DataTable } from "@/components/ui/data-table";
import { FilterBar } from "@/components/ui/filter-bar";
import { Select } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { StatCard } from "@/components/ui/stat-card";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { TechnicalDetails } from "@/components/ui/technical-details";
import { formatINR, formatPercent, formatQty, formatShortDate } from "@/lib/format";
import {
  fetchDemandForecast,
  fetchForecastComparison,
  fetchForecastSummary,
  fetchRevenueForecast,
  parseForecastDecimal,
  triggerForecastRun,
} from "@/services/forecast-api";
import type {
  ForecastComparisonResponse,
  ForecastSummaryResponse,
  SeriesForecastResponse,
} from "@/types/forecasts";

function targetKey(targetMetric: "revenue" | "demand", sku: string | null): string {
  return targetMetric === "revenue" ? "revenue" : `demand:${sku ?? ""}`;
}

export function PulseView() {
  const [summary, setSummary] = React.useState<ForecastSummaryResponse | null>(null);
  const [comparison, setComparison] = React.useState<ForecastComparisonResponse | null>(null);
  const [seriesData, setSeriesData] = React.useState<SeriesForecastResponse | null>(null);

  const [selectedKey, setSelectedKey] = React.useState("revenue");
  const [selectedRunId, setSelectedRunId] = React.useState<string | undefined>(undefined);
  const [horizon, setHorizon] = React.useState<3 | 6>(6);
  const [retryToken, setRetryToken] = React.useState(0);

  const [loading, setLoading] = React.useState(true);
  const [seriesLoading, setSeriesLoading] = React.useState(false);
  const [running, setRunning] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    fetchForecastSummary(selectedRunId, controller.signal)
      .then(async (sumRes) => {
        setSummary(sumRes);
        if (!sumRes.has_runs || !sumRes.run_id) {
          setComparison(null);
          setSeriesData(null);
          setLoading(false);
          return;
        }
        const compRes = await fetchForecastComparison(sumRes.run_id, controller.signal);
        setComparison(compRes);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setError(
          err instanceof Error ? err.message : "Failed to load forecast summary from FastAPI."
        );
        setLoading(false);
      });

    return () => controller.abort();
  }, [selectedRunId, retryToken]);

  React.useEffect(() => {
    if (!summary?.has_runs || !summary.run_id) return;
    const controller = new AbortController();
    setSeriesLoading(true);

    const req =
      selectedKey === "revenue"
        ? fetchRevenueForecast(horizon, summary.run_id, controller.signal)
        : fetchDemandForecast(selectedKey.replace(/^demand:/, ""), horizon, summary.run_id, controller.signal);

    req
      .then((res) => {
        setSeriesData(res);
        setSeriesLoading(false);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Failed to load forecast series.");
        setSeriesLoading(false);
      });

    return () => controller.abort();
  }, [summary?.has_runs, summary?.run_id, selectedKey, horizon, retryToken]);

  const handleRerun = React.useCallback(async () => {
    setRunning(true);
    setError(null);
    try {
      const created = await triggerForecastRun(6);
      setSelectedRunId(created.run_id);
      setRetryToken((t) => t + 1);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to trigger forecast run.");
    } finally {
      setRunning(false);
    }
  }, []);

  const chartPoints = React.useMemo(() => {
    if (!seriesData) return [];
    const hist = seriesData.historical_points.map((h) => ({
      period: h.period,
      actual: parseForecastDecimal(h.value) ?? undefined,
    }));
    const naive = seriesData.models.find((m) => m.method === "seasonal_naive");
    const ets = seriesData.models.find((m) => m.method === "statsmodels_ets");

    const futureMap = new Map<
      string,
      {
        period: string;
        seasonalNaive?: number;
        statisticalExample?: number;
        lower?: number;
        upper?: number;
      }
    >();

    for (const p of naive?.points ?? []) {
      const entry = futureMap.get(p.period) ?? { period: p.period };
      entry.seasonalNaive = parseForecastDecimal(p.point) ?? undefined;
      futureMap.set(p.period, entry);
    }
    for (const p of ets?.points ?? []) {
      const entry = futureMap.get(p.period) ?? { period: p.period };
      entry.statisticalExample = parseForecastDecimal(p.point) ?? undefined;
      entry.lower = parseForecastDecimal(p.lower) ?? undefined;
      entry.upper = parseForecastDecimal(p.upper) ?? undefined;
      futureMap.set(p.period, entry);
    }

    const future = Array.from(futureMap.values()).sort((a, b) => a.period.localeCompare(b.period));
    return [...hist, ...future];
  }, [seriesData]);

  const etsModel = seriesData?.models.find((m) => m.method === "statsmodels_ets");
  const naiveModel = seriesData?.models.find((m) => m.method === "seasonal_naive");

  const fmtErrMetric = (val: string | null | undefined, unit: "INR" | "units") => {
    const parsed = parseForecastDecimal(val);
    if (parsed === null) return "N/A";
    return unit === "INR" ? formatINR(parsed) : `${formatQty(parsed)} units`;
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Nexora Pulse"
        description="Revenue and demand forecasting with prediction intervals and rolling-origin model evaluation."
        badges={
          <>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-violet-200 bg-violet-50 px-2.5 py-0.5 text-[11px] font-medium text-violet-700 dark:border-violet-900 dark:bg-violet-950/60 dark:text-violet-300">
              <span className="h-1.5 w-1.5 rounded-full bg-violet-500" aria-hidden="true" />
              Forecasting · Live
            </span>
            <Badge variant="muted">Demo Workspace · Estimates</Badge>
          </>
        }
        actions={
          <Button variant="primary" size="sm" onClick={handleRerun} disabled={running}>
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
            {running ? "Running..." : "Re-run Forecast"}
          </Button>
        }
      />

      <TechnicalDetails
        summaryLabel="Data Information · ETS vs Seasonal Naive estimates"
        badges={
          summary?.has_runs && summary.data_through ? (
            <Badge variant="muted">Data through {formatShortDate(summary.data_through)}</Badge>
          ) : null
        }
      >
        Trained and evaluated in FastAPI + PostgreSQL using <code className="font-mono">statsmodels_ets</code>{" "}
        and <code className="font-mono">seasonal_naive</code>. Outputs are statistical estimates on
        synthetic records, never guarantees.
        {summary?.has_runs && summary.run_id
          ? ` Run ID: ${summary.run_id.slice(0, 8)} · Ref: ${formatShortDate(summary.reference_date)} · System today: ${formatShortDate(summary.system_current_date)}.`
          : ""}
      </TechnicalDetails>

      {error ? (
        <ErrorState
          title="Unable to load live forecast data"
          message={error}
          hint="No hardcoded or illustrative predictions are substituted. Ensure FastAPI (localhost:8000) and PostgreSQL are running, then click Retry."
          onRetry={() => setRetryToken((t) => t + 1)}
        />
      ) : null}

      {loading ? (
        <LoadingState message="Loading persisted forecast runs and backtest metrics..." />
      ) : null}

      {!error && !loading && summary && !summary.has_runs ? (
        <EmptyState
          title="No forecast runs recorded yet"
          description="Trigger a forecast run to train the seasonal naive baseline and Statsmodels ETS model on PostgreSQL records."
          action={
            <Button onClick={handleRerun} disabled={running}>
              {running ? "Running..." : "Run First Forecast"}
            </Button>
          }
        />
      ) : null}

      {!error && summary?.has_runs ? (
        <>
          <FilterBar>
            <div className="flex flex-wrap items-center gap-3 text-xs">
              <div className="flex items-center gap-2">
                <span className="font-medium text-slate-600 dark:text-slate-300">Series:</span>
                <Select
                  aria-label="Forecast target series"
                  value={selectedKey}
                  onChange={(e) => setSelectedKey(e.target.value)}
                >
                  {summary.targets.map((t) => {
                    const k = targetKey(t.target_metric, t.sku);
                    return (
                      <option key={k} value={k}>
                        {t.label}
                        {t.status === "insufficient_data" ? " (insufficient data)" : ""}
                      </option>
                    );
                  })}
                </Select>
              </div>
              <div className="flex items-center gap-2">
                <span className="font-medium text-slate-600 dark:text-slate-300">Horizon:</span>
                <Select
                  aria-label="Forecast horizon"
                  value={String(horizon)}
                  onChange={(e) => setHorizon(Number(e.target.value) as 3 | 6)}
                >
                  <option value="3">3 months ahead</option>
                  <option value="6">6 months ahead</option>
                </Select>
              </div>
              {summary.runs.length > 1 ? (
                <div className="flex items-center gap-2">
                  <span className="font-medium text-slate-600 dark:text-slate-300">Run:</span>
                  <Select
                    aria-label="Select forecast run"
                    value={summary.run_id ?? ""}
                    onChange={(e) => setSelectedRunId(e.target.value || undefined)}
                  >
                    {summary.runs.map((r) => (
                      <option key={r.run_id} value={r.run_id}>
                        {r.run_id.slice(0, 8)} · {formatShortDate(r.generated_at)} (h={r.horizon})
                      </option>
                    ))}
                  </Select>
                </div>
              ) : null}
            </div>
            <Badge variant="muted">
              Unit: {seriesData?.unit ?? "INR"} · {seriesData?.observation_count ?? 0} obs
            </Badge>
          </FilterBar>

          {seriesData && seriesData.status === "insufficient_data" ? (
            <div
              role="status"
              className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900 dark:border-amber-900/70 dark:bg-amber-950/30 dark:text-amber-200"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <div>
                <p className="font-semibold">Insufficient data — forecast suppressed honestly</p>
                <p className="mt-0.5">{seriesData.limitations.join(" ")}</p>
              </div>
            </div>
          ) : null}

          {/* Measured rolling-origin accuracy cards (Statsmodels ETS) */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="ETS MAE (Held-Out)"
              value={
                seriesData ? fmtErrMetric(etsModel?.metrics.mae, seriesData.unit) : "—"
              }
              subtitle={`Baseline: ${seriesData ? fmtErrMetric(naiveModel?.metrics.mae, seriesData.unit) : "—"}`}
            />
            <StatCard
              label="ETS RMSE (Held-Out)"
              value={
                seriesData ? fmtErrMetric(etsModel?.metrics.rmse, seriesData.unit) : "—"
              }
              subtitle={`Baseline: ${seriesData ? fmtErrMetric(naiveModel?.metrics.rmse, seriesData.unit) : "—"}`}
            />
            <StatCard
              label="ETS WAPE (Held-Out)"
              value={formatPercent(parseForecastDecimal(etsModel?.metrics.wape_pct))}
              subtitle={`Baseline: ${formatPercent(parseForecastDecimal(naiveModel?.metrics.wape_pct))}`}
            />
            <StatCard
              label="80% Interval Coverage"
              value={formatPercent(parseForecastDecimal(etsModel?.metrics.interval_coverage_pct))}
              subtitle={`${etsModel?.metrics.eligible_folds ?? 0} rolling-origin fold(s)`}
            />
          </div>

          <ChartContainer
            title={seriesData?.label ?? "Forecast series"}
            description="Blue solid line: historical actuals from PostgreSQL. Dashed amber / violet lines & shaded band: out-of-sample model estimates."
            badge={
              <Badge variant={seriesData?.status === "ok" ? "success" : "warning"}>
                {seriesData?.status === "ok" ? "Measured Run" : "Insufficient Data"}
              </Badge>
            }
          >
            {seriesLoading ? (
              <LoadingState message="Loading selected series..." />
            ) : (
              <ForecastBandChart
                data={chartPoints}
                unit={seriesData?.unit ?? "INR"}
                isLiveModel
              />
            )}
          </ChartContainer>

          {/* Model comparison table for current series */}
          {seriesData ? (
            <div className="space-y-3">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                Model Comparison ({seriesData.label})
              </h2>
              <DataTable
                caption="Measured forecasting model comparison"
                rowKey={(m) => m.method}
                rows={seriesData.models}
                columns={[
                  { key: "label", header: "Method", render: (m) => <span className="font-medium">{m.label}</span> },
                  { key: "ver", header: "Version", render: (m) => <span className="font-mono text-xs">{m.model_version}</span> },
                  { key: "mae", header: "MAE", align: "right", render: (m) => fmtErrMetric(m.metrics.mae, seriesData.unit) },
                  { key: "rmse", header: "RMSE", align: "right", render: (m) => fmtErrMetric(m.metrics.rmse, seriesData.unit) },
                  { key: "wape", header: "WAPE", align: "right", render: (m) => formatPercent(parseForecastDecimal(m.metrics.wape_pct)) },
                  {
                    key: "cov",
                    header: "80% Coverage",
                    align: "right",
                    render: (m) =>
                      m.metrics.interval_coverage_pct === null
                        ? "N/A (no PI)"
                        : formatPercent(parseForecastDecimal(m.metrics.interval_coverage_pct)),
                  },
                  {
                    key: "folds",
                    header: "Folds",
                    align: "right",
                    render: (m) => String(m.metrics.eligible_folds),
                  },
                  {
                    key: "status",
                    header: "Status",
                    render: (m) => (
                      <Badge variant={m.status === "ok" ? "success" : "warning"}>{m.status}</Badge>
                    ),
                  },
                ]}
              />
            </div>
          ) : null}

          {/* All-series comparison overview */}
          {comparison ? (
            <div className="space-y-3">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                All Targets — Baseline vs Statsmodels ETS (Run {comparison.run_id.slice(0, 8)})
              </h2>
              <DataTable
                caption="All forecasted series backtest summary"
                pageSize={14}
                rowKey={(r) => targetKey(r.target_metric, r.sku)}
                rows={comparison.rows}
                onRowClick={(r) => setSelectedKey(targetKey(r.target_metric, r.sku))}
                columns={[
                  { key: "label", header: "Series", render: (r) => <span className="font-medium">{r.label}</span> },
                  { key: "obs", header: "Obs", align: "right", render: (r) => String(r.observation_count) },
                  { key: "bmae", header: "Naive MAE", align: "right", render: (r) => fmtErrMetric(r.baseline_mae, r.unit) },
                  { key: "emae", header: "ETS MAE", align: "right", render: (r) => fmtErrMetric(r.statistical_mae, r.unit) },
                  { key: "bwape", header: "Naive WAPE", align: "right", render: (r) => formatPercent(parseForecastDecimal(r.baseline_wape_pct)) },
                  { key: "ewape", header: "ETS WAPE", align: "right", render: (r) => formatPercent(parseForecastDecimal(r.statistical_wape_pct)) },
                  {
                    key: "win",
                    header: "Lower MAE",
                    render: (r) =>
                      r.winner_by_mae ? (
                        <Badge variant={r.winner_by_mae === "statsmodels_ets" ? "info" : "warning"}>
                          {r.winner_by_mae}
                        </Badge>
                      ) : (
                        <Badge variant="muted">insufficient</Badge>
                      ),
                  },
                ]}
              />
            </div>
          ) : null}

          {seriesData ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Run Metadata &amp; Limitations</CardTitle>
                <CardDescription>
                  Dataset {seriesData.dataset_version} · Definition {seriesData.definition_version}{" "}
                  · Generated {formatShortDate(seriesData.generated_at)}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-xs text-slate-600 dark:text-slate-300">
                {etsModel ? (
                  <p>
                    <strong>ETS Parameters:</strong>{" "}
                    <code className="font-mono">{JSON.stringify(etsModel.parameters)}</code>
                  </p>
                ) : null}
                <ul className="space-y-1">
                  {seriesData.limitations.map((lim) => (
                    <li key={lim}>• {lim}</li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          ) : null}
        </>
      ) : null}
    </div>
  );
}
