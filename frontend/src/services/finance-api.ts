/**
 * Live FastAPI client adapter for ProfitPilot (`P06`, `fin-defs-v1`).
 *
 * Rules:
 * - Zero hardcoded business fallbacks: network or HTTP failures throw cleanly.
 * - Monetary fields remain exact decimal strings from FastAPI and are converted
 *   only at the display / Recharts boundary via `parseDecimal()`.
 * - Default reporting periods are anchored to the documented synthetic dataset
 *   reference date (`2026-10-31`) rather than the computer's wall clock.
 */

import { getApiBaseUrl } from "@/lib/api";
import type {
  AgingListResponse,
  CashFlowResponse,
  DateRange,
  FinancePeriodKey,
  FinanceSummaryResponse,
  InvoiceDetailResponse,
  InvoiceListResponse,
  TransactionDetailResponse,
  TransactionListResponse,
} from "@/types/finance";

export const SYNTHETIC_REFERENCE_DATE = "2026-10-31";
export const DATASET_START_DATE = "2025-01-01";
export const DATASET_END_EXCLUSIVE = "2026-11-01";

export const FINANCE_PERIOD_OPTIONS: Array<{ value: FinancePeriodKey; label: string }> = [
  { value: "current_month", label: "Current month (Oct 2026)" },
  { value: "previous_month", label: "Previous month (Sep 2026)" },
  { value: "3m", label: "Last 3 months" },
  { value: "6m", label: "Last 6 months" },
  { value: "ytd", label: "Year to date (2026)" },
  { value: "12m", label: "Last 12 months" },
  { value: "all", label: "All 22 months" },
  { value: "custom", label: "Custom range" },
];

/** Map a ProfitPilot period selector key to a half-open [start, end) date range. */
export function resolveFinancePeriod(
  key: FinancePeriodKey,
  customRange?: DateRange
): DateRange {
  switch (key) {
    case "current_month":
      return { start: "2026-10-01", end: "2026-11-01" };
    case "previous_month":
      return { start: "2026-09-01", end: "2026-10-01" };
    case "3m":
      return { start: "2026-08-01", end: "2026-11-01" };
    case "6m":
      return { start: "2026-05-01", end: "2026-11-01" };
    case "ytd":
      return { start: "2026-01-01", end: "2026-11-01" };
    case "12m":
      return { start: "2025-11-01", end: "2026-11-01" };
    case "all":
      return { start: DATASET_START_DATE, end: DATASET_END_EXCLUSIVE };
    case "custom":
      return customRange ?? { start: "2026-10-01", end: "2026-11-01" };
  }
}

/** Parse a backend decimal string strictly for chart / formatter display. Never treats null as 0. */
export function parseDecimal(value: string | null | undefined): number | null {
  if (value === null || value === undefined || value.trim() === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

export class FinanceApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "FinanceApiError";
    this.status = status;
    this.code = code;
  }
}

async function fetchFinanceJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const url = `${getApiBaseUrl()}${path}`;
  const response = await fetch(url, {
    method: "GET",
    headers: { Accept: "application/json" },
    cache: "no-store",
    signal,
  });

  if (!response.ok) {
    let code = "HTTP_ERROR";
    let message = `Finance API responded with HTTP ${response.status}.`;
    try {
      const body = (await response.json()) as {
        error?: { code?: string; message?: string };
      };
      if (body?.error?.code) code = body.error.code;
      if (body?.error?.message) message = body.error.message;
    } catch {
      // Keep generic HTTP error message when body is non-JSON.
    }
    throw new FinanceApiError(response.status, code, message);
  }

  return (await response.json()) as T;
}

export function fetchFinanceSummary(
  range: DateRange,
  asOf: string = SYNTHETIC_REFERENCE_DATE,
  signal?: AbortSignal
): Promise<FinanceSummaryResponse> {
  const q = new URLSearchParams({ start: range.start, end: range.end, as_of: asOf });
  return fetchFinanceJson<FinanceSummaryResponse>(`/finance/summary?${q.toString()}`, signal);
}

export function fetchCashFlow(
  range: DateRange,
  asOf: string = SYNTHETIC_REFERENCE_DATE,
  signal?: AbortSignal
): Promise<CashFlowResponse> {
  const q = new URLSearchParams({ start: range.start, end: range.end, as_of: asOf });
  return fetchFinanceJson<CashFlowResponse>(`/finance/cash-flow?${q.toString()}`, signal);
}

export function fetchTransactions(
  params: {
    range: DateRange;
    kind?: "all" | "sale" | "expense";
    search?: string;
    page?: number;
    pageSize?: number;
  },
  signal?: AbortSignal
): Promise<TransactionListResponse> {
  const q = new URLSearchParams({
    start: params.range.start,
    end: params.range.end,
    kind: params.kind ?? "all",
    page: String(params.page ?? 1),
    page_size: String(params.pageSize ?? 50),
  });
  if (params.search?.trim()) {
    q.set("search", params.search.trim());
  }
  return fetchFinanceJson<TransactionListResponse>(`/finance/transactions?${q.toString()}`, signal);
}

export function fetchTransactionDetail(
  source: "sale" | "expense",
  id: string,
  signal?: AbortSignal
): Promise<TransactionDetailResponse> {
  return fetchFinanceJson<TransactionDetailResponse>(
    `/finance/transactions/${source}/${encodeURIComponent(id)}`,
    signal
  );
}

export function fetchReceivables(
  asOf: string = SYNTHETIC_REFERENCE_DATE,
  signal?: AbortSignal
): Promise<AgingListResponse> {
  const q = new URLSearchParams({ as_of: asOf });
  return fetchFinanceJson<AgingListResponse>(`/finance/receivables?${q.toString()}`, signal);
}

export function fetchPayables(
  asOf: string = SYNTHETIC_REFERENCE_DATE,
  signal?: AbortSignal
): Promise<AgingListResponse> {
  const q = new URLSearchParams({ as_of: asOf });
  return fetchFinanceJson<AgingListResponse>(`/finance/payables?${q.toString()}`, signal);
}

export function fetchInvoices(
  params: {
    direction?: "all" | "sales" | "purchase";
    asOf?: string;
    includePaid?: boolean;
    includeCancelled?: boolean;
    page?: number;
    pageSize?: number;
  },
  signal?: AbortSignal
): Promise<InvoiceListResponse> {
  const q = new URLSearchParams({
    direction: params.direction ?? "all",
    as_of: params.asOf ?? SYNTHETIC_REFERENCE_DATE,
    include_paid: String(params.includePaid ?? true),
    include_cancelled: String(params.includeCancelled ?? false),
    page: String(params.page ?? 1),
    page_size: String(params.pageSize ?? 50),
  });
  return fetchFinanceJson<InvoiceListResponse>(`/finance/invoices?${q.toString()}`, signal);
}

export function fetchInvoiceDetail(
  invoiceId: string,
  asOf: string = SYNTHETIC_REFERENCE_DATE,
  signal?: AbortSignal
): Promise<InvoiceDetailResponse> {
  const q = new URLSearchParams({ as_of: asOf });
  return fetchFinanceJson<InvoiceDetailResponse>(
    `/finance/invoices/${encodeURIComponent(invoiceId)}?${q.toString()}`,
    signal
  );
}
