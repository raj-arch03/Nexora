"use client";

import * as React from "react";
import { AlertTriangle } from "lucide-react";
import { CashFlowChart, RevenueExpenseChart } from "@/components/charts/recharts-widgets";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ChartContainer } from "@/components/ui/chart-container";
import { DataTable } from "@/components/ui/data-table";
import { Drawer } from "@/components/ui/drawer";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input, Select } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { StatCard } from "@/components/ui/stat-card";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { Tabs } from "@/components/ui/tabs";
import { TechnicalDetails } from "@/components/ui/technical-details";
import { formatINR, formatMonthLabel, formatPercent, formatShortDate } from "@/lib/format";
import {
  FINANCE_PERIOD_OPTIONS,
  SYNTHETIC_REFERENCE_DATE,
  fetchCashFlow,
  fetchFinanceSummary,
  fetchInvoiceDetail,
  fetchInvoices,
  fetchPayables,
  fetchReceivables,
  fetchTransactionDetail,
  fetchTransactions,
  parseDecimal,
  resolveFinancePeriod,
} from "@/services/finance-api";
import type {
  AgingListResponse,
  CashFlowResponse,
  DateRange,
  FinancePeriodKey,
  FinanceSummaryResponse,
  InvoiceDetailResponse,
  InvoiceListItem,
  InvoiceListResponse,
  TransactionDetailResponse,
  TransactionListItem,
  TransactionListResponse,
} from "@/types/finance";

const BUCKET_LABELS: Record<string, string> = {
  not_yet_due: "Not yet due",
  "1_to_30": "1–30 days",
  "31_to_60": "31–60 days",
  "61_to_90": "61–90 days",
  over_90: "Over 90 days",
  no_due_date: "No due date",
};

function formatBucket(bucket: string | null | undefined): string {
  if (!bucket) return "—";
  return BUCKET_LABELS[bucket] ?? bucket;
}

export function ProfitPilotView() {
  const [period, setPeriod] = React.useState<FinancePeriodKey>("12m");
  const [customStart, setCustomStart] = React.useState("2026-08-01");
  const [customEnd, setCustomEnd] = React.useState("2026-11-01");
  const [asOfDate, setAsOfDate] = React.useState(SYNTHETIC_REFERENCE_DATE);

  const [tab, setTab] = React.useState<"overview" | "transactions" | "invoices">("overview");
  const [search, setSearch] = React.useState("");
  const [kindFilter, setKindFilter] = React.useState<"all" | "sale" | "expense">("all");
  const [invoiceDir, setInvoiceDir] = React.useState<"all" | "sales" | "purchase">("all");
  const [includeCancelled, setIncludeCancelled] = React.useState(false);
  const [retryToken, setRetryToken] = React.useState(0);

  const [summary, setSummary] = React.useState<FinanceSummaryResponse | null>(null);
  const [cashFlow, setCashFlow] = React.useState<CashFlowResponse | null>(null);
  const [receivables, setReceivables] = React.useState<AgingListResponse | null>(null);
  const [payables, setPayables] = React.useState<AgingListResponse | null>(null);
  const [txData, setTxData] = React.useState<TransactionListResponse | null>(null);
  const [invData, setInvData] = React.useState<InvoiceListResponse | null>(null);

  const [loading, setLoading] = React.useState(true);
  const [txLoading, setTxLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [selectedTxItem, setSelectedTxItem] = React.useState<TransactionListItem | null>(null);
  const [txDetail, setTxDetail] = React.useState<TransactionDetailResponse | null>(null);
  const [txDetailLoading, setTxDetailLoading] = React.useState(false);
  const [txDetailError, setTxDetailError] = React.useState<string | null>(null);

  const [selectedInvItem, setSelectedInvItem] = React.useState<InvoiceListItem | null>(null);
  const [invDetail, setInvDetail] = React.useState<InvoiceDetailResponse | null>(null);
  const [invDetailLoading, setInvDetailLoading] = React.useState(false);
  const [invDetailError, setInvDetailError] = React.useState<string | null>(null);

  const activeRange: DateRange = React.useMemo(
    () =>
      resolveFinancePeriod(period, {
        start: customStart,
        end: customEnd,
      }),
    [period, customStart, customEnd]
  );

  const rangeValid = activeRange.start.length === 10 && activeRange.end.length === 10 && activeRange.end > activeRange.start;

  React.useEffect(() => {
    if (!rangeValid) {
      setError("Custom range requires an exclusive end date strictly after the inclusive start date.");
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setSelectedInvItem(null);

    Promise.all([
      fetchFinanceSummary(activeRange, asOfDate, controller.signal),
      fetchCashFlow(activeRange, asOfDate, controller.signal),
      fetchReceivables(asOfDate, controller.signal),
      fetchPayables(asOfDate, controller.signal),
      fetchInvoices(
        {
          direction: invoiceDir,
          asOf: asOfDate,
          includePaid: true,
          includeCancelled,
          page: 1,
          pageSize: 100,
        },
        controller.signal
      ),
    ])
      .then(([sumRes, cfRes, arRes, apRes, invRes]) => {
        setSummary(sumRes);
        setCashFlow(cfRes);
        setReceivables(arRes);
        setPayables(apRes);
        setInvData(invRes);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        const msg = err instanceof Error ? err.message : "Failed to load live ProfitPilot data from FastAPI.";
        setError(msg);
        setLoading(false);
      });

    return () => controller.abort();
  }, [activeRange, asOfDate, invoiceDir, includeCancelled, rangeValid, retryToken]);

  React.useEffect(() => {
    if (!rangeValid) {
      setTxLoading(false);
      return;
    }

    const controller = new AbortController();
    setTxLoading(true);

    const timer = window.setTimeout(() => {
      fetchTransactions(
        { range: activeRange, kind: kindFilter, search, page: 1, pageSize: 200 },
        controller.signal
      )
        .then((txRes) => {
          setTxData(txRes);
          setTxLoading(false);
        })
        .catch((err: unknown) => {
          if (controller.signal.aborted) return;
          const msg = err instanceof Error ? err.message : "Failed to load transactions from FastAPI.";
          setError(msg);
          setTxLoading(false);
        });
    }, search.trim() ? 200 : 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [activeRange, kindFilter, search, rangeValid, retryToken]);

  const openTransaction = React.useCallback((row: TransactionListItem) => {
    setSelectedTxItem(row);
    setTxDetail(null);
    setTxDetailError(null);
    setTxDetailLoading(true);
    fetchTransactionDetail(row.source, row.id)
      .then((res) => {
        setTxDetail(res);
        setTxDetailLoading(false);
      })
      .catch((err: unknown) => {
        setTxDetailError(err instanceof Error ? err.message : "Could not load transaction detail.");
        setTxDetailLoading(false);
      });
  }, []);

  const openInvoice = React.useCallback(
    (inv: InvoiceListItem) => {
      setSelectedInvItem(inv);
      setInvDetail(null);
      setInvDetailError(null);
      setInvDetailLoading(true);
      fetchInvoiceDetail(inv.id, asOfDate)
        .then((res) => {
          setInvDetail(res);
          setInvDetailLoading(false);
        })
        .catch((err: unknown) => {
          setInvDetailError(err instanceof Error ? err.message : "Could not load invoice detail.");
          setInvDetailLoading(false);
        });
    },
    [asOfDate]
  );

  const chartMonthly = React.useMemo(
    () =>
      (cashFlow?.monthly ?? []).map((m) => ({
        label: formatMonthLabel(m.month),
        revenue: parseDecimal(m.revenue) ?? 0,
        operatingExpenses: parseDecimal(m.operating_expenses) ?? 0,
        netProfit: parseDecimal(m.net_profit_pre_tax) ?? 0,
        cashIn: parseDecimal(m.cash_in) ?? 0,
        cashOut: parseDecimal(m.cash_out) ?? 0,
        netCashFlow: parseDecimal(m.net_cash_flow) ?? 0,
      })),
    [cashFlow]
  );

  const hasPeriodRecords =
    (summary &&
      ((parseDecimal(summary.metrics.revenue) ?? 0) !== 0 ||
        (parseDecimal(summary.metrics.operating_expenses) ?? 0) !== 0 ||
        (txData?.total ?? 0) > 0)) ??
    false;

  const revDelta = parseDecimal(summary?.comparison.revenue_delta);
  const revChangePct = parseDecimal(summary?.comparison.revenue_change_pct);

  return (
    <div className="space-y-6">
      <PageHeader
        title="ProfitPilot"
        description="Revenue, operating expenses, gross and net margins, cash movement, receivables, and payables."
        badges={
          <>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-300">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" aria-hidden="true" />
              Financials · Live
            </span>
            <Badge variant="muted">Demo Workspace · INR</Badge>
          </>
        }
      />

      <TechnicalDetails
        summaryLabel="Data Information · Bluebird Stationers (synthetic)"
        badges={
          summary ? (
            <Badge variant="muted">
              [{summary.period.start}, {summary.period.end_exclusive})
            </Badge>
          ) : null
        }
      >
        Calculated deterministically via FastAPI + PostgreSQL using <code className="font-mono">fin-defs-v1</code>.
        {summary
          ? ` Synthetic reference date: ${formatShortDate(summary.period.reference_date)} · System today: ${formatShortDate(summary.period.system_current_date)}.`
          : ""}
      </TechnicalDetails>

      <FilterBar>
        <Tabs
          value={tab}
          onChange={setTab}
          options={[
            { value: "overview", label: "P&L & Cash Flow" },
            { value: "transactions", label: "Transactions", count: txData?.total },
            { value: "invoices", label: "Receivables & Payables", count: invData?.total },
          ]}
        />
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <Select
            aria-label="Finance period"
            value={period}
            onChange={(e) => setPeriod(e.target.value as FinancePeriodKey)}
          >
            {FINANCE_PERIOD_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </Select>
          {period === "custom" ? (
            <div className="flex flex-wrap items-center gap-1.5">
              <Input
                type="date"
                aria-label="Custom start date (inclusive)"
                value={customStart}
                onChange={(e) => setCustomStart(e.target.value)}
                className="h-9 w-36 text-xs"
              />
              <span className="text-slate-400">to (excl.)</span>
              <Input
                type="date"
                aria-label="Custom end date (exclusive)"
                value={customEnd}
                onChange={(e) => setCustomEnd(e.target.value)}
                className="h-9 w-36 text-xs"
              />
            </div>
          ) : null}
          <Badge variant="muted">{summary?.definition_version ?? "fin-defs-v1"}</Badge>
        </div>
      </FilterBar>

      {error ? (
        <ErrorState
          title="Unable to load live finance data"
          message={error}
          hint="No hardcoded fallback values are shown. Ensure the backend API (localhost:8000) and PostgreSQL database are running, then click Retry."
          onRetry={() => setRetryToken((t) => t + 1)}
        />
      ) : null}

      {loading && !summary ? (
        <LoadingState message="Fetching exact-Decimal finance totals from PostgreSQL..." />
      ) : null}

      {!error && summary && summary.status === "incomplete" ? (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900 dark:border-amber-900/70 dark:bg-amber-950/30 dark:text-amber-200"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <div>
            <p className="font-semibold">Incomplete cost data detected</p>
            <p className="mt-0.5">
              COGS, gross profit, and net profit are withheld (shown as &ldquo;Incomplete&rdquo; instead
              of zero):{" "}
              {summary.incomplete_reasons
                .map((r) => `${r.metric}: ${r.reason} (${r.count} line(s))`)
                .join(", ")}
            </p>
          </div>
        </div>
      ) : null}

      {/* Summary cards */}
      {!error && summary ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            label="Revenue (Net Sales)"
            value={formatINR(parseDecimal(summary.metrics.revenue))}
            subtitle={
              summary.metrics.cogs === null
                ? "COGS: Incomplete"
                : `COGS: ${formatINR(parseDecimal(summary.metrics.cogs))}`
            }
          />
          <StatCard
            label="Gross Profit"
            value={formatINR(parseDecimal(summary.metrics.gross_profit))}
            subtitle={`Gross margin: ${formatPercent(parseDecimal(summary.metrics.gross_margin_pct))}`}
          />
          <StatCard
            label="Operating Expenses"
            value={formatINR(parseDecimal(summary.metrics.operating_expenses))}
            subtitle={`Net profit (pre-tax): ${formatINR(parseDecimal(summary.metrics.net_profit_pre_tax))} (${formatPercent(parseDecimal(summary.metrics.net_margin_pct))})`}
          />
          <StatCard
            label="Net Cash Movement"
            value={formatINR(parseDecimal(summary.metrics.net_cash_movement))}
            subtitle={`In ${formatINR(parseDecimal(summary.metrics.cash_in))} · Out ${formatINR(parseDecimal(summary.metrics.cash_out))}`}
          />
        </div>
      ) : null}

      {!error && summary && tab === "overview" ? (
        !hasPeriodRecords ? (
          <EmptyState
            title="No financial records in this period"
            description={`No sales or expenses were recorded in [${summary.period.start}, ${summary.period.end_exclusive}). Select another period or adjust your custom range.`}
          />
        ) : (
          <div className="space-y-6">
            <div className="grid gap-6 lg:grid-cols-2">
              <ChartContainer
                title="Revenue vs Operating Expenses"
                description="Excludes cancelled sales, tax payments, and owner withdrawals (FD-01, FD-04)."
              >
                <RevenueExpenseChart data={chartMonthly} />
              </ChartContainer>

              <ChartContainer
                title="Cash Inflow vs Outflow"
                description="Paid financial transactions (income receipts vs expenses). Invoice settlements tracked separately."
              >
                <CashFlowChart data={chartMonthly} />
              </ChartContainer>
            </div>

            <div className="grid gap-4 lg:grid-cols-3">
              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">Period-over-Period Comparison</CardTitle>
                  <CardDescription>
                    vs [{summary.comparison.previous_start}, {summary.comparison.previous_end_exclusive})
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-slate-500">Current revenue</span>
                    <span className="font-semibold">
                      {formatINR(parseDecimal(summary.comparison.current_revenue))}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Previous revenue</span>
                    <span>{formatINR(parseDecimal(summary.comparison.previous_revenue))}</span>
                  </div>
                  <div className="flex justify-between border-t border-slate-100 pt-2 dark:border-slate-800">
                    <span className="text-slate-500">Revenue change</span>
                    <Badge variant={revDelta !== null && revDelta >= 0 ? "success" : "danger"}>
                      {revDelta !== null && revDelta >= 0 ? "+" : ""}
                      {formatINR(revDelta)} ({formatPercent(revChangePct)})
                    </Badge>
                  </div>
                  <div className="flex justify-between text-xs text-slate-500">
                    <span>Refunds subtracted</span>
                    <span>{formatINR(parseDecimal(summary.metrics.refunds_subtracted), true)}</span>
                  </div>
                  <div className="flex justify-between text-xs text-slate-500">
                    <span>Cancelled excluded</span>
                    <span>{formatINR(parseDecimal(summary.metrics.cancelled_sales_excluded), true)}</span>
                  </div>
                  <div className="flex justify-between text-xs text-slate-500">
                    <span>Non-operating excluded</span>
                    <span>
                      {formatINR(parseDecimal(summary.metrics.non_operating_expenses_excluded), true)}
                    </span>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">Receivables Summary (AR)</CardTitle>
                  <CardDescription>
                    Open sales invoices as of {formatShortDate(receivables?.as_of ?? asOfDate)} (
                    {receivables?.aging_source === "pg_view_current_date"
                      ? "PostgreSQL view v_receivables"
                      : "payment_date <= as_of"}
                    ).
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-slate-500">Total open</span>
                    <span className="font-semibold">
                      {formatINR(parseDecimal(receivables?.total_open))}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Overdue</span>
                    <span className="font-semibold text-rose-600 dark:text-rose-400">
                      {formatINR(parseDecimal(receivables?.overdue_total))}
                    </span>
                  </div>
                  {receivables ? (
                    <div className="space-y-1 border-t border-slate-100 pt-2 text-xs dark:border-slate-800">
                      {Object.entries(receivables.by_bucket).map(([bucket, amt]) => (
                        <div key={bucket} className="flex justify-between text-slate-600 dark:text-slate-300">
                          <span>{formatBucket(bucket)}</span>
                          <span className="tabular-nums">{formatINR(parseDecimal(amt))}</span>
                        </div>
                      ))}
                    </div>
                  ) : null}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">Payables Summary (AP)</CardTitle>
                  <CardDescription>
                    Open supplier bills as of {formatShortDate(payables?.as_of ?? asOfDate)} (
                    {payables?.aging_source === "pg_view_current_date"
                      ? "PostgreSQL view v_payables"
                      : "payment_date <= as_of"}
                    ).
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-slate-500">Total open</span>
                    <span className="font-semibold">
                      {formatINR(parseDecimal(payables?.total_open))}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Overdue</span>
                    <span className="font-semibold text-amber-700 dark:text-amber-400">
                      {formatINR(parseDecimal(payables?.overdue_total))}
                    </span>
                  </div>
                  {payables ? (
                    <div className="space-y-1 border-t border-slate-100 pt-2 text-xs dark:border-slate-800">
                      {Object.entries(payables.by_bucket).map(([bucket, amt]) => (
                        <div key={bucket} className="flex justify-between text-slate-600 dark:text-slate-300">
                          <span>{formatBucket(bucket)}</span>
                          <span className="tabular-nums">{formatINR(parseDecimal(amt))}</span>
                        </div>
                      ))}
                    </div>
                  ) : null}
                </CardContent>
              </Card>
            </div>
          </div>
        )
      ) : null}

      {!error && summary && tab === "transactions" ? (
        <div className="space-y-3">
          <FilterBar>
            <div className="flex flex-wrap items-center gap-2">
              <Input
                placeholder="Search reference, category, note..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                aria-label="Search transactions"
                className="w-60"
              />
              <Select
                aria-label="Transaction kind"
                value={kindFilter}
                onChange={(e) => setKindFilter(e.target.value as "all" | "sale" | "expense")}
              >
                <option value="all">All records</option>
                <option value="sale">Sales &amp; refunds</option>
                <option value="expense">Expenses &amp; non-operating</option>
              </Select>
            </div>
            <span className="text-xs text-slate-500">
              Showing up to {txData?.items.length ?? 0} of {txData?.total ?? 0} · Click any row for
              source details
            </span>
          </FilterBar>

          <DataTable
            loading={txLoading}
            caption="Bluebird Stationers PostgreSQL transactions"
            pageSize={12}
            rowKey={(r) => `${r.source}:${r.id}`}
            rows={txData?.items ?? []}
            onRowClick={openTransaction}
            columns={[
              { key: "date", header: "Date", sortValue: (r) => r.date, render: (r) => formatShortDate(r.date) },
              {
                key: "ref",
                header: "Reference",
                sortValue: (r) => r.reference,
                render: (r) => <span className="font-mono text-xs">{r.reference}</span>,
              },
              { key: "cat", header: "Category", sortValue: (r) => r.category, render: (r) => r.category },
              {
                key: "rule",
                header: "Rule Treatment",
                render: (r) => <Badge variant="muted">{r.operating_flag}</Badge>,
              },
              {
                key: "pay",
                header: "Payment",
                render: (r) => (
                  <Badge variant={r.payment_status === "paid" ? "success" : "warning"}>
                    {r.payment_status}
                  </Badge>
                ),
              },
              {
                key: "amt",
                header: "Amount",
                align: "right",
                sortValue: (r) => parseDecimal(r.amount) ?? 0,
                render: (r) => {
                  const val = parseDecimal(r.amount) ?? 0;
                  return (
                    <span
                      className={
                        r.status === "cancelled"
                          ? "text-slate-400 line-through"
                          : val < 0
                            ? "text-rose-600 dark:text-rose-400"
                            : "text-emerald-700 dark:text-emerald-400"
                      }
                    >
                      {formatINR(val)}
                    </span>
                  );
                },
              },
            ]}
          />
        </div>
      ) : null}

      {!error && summary && tab === "invoices" ? (
        <div className="space-y-3">
          <FilterBar>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Select
                aria-label="Filter invoice direction"
                value={invoiceDir}
                onChange={(e) => setInvoiceDir(e.target.value as "all" | "sales" | "purchase")}
              >
                <option value="all">All invoices</option>
                <option value="sales">Receivables (AR)</option>
                <option value="purchase">Payables (AP)</option>
              </Select>
              <label className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
                <span>As-of:</span>
                <Input
                  type="date"
                  aria-label="As-of date for AR/AP balances"
                  value={asOfDate}
                  onChange={(e) => setAsOfDate(e.target.value || SYNTHETIC_REFERENCE_DATE)}
                  className="h-9 w-36 text-xs"
                />
              </label>
              <label className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
                <input
                  type="checkbox"
                  checked={includeCancelled}
                  onChange={(e) => setIncludeCancelled(e.target.checked)}
                />
                <span>Show cancelled</span>
              </label>
            </div>
            <Badge variant="muted">
              Source:{" "}
              {invData?.aging_source === "pg_view_current_date"
                ? "PostgreSQL view (CURRENT_DATE)"
                : "Allocated payments <= as_of"}
            </Badge>
          </FilterBar>

          <DataTable
            loading={loading}
            caption="Receivables and payables invoices"
            rowKey={(inv) => inv.id}
            rows={invData?.items ?? []}
            onRowClick={openInvoice}
            columns={[
              {
                key: "num",
                header: "Invoice #",
                sortValue: (i) => i.invoice_number,
                render: (i) => <span className="font-mono text-xs">{i.invoice_number}</span>,
              },
              {
                key: "dir",
                header: "Direction",
                sortValue: (i) => i.direction,
                render: (i) => (
                  <Badge variant={i.direction === "sales" ? "info" : "warning"}>
                    {i.direction === "sales" ? "Receivable" : "Payable"}
                  </Badge>
                ),
              },
              { key: "party", header: "Party", sortValue: (i) => i.party_name, render: (i) => i.party_name },
              {
                key: "due",
                header: "Due Date",
                sortValue: (i) => i.due_date ?? "",
                render: (i) => (i.due_date ? formatShortDate(i.due_date) : "No due date"),
              },
              {
                key: "tot",
                header: "Total",
                align: "right",
                sortValue: (i) => parseDecimal(i.total_amount) ?? 0,
                render: (i) => formatINR(parseDecimal(i.total_amount)),
              },
              {
                key: "paid",
                header: "Allocated",
                align: "right",
                sortValue: (i) => parseDecimal(i.paid_amount) ?? 0,
                render: (i) => formatINR(parseDecimal(i.paid_amount)),
              },
              {
                key: "bal",
                header: "Open Balance",
                align: "right",
                sortValue: (i) => parseDecimal(i.open_balance) ?? 0,
                render: (i) => formatINR(parseDecimal(i.open_balance)),
              },
              {
                key: "bucket",
                header: "Ageing",
                render: (i) => <span className="text-xs">{formatBucket(i.aging_bucket)}</span>,
              },
              {
                key: "status",
                header: "Status",
                render: (i) => (
                  <Badge
                    variant={
                      i.derived_status === "paid"
                        ? "success"
                        : i.derived_status === "overdue"
                          ? "danger"
                          : i.derived_status === "cancelled"
                            ? "muted"
                            : "warning"
                    }
                  >
                    {i.derived_status}
                  </Badge>
                ),
              },
            ]}
          />
        </div>
      ) : null}

      {/* Invoice detail drawer */}
      <Drawer
        open={selectedInvItem !== null}
        onClose={() => setSelectedInvItem(null)}
        title={selectedInvItem?.invoice_number ?? "Invoice detail"}
        subtitle={
          selectedInvItem
            ? `${selectedInvItem.party_name} · Issued ${formatShortDate(selectedInvItem.issue_date)}`
            : undefined
        }
      >
        {invDetailLoading ? <LoadingState message="Loading invoice & payment allocations..." /> : null}
        {invDetailError ? (
          <ErrorState
            title="Could not load invoice details"
            message={invDetailError}
            onRetry={selectedInvItem ? () => openInvoice(selectedInvItem) : undefined}
          />
        ) : null}
        {invDetail ? (
          <div className="space-y-4 text-sm">
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950">
                <p className="text-xs text-slate-500">Invoice total</p>
                <p className="mt-0.5 text-lg font-semibold">
                  {formatINR(parseDecimal(invDetail.total_amount), true)}
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950">
                <p className="text-xs text-slate-500">
                  Open balance (as of {formatShortDate(invDetail.as_of)})
                </p>
                <p className="mt-0.5 text-lg font-semibold">
                  {formatINR(parseDecimal(invDetail.open_balance), true)}
                </p>
              </div>
            </div>
            <div className="space-y-1 rounded-lg border border-slate-200 p-3 text-xs text-slate-600 dark:border-slate-800 dark:text-slate-300">
              <p>
                <strong>Allocated paid (≤ as-of):</strong>{" "}
                {formatINR(parseDecimal(invDetail.paid_amount), true)}
              </p>
              <p>
                <strong>Due date:</strong>{" "}
                {invDetail.due_date ? formatShortDate(invDetail.due_date) : "No due date recorded"}
              </p>
              <p>
                <strong>Ageing bucket:</strong> {formatBucket(invDetail.aging_bucket)}
                {invDetail.days_past_due !== null ? ` (${invDetail.days_past_due} days past due)` : ""}
              </p>
              {invDetail.linked_sale_number ? (
                <p>
                  <strong>Linked sale:</strong> {invDetail.linked_sale_number}
                </p>
              ) : null}
              {invDetail.linked_po_number ? (
                <p>
                  <strong>Linked PO:</strong> {invDetail.linked_po_number}
                </p>
              ) : null}
              {invDetail.reference_note ? (
                <p>
                  <strong>Note:</strong> {invDetail.reference_note}
                </p>
              ) : null}
            </div>

            {invDetail.lines.length > 0 ? (
              <div className="space-y-1.5">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Invoice Lines
                </p>
                {invDetail.lines.map((line) => (
                  <div
                    key={line.line_number}
                    className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
                  >
                    <div>
                      <p className="font-medium">{line.description}</p>
                      <p className="text-slate-500">
                        {line.sku ? `${line.sku} · ` : ""}
                        {line.quantity} × {formatINR(parseDecimal(line.unit_price), true)}
                      </p>
                    </div>
                    <span className="font-semibold tabular-nums">
                      {formatINR(parseDecimal(line.line_total), true)}
                    </span>
                  </div>
                ))}
              </div>
            ) : null}

            <div className="space-y-1.5">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Payment Allocations (≤ {formatShortDate(invDetail.as_of)})
              </p>
              {invDetail.allocations.length === 0 ? (
                <p className="text-xs text-slate-500">No payments allocated on or before this date.</p>
              ) : (
                invDetail.allocations.map((alloc) => (
                  <div
                    key={`${alloc.payment_id}-${alloc.payment_ref}`}
                    className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
                  >
                    <div>
                      <p className="font-mono font-medium">{alloc.payment_ref}</p>
                      <p className="text-slate-500">
                        {formatShortDate(alloc.payment_date)} · {alloc.method}
                      </p>
                    </div>
                    <span className="font-semibold text-emerald-700 tabular-nums dark:text-emerald-400">
                      {formatINR(parseDecimal(alloc.amount_allocated), true)}
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>
        ) : null}
      </Drawer>

      {/* Transaction detail drawer */}
      <Drawer
        open={selectedTxItem !== null}
        onClose={() => setSelectedTxItem(null)}
        title={selectedTxItem?.reference ?? "Transaction detail"}
        subtitle={
          selectedTxItem
            ? `${selectedTxItem.category} · ${formatShortDate(selectedTxItem.date)}`
            : undefined
        }
      >
        {txDetailLoading ? <LoadingState message="Loading source transaction record..." /> : null}
        {txDetailError ? (
          <ErrorState
            title="Could not load transaction details"
            message={txDetailError}
            onRetry={selectedTxItem ? () => openTransaction(selectedTxItem) : undefined}
          />
        ) : null}
        {txDetail ? (
          <div className="space-y-4 text-sm">
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950">
                <p className="text-xs text-slate-500">Amount</p>
                <p className="mt-0.5 text-lg font-semibold">
                  {formatINR(parseDecimal(txDetail.amount), true)}
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950">
                <p className="text-xs text-slate-500">Payment status</p>
                <p className="mt-0.5 font-medium capitalize">{txDetail.payment_status}</p>
              </div>
            </div>
            {txDetail.source === "sale" && txDetail.status !== "cancelled" ? (
              <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                <p className="text-xs text-slate-500">COGS at sale (weighted-avg recorded cost)</p>
                <p className="mt-0.5 font-medium">
                  {txDetail.cogs === null
                    ? "Incomplete (missing unit cost)"
                    : formatINR(parseDecimal(txDetail.cogs), true)}
                </p>
                {txDetail.linked_refund_of_sale_number ? (
                  <p className="mt-1 text-xs text-amber-700 dark:text-amber-300">
                    Refund of original sale: <span className="font-mono">{txDetail.linked_refund_of_sale_number}</span>
                  </p>
                ) : null}
              </div>
            ) : null}
            <div className="space-y-1 rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
              <p>
                <strong>Rule treatment:</strong> {txDetail.operating_flag}
              </p>
              {txDetail.party_name ? (
                <p>
                  <strong>Customer:</strong> {txDetail.party_name}
                </p>
              ) : null}
              {txDetail.branch_code ? (
                <p>
                  <strong>Branch:</strong> {txDetail.branch_code}
                </p>
              ) : null}
              {txDetail.linked_financial_transaction_ref ? (
                <p>
                  <strong>Linked ledger tx:</strong>{" "}
                  <span className="font-mono">{txDetail.linked_financial_transaction_ref}</span>
                </p>
              ) : null}
              <p className="text-slate-500">{txDetail.description}</p>
              <p className="text-slate-400">
                Source: {txDetail.source_type} ({txDetail.source_ref ?? "synthetic"}) · Definition:{" "}
                {txDetail.definition_version}
              </p>
            </div>

            {txDetail.lines.length > 0 ? (
              <div className="space-y-1.5">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Sale Line Items
                </p>
                {txDetail.lines.map((line) => (
                  <div
                    key={line.line_number}
                    className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
                  >
                    <div>
                      <p className="font-medium">
                        {line.product_name}{" "}
                        <span className="font-mono text-slate-400">({line.sku})</span>
                      </p>
                      <p className="text-slate-500">
                        {line.quantity} × {formatINR(parseDecimal(line.unit_price), true)}
                        {parseDecimal(line.discount) ? ` − disc ${formatINR(parseDecimal(line.discount), true)}` : ""}
                        {" · "}cost:{" "}
                        {line.unit_cost_at_sale === null
                          ? "Incomplete"
                          : `₹${line.unit_cost_at_sale}`}
                      </p>
                    </div>
                    <span className="font-semibold tabular-nums">
                      {formatINR(parseDecimal(line.line_net), true)}
                    </span>
                  </div>
                ))}
              </div>
            ) : null}
          </div>
        ) : null}
      </Drawer>
    </div>
  );
}
