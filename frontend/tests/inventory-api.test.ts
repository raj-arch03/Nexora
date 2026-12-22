import { afterEach, describe, expect, it, vi } from "vitest";
import {
  InventoryApiError,
  SYNTHETIC_INVENTORY_REFERENCE_DATE,
  fetchInventorySummary,
  parseInvDecimal,
} from "@/services/inventory-api";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("SupplyIQ inventory API adapter (P07)", () => {
  it("anchors default snapshot date to 2026-10-31", () => {
    expect(SYNTHETIC_INVENTORY_REFERENCE_DATE).toBe("2026-10-31");
  });

  it("preserves null for missing costs instead of coercing to zero", () => {
    expect(parseInvDecimal("58717.00")).toBe(58717);
    expect(parseInvDecimal("77.8571")).toBe(77.8571);
    expect(parseInvDecimal("0.000")).toBe(0);
    expect(parseInvDecimal(null)).toBeNull();
    expect(parseInvDecimal(undefined)).toBeNull();
    expect(parseInvDecimal("")).toBeNull();
  });

  it("parses incomplete inventory summary payload faithfully", async () => {
    const sample = {
      as_of: "2026-10-31",
      reference_date: "2026-10-31",
      system_current_date: "2026-12-21",
      workspace_name: "Bluebird Stationers (Synthetic Demo)",
      is_synthetic: true,
      data_source: "postgresql_synthetic",
      definition_version: "inv-defs-v1",
      costing_method: "weighted_average",
      dead_stock_days: 90,
      currency: "INR",
      status: "incomplete",
      total_skus: 13,
      total_units_on_hand: "604.000",
      total_units_available: "604.000",
      total_units_on_order: "105.000",
      known_valuation: "58717.00",
      complete_valuation: null,
      incomplete_valuation_count: 1,
      incomplete_skus: ["BB-SPC-021"],
      stockout_count: 1,
      low_stock_count: 2,
      dead_stock_count: 2,
      new_item_count: 1,
      no_reorder_count: 1,
      open_purchase_order_value: "10300.00",
      movement_totals: {
        opening_qty: "3477.000",
        receipts_qty: "0.000",
        issues_qty: "0.000",
        returns_qty: "0.000",
        adjustments_qty: "0.000",
        closing_qty: "604.000",
      },
      cache_in_sync: true,
      incomplete_reason: "Missing unit cost on 1 SKU(s): BB-SPC-021.",
    };

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify(sample), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      )
    );

    const res = await fetchInventorySummary("2026-10-31");
    expect(res.status).toBe("incomplete");
    expect(res.complete_valuation).toBeNull();
    expect(res.known_valuation).toBe("58717.00");
    expect(res.incomplete_skus).toEqual(["BB-SPC-021"]);
    expect(res.cache_in_sync).toBe(true);
  });

  it("throws InventoryApiError instead of returning hardcoded fallback data", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: {
              code: "NOT_FOUND",
              message: "Product not found.",
              details: {},
            },
          }),
          { status: 404, headers: { "Content-Type": "application/json" } }
        )
      )
    );

    await expect(fetchInventorySummary("2026-10-31")).rejects.toThrowError(InventoryApiError);
  });
});
