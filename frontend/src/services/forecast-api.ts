/**
 * Live FastAPI client adapter for Nexora Pulse forecasting (`P09`).
 *
 * Zero hardcoded fallback predictions: network or HTTP failures throw `ForecastApiError`.
 */

import { getApiBaseUrl } from "@/lib/api";
import type {
  ForecastComparisonResponse,
  ForecastRunDetailResponse,
  ForecastSummaryResponse,
  SeriesForecastResponse,
} from "@/types/forecasts";

export function parseForecastDecimal(value: string | null | undefined): number | null {
  if (value === null || value === undefined || value.trim() === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

export class ForecastApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ForecastApiError";
    this.status = status;
    this.code = code;
  }
}

async function fetchForecastJson<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  const url = `${getApiBaseUrl()}${path}`;
  const response = await fetch(url, {
    method: options?.method ?? "GET",
    headers: { Accept: "application/json", ...options?.headers },
    cache: "no-store",
    signal: options?.signal,
  });

  if (!response.ok) {
    let code = "HTTP_ERROR";
    let message = `Forecast API responded with HTTP ${response.status}.`;
    try {
      const body = (await response.json()) as {
        error?: { code?: string; message?: string };
      };
      if (body?.error?.code) code = body.error.code;
      if (body?.error?.message) message = body.error.message;
    } catch {
      // Keep generic HTTP error message.
    }
    throw new ForecastApiError(response.status, code, message);
  }

  return (await response.json()) as T;
}

export function fetchForecastSummary(
  runId?: string,
  signal?: AbortSignal
): Promise<ForecastSummaryResponse> {
  const q = runId ? `?${new URLSearchParams({ run_id: runId }).toString()}` : "";
  return fetchForecastJson<ForecastSummaryResponse>(`/forecasts/summary${q}`, { signal });
}

export function fetchRevenueForecast(
  horizon: number,
  runId?: string,
  signal?: AbortSignal
): Promise<SeriesForecastResponse> {
  const params = new URLSearchParams({ horizon: String(horizon) });
  if (runId) params.set("run_id", runId);
  return fetchForecastJson<SeriesForecastResponse>(`/forecasts/revenue?${params.toString()}`, {
    signal,
  });
}

export function fetchDemandForecast(
  sku: string,
  horizon: number,
  runId?: string,
  signal?: AbortSignal
): Promise<SeriesForecastResponse> {
  const params = new URLSearchParams({ horizon: String(horizon) });
  if (runId) params.set("run_id", runId);
  return fetchForecastJson<SeriesForecastResponse>(
    `/forecasts/demand/${encodeURIComponent(sku)}?${params.toString()}`,
    { signal }
  );
}

export function fetchForecastComparison(
  runId?: string,
  signal?: AbortSignal
): Promise<ForecastComparisonResponse> {
  const q = runId ? `?${new URLSearchParams({ run_id: runId }).toString()}` : "";
  return fetchForecastJson<ForecastComparisonResponse>(`/forecasts/comparison${q}`, { signal });
}

export function triggerForecastRun(
  horizon = 6,
  asOf?: string
): Promise<ForecastRunDetailResponse> {
  const params = new URLSearchParams({ horizon: String(horizon) });
  if (asOf) params.set("as_of", asOf);
  return fetchForecastJson<ForecastRunDetailResponse>(`/forecasts/run?${params.toString()}`, {
    method: "POST",
  });
}
