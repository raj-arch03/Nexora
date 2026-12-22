import type { HealthResponse } from "@/types/api";

const DEFAULT_API_BASE_URL = "http://localhost:8000/api/v1";

/** Return the configured FastAPI base URL (without trailing slash). */
export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  const base = configured && configured.length > 0 ? configured : DEFAULT_API_BASE_URL;
  return base.replace(/\/+$/, "");
}

/**
 * Fetch live backend liveness and PostgreSQL status from GET /api/v1/health.
 * Never returns fake data when the backend is offline.
 */
export async function fetchBackendHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const url = `${getApiBaseUrl()}/health`;
  const response = await fetch(url, {
    method: "GET",
    headers: { Accept: "application/json" },
    cache: "no-store",
    signal,
  });

  if (!response.ok) {
    throw new Error(`Health endpoint responded with HTTP ${response.status}.`);
  }

  return (await response.json()) as HealthResponse;
}
