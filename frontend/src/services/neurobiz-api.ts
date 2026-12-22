/**
 * Live FastAPI client adapter for NeuroBiz (`P08`, `fin-defs-v1` + `inv-defs-v1`).
 *
 * Reuses period mapping and `parseDecimal()` from `finance-api.ts` so ProfitPilot
 * and NeuroBiz always request identical half-open intervals. Never falls back to
 * hardcoded demo values on error.
 */

import { getApiBaseUrl } from "@/lib/api";
import {
  FINANCE_PERIOD_OPTIONS,
  SYNTHETIC_REFERENCE_DATE,
  parseDecimal,
  resolveFinancePeriod,
} from "@/services/finance-api";
import type { DateRange } from "@/types/finance";
import type {
  NeuroBizActivityResponse,
  NeuroBizSummaryResponse,
  NeuroBizTopProductsResponse,
  NeuroBizTrendsResponse,
} from "@/types/neurobiz";

export {
  FINANCE_PERIOD_OPTIONS as NEUROBIZ_PERIOD_OPTIONS,
  SYNTHETIC_REFERENCE_DATE,
  parseDecimal,
  resolveFinancePeriod as resolveNeuroBizPeriod,
};

export class NeuroBizApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "NeuroBizApiError";
    this.status = status;
    this.code = code;
  }
}

async function fetchNeuroBizJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const url = `${getApiBaseUrl()}${path}`;
  const response = await fetch(url, {
    method: "GET",
    headers: { Accept: "application/json" },
    cache: "no-store",
    signal,
  });

  if (!response.ok) {
    let code = "HTTP_ERROR";
    let message = `NeuroBiz API responded with HTTP ${response.status}.`;
    try {
      const body = (await response.json()) as {
        error?: { code?: string; message?: string };
      };
      if (body?.error?.code) code = body.error.code;
      if (body?.error?.message) message = body.error.message;
    } catch {
      // Keep generic HTTP error message.
    }
    throw new NeuroBizApiError(response.status, code, message);
  }

  return (await response.json()) as T;
}

export function fetchNeuroBizSummary(
  range: DateRange,
  asOf: string = SYNTHETIC_REFERENCE_DATE,
  signal?: AbortSignal
): Promise<NeuroBizSummaryResponse> {
  const q = new URLSearchParams({ start: range.start, end: range.end, as_of: asOf });
  return fetchNeuroBizJson<NeuroBizSummaryResponse>(`/neurobiz/summary?${q.toString()}`, signal);
}

export function fetchNeuroBizTrends(
  range: DateRange,
  asOf: string = SYNTHETIC_REFERENCE_DATE,
  signal?: AbortSignal
): Promise<NeuroBizTrendsResponse> {
  const q = new URLSearchParams({ start: range.start, end: range.end, as_of: asOf });
  return fetchNeuroBizJson<NeuroBizTrendsResponse>(`/neurobiz/trends?${q.toString()}`, signal);
}

export function fetchNeuroBizTopProducts(
  range: DateRange,
  limit = 6,
  signal?: AbortSignal
): Promise<NeuroBizTopProductsResponse> {
  const q = new URLSearchParams({ start: range.start, end: range.end, limit: String(limit) });
  return fetchNeuroBizJson<NeuroBizTopProductsResponse>(
    `/neurobiz/top-products?${q.toString()}`,
    signal
  );
}

export function fetchNeuroBizActivity(
  limit = 8,
  asOf: string = SYNTHETIC_REFERENCE_DATE,
  signal?: AbortSignal
): Promise<NeuroBizActivityResponse> {
  const q = new URLSearchParams({ limit: String(limit), as_of: asOf });
  return fetchNeuroBizJson<NeuroBizActivityResponse>(`/neurobiz/activity?${q.toString()}`, signal);
}
