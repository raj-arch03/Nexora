"use client";

import * as React from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  PackageCheck,
  TrendingUp,
} from "lucide-react";
import {
  MiniSparkline,
  RevenueExpenseChart,
  SalesTrendAreaChart,
  SimpleBarMetricChart,
} from "@/components/charts/recharts-widgets";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ChartContainer } from "@/components/ui/chart-container";
import { DataTable } from "@/components/ui/data-table";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input, Select } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { Tabs } from "@/components/ui/tabs";
import { TechnicalDetails } from "@/components/ui/technical-details";
import { formatINR, formatMonthLabel, formatPercent, formatQty, formatShortDate } from "@/lib/format";
import {
  NEUROBIZ_PERIOD_OPTIONS,
  SYNTHETIC_REFERENCE_DATE,
  fetchNeuroBizActivity,
  fetchNeuroBizSummary,
  fetchNeuroBizTopProducts,
  fetchNeuroBizTrends,
  parseDecimal,
  resolveNeuroBizPeriod,
} from "@/services/neurobiz-api";
import type { DateRange, FinancePeriodKey } from "@/types/finance";
import type {
  NeuroBizActivityResponse,
  NeuroBizSummaryResponse,
  NeuroBizTopProductsResponse,
  NeuroBizTrendsResponse,
} from "@/types/neurobiz";

export function NeuroBizView() {
  const [period, setPeriod] = React.useState<FinancePeriodKey>("12m");
  const [customStart, setCustomStart] = React.useState("2026-08-01");
  const [customEnd, setCustomEnd] = React.useState("2026-11-01");
  const [asOfDate, setAsOfDate] = React.useState(SYNTHETIC_REFERENCE_DATE);
  const [chartMode, setChartMode] = React.useState<"bar" | "trend">("bar");
  const [retryToken, setRetryToken] = React.useState(0);

  const [summary, setSummary] = React.useState<NeuroBizSummaryResponse | null>(null);
  const [trends, setTrends] = React.useState<NeuroBizTrendsResponse | null>(null);
  const [topProducts, setTopProducts] = React.useState<NeuroBizTopProductsResponse | null>(null);
  const [activity, setActivity] = React.useState<NeuroBizActivityResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const activeRange: DateRange = React.useMemo(
    () => resolveNeuroBizPeriod(period, { start: customStart, end: customEnd }),
    [period, customStart, customEnd]
  );

  const rangeValid =
    activeRange.start.length === 10 &&
    activeRange.end.length === 10 &&
    activeRange.end > activeRange.start;

  React.useEffect(() => {
    if (!rangeValid) {
      setError("Custom range requires an exclusive end date strictly after the inclusive start date.");
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    setLoading(true);
    setError(null);

    Promise.all([
      fetchNeuroBizSummary(activeRange, asOfDate, controller.signal),
      fetchNeuroBizTrends(activeRange, asOfDate, controller.signal),
      fetchNeuroBizTopProducts(activeRange, 6, controller.signal),
      fetchNeuroBizActivity(8, asOfDate, controller.signal),
    ])
      .then(([sumRes, trendRes, topRes, actRes]) => {
        setSummary(sumRes);
        setTrends(trendRes);
        setTopProducts(topRes);
        setActivity(actRes);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setError(
          err instanceof Error ? err.message : "Failed to load live NeuroBiz analytics from FastAPI."
        );
        setLoading(false);
      });

    return () => controller.abort();
  }, [activeRange, asOfDate, rangeValid, retryToken]);

  const chartMonthly = React.useMemo(
    () =>
      (trends?.monthly ?? []).map((m) => ({
        label: formatMonthLabel(m.month),
        revenue: parseDecimal(m.revenue) ?? 0,
        operatingExpenses: parseDecimal(m.operating_expenses) ?? 0,
        netProfit: parseDecimal(m.net_profit_pre_tax) ?? 0,
        cashIn: parseDecimal(m.cash_in) ?? 0,
        cashOut: parseDecimal(m.cash_out) ?? 0,
        netCashFlow: parseDecimal(m.net_cash_flow) ?? 0,
      })),
    [trends]
  );

  const revSpark = React.useMemo(() => chartMonthly.map((m) => m.revenue), [chartMonthly]);
  const netSpark = React.useMemo(() => chartMonthly.map((m) => m.netProfit), [chartMonthly]);
  const opexSpark = React.useMemo(() => chartMonthly.map((m) => m.operatingExpenses), [chartMonthly]);

  const topProductsChartData = React.useMemo(
    () =>
      (topProducts?.items ?? []).map((p) => ({
        name: p.sku,
        revenue: parseDecimal(p.revenue) ?? 0,
      })),
    [topProducts]
  );

  const hasPeriodActivity =
    summary !== null &&
    ((parseDecimal(summary.financials.revenue) ?? 0) !== 0 ||
      (parseDecimal(summary.financials.operating_expenses) ?? 0) !== 0 ||
      (topProducts?.items.length ?? 0) > 0);

  const revDelta = parseDecimal(summary?.financials.comparison.revenue_delta);
  const revPct = parseDecimal(summary?.financials.comparison.revenue_change_pct);

  // Inventory health composition derived strictly from summary counts
  const invTotal = summary?.inventory.total_skus ?? 0;
  const invLow = summary?.inventory.low_stock_count ?? 0;
  const invOut = summary?.inventory.stockout_count ?? 0;
  const invDead = summary?.inventory.dead_stock_count ?? 0;
  const invInc = summary?.inventory.incomplete_valuation_count ?? 0;
  const invOther = Math.max(0, invTotal - invLow - invOut - invDead - invInc);

  const pctWidth = (count: number) => (invTotal > 0 ? `${Math.round((count / invTotal) * 100)}%` : "0%");

  return (
    <div className="space-y-6">
      {/* Executive Header */}
      <PageHeader
        title="NeuroBiz"
        description="Executive overview unifying revenue, profitability, cash movement, and inventory health."
        badges={
          <>
            <Badge variant="info">Live Data</Badge>
            <Badge variant="muted">Synthetic · INR</Badge>
          </>
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link
              href="/profitpilot"
              className="inline-flex h-8 items-center gap-1.5 rounded-xl border border-[#E2E8F0] bg-white px-3 text-xs font-medium text-[#17243B] shadow-sm transition hover:bg-[#F4F6FA] dark:border-slate-700 dark:bg-[#111A2E] dark:text-slate-200 dark:hover:bg-slate-800"
            >
              ProfitPilot
              <ArrowRight className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
            </Link>
            <Link
              href="/supplyiq"
              className="inline-flex h-8 items-center gap-1.5 rounded-xl border border-[#E2E8F0] bg-white px-3 text-xs font-medium text-[#17243B] shadow-sm transition hover:bg-[#F4F6FA] dark:border-slate-700 dark:bg-[#111A2E] dark:text-slate-200 dark:hover:bg-slate-800"
            >
              SupplyIQ
              <ArrowRight className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
            </Link>
          </div>
        }
      />

      {/* Filter Toolbar */}
      <FilterBar>
        <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600 dark:text-slate-300">
          <label className="flex items-center gap-2">
            <span className="font-medium text-[#17243B] dark:text-slate-200">Period</span>
            <Select
              aria-label="Reporting window"
              value={period}
              onChange={(e) => setPeriod(e.target.value as FinancePeriodKey)}
            >
              {NEUROBIZ_PERIOD_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </Select>
          </label>

          {period === "custom" ? (
            <div className="flex flex-wrap items-center gap-1.5">
              <Input
                type="date"
                aria-label="Custom start date (inclusive)"
                value={customStart}
                onChange={(e) => setCustomStart(e.target.value)}
                className="w-36"
              />
              <span className="text-slate-400">to</span>
              <Input
                type="date"
                aria-label="Custom end date (exclusive)"
                value={customEnd}
                onChange={(e) => setCustomEnd(e.target.value)}
                className="w-36"
              />
            </div>
          ) : null}

          <label className="flex items-center gap-2">
            <span className="font-medium text-[#17243B] dark:text-slate-200">Snapshot</span>
            <Input
              type="date"
              aria-label="Inventory and balance snapshot date"
              value={asOfDate}
              onChange={(e) => setAsOfDate(e.target.value || SYNTHETIC_REFERENCE_DATE)}
              className="w-36"
            />
          </label>
        </div>

        {summary ? (
          <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
            {formatShortDate(summary.period.start)} – {formatShortDate(summary.period.end_exclusive)} (excl.)
          </span>
        ) : null}
      </FilterBar>

      {error ? (
        <ErrorState
          title="Unable to load consolidated NeuroBiz analytics"
          message={error}
          hint="No hardcoded demo values are substituted. Ensure FastAPI (localhost:8000) and PostgreSQL are running, then click Retry."
          onRetry={() => setRetryToken((t) => t + 1)}
        />
      ) : null}

      {loading && !summary ? (
        <LoadingState message="Loading consolidated ProfitPilot and SupplyIQ metrics..." />
      ) : null}

      {/* Compact incomplete-cost alert */}
      {!error &&
      summary &&
      (summary.financials.status === "incomplete" || summary.inventory.status === "incomplete") ? (
        <div
          role="status"
          className="flex items-center gap-2.5 rounded-xl border border-amber-200/80 bg-amber-50/70 px-4 py-2.5 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200"
        >
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <p className="leading-snug">
            <span className="font-semibold">Incomplete cost records:</span>{" "}
            {summary.inventory.incomplete_reason ??
              "Some unit costs are missing; complete valuation is reported as null rather than zero."}
          </p>
        </div>
      ) : null}

      {/* Primary KPI Hierarchy with Real-Data Sparklines */}
      {!error && summary ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Link
              href="/profitpilot"
              className="group block rounded-2xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
            >
              <Card className="relative h-full overflow-hidden transition group-hover:border-brand-500/50 group-hover:shadow-elevated dark:group-hover:border-indigo-700">
                <span aria-hidden="true" className="absolute inset-x-0 top-0 h-[3px] bg-brand-600" />
                <CardContent className="p-5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-slate-500 dark:text-slate-400">
                      Revenue
                    </span>
                    {revPct !== null ? (
                      <Badge variant={revDelta !== null && revDelta >= 0 ? "success" : "danger"}>
                        {revDelta !== null && revDelta >= 0 ? (
                          <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                        ) : (
                          <ArrowDownRight className="h-3 w-3" aria-hidden="true" />
                        )}
                        {formatPercent(Math.abs(revPct))}
                      </Badge>
                    ) : (
                      <TrendingUp className="h-4 w-4 text-brand-600 dark:text-indigo-400" aria-hidden="true" />
                    )}
                  </div>
                  <p className="mt-2 text-[26px] font-semibold tracking-tight text-[#17243B] tabular-nums dark:text-white">
                    {formatINR(parseDecimal(summary.financials.revenue))}
                  </p>
                  <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                    COGS: {summary.financials.cogs === null ? "Incomplete" : formatINR(parseDecimal(summary.financials.cogs))}
                  </p>
                  <div className="mt-3">
                    <MiniSparkline id="rev" values={revSpark} color="#4F46E5" />
                  </div>
                </CardContent>
              </Card>
            </Link>

            <Link
              href="/profitpilot"
              className="group block rounded-2xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
            >
              <Card className="relative h-full overflow-hidden transition group-hover:border-accent-500/50 group-hover:shadow-elevated dark:group-hover:border-teal-700">
                <span aria-hidden="true" className="absolute inset-x-0 top-0 h-[3px] bg-accent-600" />
                <CardContent className="p-5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-slate-500 dark:text-slate-400">
                      Gross Profit
                    </span>
                    <Badge variant="info">
                      {formatPercent(parseDecimal(summary.financials.gross_margin_pct))} margin
                    </Badge>
                  </div>
                  <p className="mt-2 text-[26px] font-semibold tracking-tight text-[#17243B] tabular-nums dark:text-white">
                    {formatINR(parseDecimal(summary.financials.gross_profit))}
                  </p>
                  <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                    Net (pre-tax): {formatINR(parseDecimal(summary.financials.net_profit_pre_tax))} ({formatPercent(parseDecimal(summary.financials.net_margin_pct))})
                  </p>
                  <div className="mt-3">
                    <MiniSparkline id="net" values={netSpark} color="#0D9488" />
                  </div>
                </CardContent>
              </Card>
            </Link>

            <Link
              href="/profitpilot"
              className="group block rounded-2xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
            >
              <Card className="relative h-full overflow-hidden transition group-hover:border-slate-300 group-hover:shadow-elevated dark:group-hover:border-slate-700">
                <span aria-hidden="true" className="absolute inset-x-0 top-0 h-[3px] bg-amber-500" />
                <CardContent className="p-5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-slate-500 dark:text-slate-400">
                      Operating Expenses
                    </span>
                    <Badge variant="muted">{period.toUpperCase()}</Badge>
                  </div>
                  <p className="mt-2 text-[26px] font-semibold tracking-tight text-[#17243B] tabular-nums dark:text-white">
                    {formatINR(parseDecimal(summary.financials.operating_expenses))}
                  </p>
                  <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                    Excludes non-operating items
                  </p>
                  <div className="mt-3">
                    <MiniSparkline id="opex" values={opexSpark} color="#D97706" />
                  </div>
                </CardContent>
              </Card>
            </Link>

            <Link
              href="/supplyiq"
              className="group block rounded-2xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
            >
              <Card className="relative h-full overflow-hidden transition group-hover:border-brand-500/50 group-hover:shadow-elevated dark:group-hover:border-indigo-700">
                <span aria-hidden="true" className="absolute inset-x-0 top-0 h-[3px] bg-[#17243B] dark:bg-slate-400" />
                <CardContent className="flex h-full flex-col justify-between p-5">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-slate-500 dark:text-slate-400">
                        Known Inventory
                      </span>
                      <PackageCheck className="h-4 w-4 text-accent-600 dark:text-teal-400" aria-hidden="true" />
                    </div>
                    <p className="mt-2 text-[26px] font-semibold tracking-tight text-[#17243B] tabular-nums dark:text-white">
                      {formatINR(parseDecimal(summary.inventory.known_valuation))}
                    </p>
                    <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                      Complete: {summary.inventory.complete_valuation === null ? "Incomplete" : formatINR(parseDecimal(summary.inventory.complete_valuation))}
                    </p>
                  </div>
                  <div className="mt-3 flex flex-wrap items-center gap-1.5">
                    <Badge variant="muted">{summary.inventory.total_skus} SKUs</Badge>
                    <Badge variant={summary.inventory.low_stock_count > 0 ? "warning" : "success"}>
                      {summary.inventory.low_stock_count} low
                    </Badge>
                    <Badge variant={summary.inventory.stockout_count > 0 ? "danger" : "success"}>
                      {summary.inventory.stockout_count} out
                    </Badge>
                  </div>
                </CardContent>
              </Card>
            </Link>
          </div>

          {/* Secondary Cash & Working Capital Strip */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="px-4 py-3">
              <p className="text-[10.5px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Cash Inflow
              </p>
              <p className="mt-1 text-sm font-semibold tabular-nums text-accent-700 dark:text-teal-400">
                {formatINR(parseDecimal(summary.financials.cash_in))}
              </p>
            </Card>
            <Card className="px-4 py-3">
              <p className="text-[10.5px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Cash Outflow
              </p>
              <p className="mt-1 text-sm font-semibold tabular-nums text-rose-600 dark:text-rose-400">
                {formatINR(parseDecimal(summary.financials.cash_out))}
              </p>
            </Card>
            <Card className="px-4 py-3">
              <p className="text-[10.5px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Net Cash Movement
              </p>
              <p className="mt-1 text-sm font-semibold tabular-nums text-[#17243B] dark:text-white">
                {formatINR(parseDecimal(summary.financials.net_cash_movement))}
              </p>
            </Card>
            <Card className="px-4 py-3">
              <p className="text-[10.5px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Open AR / AP (as-of)
              </p>
              <p className="mt-1 text-sm font-semibold tabular-nums text-[#17243B] dark:text-white">
                {formatINR(parseDecimal(summary.financials.receivables_open))}{" "}
                <span className="font-normal text-slate-400">/</span>{" "}
                {formatINR(parseDecimal(summary.financials.payables_open))}
              </p>
            </Card>
          </div>
        </>
      ) : null}

      {/* Prominent Financial Chart + Inventory Health Panel */}
      {!error && summary ? (
        !hasPeriodActivity ? (
          <EmptyState
            title="No sales or expenses recorded in this period"
            description={`Period [${summary.period.start}, ${summary.period.end_exclusive}) has no financial transactions. Point-in-time inventory balances remain as of ${formatShortDate(summary.inventory_as_of)}.`}
          />
        ) : (
          <>
            <div className="grid gap-6 lg:grid-cols-12">
              <div className="lg:col-span-8">
                <ChartContainer
                  title={
                    chartMode === "bar"
                      ? "Revenue vs Operating Expenses"
                      : "Sales & Net Profit Trend"
                  }
                  description="Monthly performance reconciled identically with ProfitPilot."
                  badge={
                    <Tabs
                      value={chartMode}
                      onChange={setChartMode}
                      options={[
                        { value: "bar", label: "Bar" },
                        { value: "trend", label: "Trend" },
                      ]}
                    />
                  }
                >
                  {chartMode === "bar" ? (
                    <RevenueExpenseChart data={chartMonthly} />
                  ) : (
                    <SalesTrendAreaChart data={chartMonthly} />
                  )}
                </ChartContainer>
              </div>

              <Card className="flex flex-col lg:col-span-4">
                <CardHeader className="flex flex-row items-start justify-between gap-2 pb-3">
                  <div>
                    <CardTitle className="text-[14px]">Inventory Health</CardTitle>
                    <CardDescription>
                      Snapshot as of {formatShortDate(summary.inventory_as_of)}
                    </CardDescription>
                  </div>
                  <Link
                    href="/supplyiq"
                    className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:underline dark:text-indigo-400"
                  >
                    SupplyIQ
                    <ArrowRight className="h-3 w-3" aria-hidden="true" />
                  </Link>
                </CardHeader>
                <CardContent className="flex flex-1 flex-col justify-between space-y-4">
                  {/* Proportional Health Distribution Bar */}
                  <div className="space-y-2">
                    <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                      <span style={{ width: pctWidth(invOther) }} className="bg-accent-600" title={`Healthy / other: ${invOther}`} />
                      <span style={{ width: pctWidth(invLow) }} className="bg-amber-500" title={`Low stock: ${invLow}`} />
                      <span style={{ width: pctWidth(invOut) }} className="bg-rose-500" title={`Stock-out: ${invOut}`} />
                      <span style={{ width: pctWidth(invDead) }} className="bg-slate-400" title={`Dead stock: ${invDead}`} />
                      <span style={{ width: pctWidth(invInc) }} className="bg-brand-500" title={`Incomplete cost: ${invInc}`} />
                    </div>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400">
                      Distribution across <strong>{invTotal}</strong> active SKUs
                    </p>
                  </div>

                  <div className="space-y-2 text-xs">
                    <div className="flex items-center justify-between rounded-xl bg-[#F4F6FA] px-3.5 py-2.5 dark:bg-slate-900/70">
                      <span className="text-slate-600 dark:text-slate-300">Units on hand</span>
                      <span className="font-semibold tabular-nums text-[#17243B] dark:text-white">
                        {formatQty(parseDecimal(summary.inventory.total_units_on_hand) ?? 0)}
                      </span>
                    </div>
                    <div className="flex items-center justify-between rounded-xl bg-[#F4F6FA] px-3.5 py-2.5 dark:bg-slate-900/70">
                      <span className="text-slate-600 dark:text-slate-300">Units on order</span>
                      <span className="font-semibold tabular-nums text-[#17243B] dark:text-white">
                        {formatQty(parseDecimal(summary.inventory.total_units_on_order) ?? 0)}
                      </span>
                    </div>
                    <div className="flex items-center justify-between px-1 py-1">
                      <span className="text-slate-600 dark:text-slate-300">Low-stock alerts</span>
                      <Badge variant="warning">{invLow}</Badge>
                    </div>
                    <div className="flex items-center justify-between px-1 py-1">
                      <span className="text-slate-600 dark:text-slate-300">Stock-out items</span>
                      <Badge variant="danger">{invOut}</Badge>
                    </div>
                    <div className="flex items-center justify-between px-1 py-1">
                      <span className="text-slate-600 dark:text-slate-300">
                        Dead stock (&gt;{summary.inventory.dead_stock_days}d idle)
                      </span>
                      <Badge variant="muted">{invDead}</Badge>
                    </div>
                    <div className="flex items-center justify-between px-1 py-1">
                      <span className="text-slate-600 dark:text-slate-300">Missing cost</span>
                      <Badge variant="default">{invInc}</Badge>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Top Products + Recent Activity Row */}
            <div className="grid gap-6 lg:grid-cols-12">
              <div className="lg:col-span-5">
                <ChartContainer
                  title="Top Products"
                  description="Net sales revenue by SKU in the selected period."
                  badge={<Badge variant="muted">Top {topProducts?.items.length ?? 0}</Badge>}
                >
                  <SimpleBarMetricChart
                    data={topProductsChartData}
                    dataKey="revenue"
                    label="Revenue"
                    unit="INR"
                    color="#4F46E5"
                  />
                </ChartContainer>
              </div>

              <div className="space-y-3 lg:col-span-7">
                {activity ? (
                  <DataTable
                    caption="Recent business activity"
                    rowKey={(r) => `${r.source}:${r.id}`}
                    rows={activity.items}
                    columns={[
                      {
                        key: "date",
                        header: "Date",
                        sortValue: (r) => r.date,
                        render: (r) => (
                          <span className="whitespace-nowrap text-xs">{formatShortDate(r.date)}</span>
                        ),
                      },
                      {
                        key: "kind",
                        header: "Activity",
                        sortValue: (r) => r.category,
                        render: (r) => (
                          <div className="min-w-0">
                            <p className="truncate text-xs font-medium text-[#17243B] dark:text-slate-100">
                              {r.category}
                            </p>
                            <p className="font-mono text-[10.5px] text-slate-400">{r.reference}</p>
                          </div>
                        ),
                      },
                      {
                        key: "status",
                        header: "Payment",
                        render: (r) => (
                          <Badge
                            variant={
                              r.payment_status === "paid"
                                ? "success"
                                : r.payment_status === "partial"
                                  ? "warning"
                                  : "muted"
                            }
                          >
                            {r.payment_status}
                          </Badge>
                        ),
                      },
                      {
                        key: "amount",
                        header: "Amount",
                        align: "right",
                        sortValue: (r) => parseDecimal(r.amount) ?? 0,
                        render: (r) => {
                          const val = parseDecimal(r.amount) ?? 0;
                          return (
                            <span
                              className={
                                r.status === "cancelled"
                                  ? "text-xs text-slate-400 line-through"
                                  : val < 0
                                    ? "text-xs font-medium text-rose-600 dark:text-rose-400"
                                    : "text-xs font-semibold text-accent-700 dark:text-teal-400"
                              }
                            >
                              {formatINR(val)}
                            </span>
                          );
                        },
                      },
                    ]}
                  />
                ) : null}
              </div>
            </div>
          </>
        )
      ) : null}

      {/* Discreet expandable provenance footer */}
      <TechnicalDetails
        summaryLabel="Data Information · Bluebird Stationers (synthetic)"
        badges={
          summary ? (
            <Badge variant="muted">As-of {formatShortDate(summary.inventory_as_of)}</Badge>
          ) : null
        }
      >
        Consolidated directly from FastAPI + PostgreSQL reusing{" "}
        <code className="font-mono">
          {summary?.definition_versions.finance ?? "fin-defs-v1"}
        </code>{" "}
        and{" "}
        <code className="font-mono">
          {summary?.definition_versions.inventory ?? "inv-defs-v1"}
        </code>
        .
        {summary
          ? ` Period: [${summary.period.start}, ${summary.period.end_exclusive}) · Reference date: ${formatShortDate(summary.reference_date)} · System today: ${formatShortDate(summary.system_current_date)}.`
          : ""}
      </TechnicalDetails>
    </div>
  );
}
