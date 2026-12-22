/**
 * Live FastAPI client adapter for SupplyIQ (`P07`, `inv-defs-v1`).
 *
 * Rules:
 * - Zero hardcoded business fallbacks: network or HTTP failures throw `InventoryApiError`.
 * - Monetary / cost / quantity fields remain exact decimal strings from FastAPI and are
 *   parsed strictly at display / Recharts boundaries via `parseInvDecimal()`.
 * - Default snapshot date is anchored to `SYNTHETIC_INVENTORY_REFERENCE_DATE` (`2026-10-31`).
 */

import { getApiBaseUrl } from "@/lib/api";
import type {
  InventoryAgingResponse,
  InventoryAlertsResponse,
  InventorySummaryResponse,
  InventoryValuationResponse,
  ProductDetailResponse,
  ProductListResponse,
  PurchaseOrderListResponse,
  StockMovementListResponse,
} from "@/types/inventory";

export const SYNTHETIC_INVENTORY_REFERENCE_DATE = "2026-10-31";

export function parseInvDecimal(value: string | null | undefined): number | null {
  if (value === null || value === undefined || value.trim() === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

export class InventoryApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "InventoryApiError";
    this.status = status;
    this.code = code;
  }
}

async function fetchInventoryJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const url = `${getApiBaseUrl()}${path}`;
  const response = await fetch(url, {
    method: "GET",
    headers: { Accept: "application/json" },
    cache: "no-store",
    signal,
  });

  if (!response.ok) {
    let code = "HTTP_ERROR";
    let message = `Inventory API responded with HTTP ${response.status}.`;
    try {
      const body = (await response.json()) as {
        error?: { code?: string; message?: string };
      };
      if (body?.error?.code) code = body.error.code;
      if (body?.error?.message) message = body.error.message;
    } catch {
      // Keep HTTP error fallback message.
    }
    throw new InventoryApiError(response.status, code, message);
  }

  return (await response.json()) as T;
}

export function fetchInventorySummary(
  asOf: string = SYNTHETIC_INVENTORY_REFERENCE_DATE,
  signal?: AbortSignal
): Promise<InventorySummaryResponse> {
  const q = new URLSearchParams({ as_of: asOf });
  return fetchInventoryJson<InventorySummaryResponse>(`/inventory/summary?${q.toString()}`, signal);
}

export function fetchInventoryProducts(
  params: {
    asOf?: string;
    search?: string;
    category?: string;
    status?: string;
    page?: number;
    pageSize?: number;
  },
  signal?: AbortSignal
): Promise<ProductListResponse> {
  const q = new URLSearchParams({
    as_of: params.asOf ?? SYNTHETIC_INVENTORY_REFERENCE_DATE,
    page: String(params.page ?? 1),
    page_size: String(params.pageSize ?? 50),
  });
  if (params.search?.trim()) q.set("search", params.search.trim());
  if (params.category && params.category !== "all") q.set("category", params.category);
  if (params.status && params.status !== "all") q.set("status", params.status);
  return fetchInventoryJson<ProductListResponse>(`/inventory/products?${q.toString()}`, signal);
}

export function fetchProductDetail(
  identifier: string,
  asOf: string = SYNTHETIC_INVENTORY_REFERENCE_DATE,
  signal?: AbortSignal
): Promise<ProductDetailResponse> {
  const q = new URLSearchParams({ as_of: asOf });
  return fetchInventoryJson<ProductDetailResponse>(
    `/inventory/products/${encodeURIComponent(identifier)}?${q.toString()}`,
    signal
  );
}

export function fetchStockMovements(
  params: {
    asOf?: string;
    sku?: string;
    movementType?: string;
    search?: string;
    page?: number;
    pageSize?: number;
  },
  signal?: AbortSignal
): Promise<StockMovementListResponse> {
  const q = new URLSearchParams({
    as_of: params.asOf ?? SYNTHETIC_INVENTORY_REFERENCE_DATE,
    page: String(params.page ?? 1),
    page_size: String(params.pageSize ?? 100),
  });
  if (params.sku?.trim()) q.set("sku", params.sku.trim());
  if (params.movementType && params.movementType !== "all") {
    q.set("movement_type", params.movementType);
  }
  if (params.search?.trim()) q.set("search", params.search.trim());
  return fetchInventoryJson<StockMovementListResponse>(
    `/inventory/stock-movements?${q.toString()}`,
    signal
  );
}

export function fetchPurchaseOrders(
  params: {
    asOf?: string;
    sku?: string;
    status?: string;
    page?: number;
    pageSize?: number;
  },
  signal?: AbortSignal
): Promise<PurchaseOrderListResponse> {
  const q = new URLSearchParams({
    as_of: params.asOf ?? SYNTHETIC_INVENTORY_REFERENCE_DATE,
    page: String(params.page ?? 1),
    page_size: String(params.pageSize ?? 100),
  });
  if (params.sku?.trim()) q.set("sku", params.sku.trim());
  if (params.status && params.status !== "all") q.set("status", params.status);
  return fetchInventoryJson<PurchaseOrderListResponse>(
    `/inventory/purchase-orders?${q.toString()}`,
    signal
  );
}

export function fetchInventoryAlerts(
  asOf: string = SYNTHETIC_INVENTORY_REFERENCE_DATE,
  signal?: AbortSignal
): Promise<InventoryAlertsResponse> {
  const q = new URLSearchParams({ as_of: asOf });
  return fetchInventoryJson<InventoryAlertsResponse>(`/inventory/alerts?${q.toString()}`, signal);
}

export function fetchInventoryAging(
  asOf: string = SYNTHETIC_INVENTORY_REFERENCE_DATE,
  signal?: AbortSignal
): Promise<InventoryAgingResponse> {
  const q = new URLSearchParams({ as_of: asOf });
  return fetchInventoryJson<InventoryAgingResponse>(`/inventory/aging?${q.toString()}`, signal);
}

export function fetchInventoryValuation(
  asOf: string = SYNTHETIC_INVENTORY_REFERENCE_DATE,
  signal?: AbortSignal
): Promise<InventoryValuationResponse> {
  const q = new URLSearchParams({ as_of: asOf });
  return fetchInventoryJson<InventoryValuationResponse>(
    `/inventory/valuation?${q.toString()}`,
    signal
  );
}
