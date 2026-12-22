import { afterEach, describe, expect, it, vi } from "vitest";
import {
  NeuroBizApiError,
  SYNTHETIC_REFERENCE_DATE,
  fetchNeuroBizSummary,
  resolveNeuroBizPeriod,
} from "@/services/neurobiz-api";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("NeuroBiz API adapter (P08)", () => {
  it("shares exact half-open period definitions with ProfitPilot", () => {
    expect(SYNTHETIC_REFERENCE_DATE).toBe("2026-10-31");
    expect(resolveNeuroBizPeriod("all")).toEqual({
      start: "2025-01-01",
      end: "2026-11-01",
    });
    expect(resolveNeuroBizPeriod("current_month")).toEqual({
      start: "2026-10-01",
      end: "2026-11-01",
    });
    expect(resolveNeuroBizPeriod("ytd")).toEqual({
      start: "2026-01-01",
      end: "2026-11-01",
    });
  });

  it("parses consolidated summary payload preserving incomplete valuation null", async () => {
    const sample = {
      period: {
        start: "2025-01-01",
        end_exclusive: "2026-11-01",
        timezone: "Asia/Kolkata",
        reference_date: "2026-10-31",
        system_current_date: "2026-12-21",
      },
      inventory_as_of: "2026-10-31",
      reference_date: "2026-10-31",
      system_current_date: "2026-12-21",
      date_semantics_note: "Financials are period-based; inventory is point-in-time.",
      workspace_name: "Bluebird Stationers (Synthetic Demo)",
      is_synthetic: true,
      data_source: "postgresql_synthetic",
      definition_versions: { finance: "fin-defs-v1", inventory: "inv-defs-v1" },
      currency: "INR",
      financials: {
        status: "complete",
        incomplete_reasons: [],
        revenue: "4215292.50",
        cogs: "2871791.01",
        gross_profit: "1343501.49",
        gross_margin_pct: "31.87",
        operating_expenses: "1271083.70",
        non_operating_expenses_excluded: "138000.00",
        net_profit_pre_tax: "72417.79",
        net_margin_pct: "1.72",
        refunds_subtracted: "660.00",
        cancelled_sales_excluded: "20037.00",
        cash_in: "4175121.25",
        cash_out: "1405233.70",
        net_cash_movement: "2769887.55",
        receivables_open: "73100.00",
        receivables_overdue: "66900.00",
        payables_open: "31600.00",
        payables_overdue: "3200.00",
        comparison: {
          previous_start: "2023-03-01",
          previous_end_exclusive: "2025-01-01",
          current_revenue: "4215292.50",
          previous_revenue: "0.00",
          revenue_delta: "4215292.50",
          revenue_change_pct: null,
          previous_net_profit_pre_tax: "0.00",
          net_profit_delta: "72417.79",
        },
      },
      inventory: {
        as_of: "2026-10-31",
        status: "incomplete",
        total_skus: 13,
        total_units_on_hand: "604.000",
        total_units_on_order: "105.000",
        known_valuation: "58717.00",
        complete_valuation: null,
        incomplete_valuation_count: 1,
        incomplete_skus: ["BB-SPC-021"],
        low_stock_count: 2,
        stockout_count: 1,
        dead_stock_count: 2,
        new_item_count: 1,
        no_reorder_count: 1,
        open_purchase_order_value: "10300.00",
        dead_stock_days: 90,
        cache_in_sync: true,
        incomplete_reason: "Missing cost on BB-SPC-021.",
      },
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

    const res = await fetchNeuroBizSummary({ start: "2025-01-01", end: "2026-11-01" });
    expect(res.financials.revenue).toBe("4215292.50");
    expect(res.inventory.complete_valuation).toBeNull();
    expect(res.definition_versions).toEqual({ finance: "fin-defs-v1", inventory: "inv-defs-v1" });
  });

  it("throws NeuroBizApiError instead of falling back to demo data", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: {
              code: "VALIDATION_ERROR",
              message: "Invalid reporting period",
              details: {},
            },
          }),
          { status: 422, headers: { "Content-Type": "application/json" } }
        )
      )
    );

    await expect(
      fetchNeuroBizSummary({ start: "2026-10-10", end: "2026-10-10" })
    ).rejects.toThrowError(NeuroBizApiError);
  });
});
