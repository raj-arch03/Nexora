import { afterEach, describe, expect, it, vi } from "vitest";
import {
  FinanceApiError,
  SYNTHETIC_REFERENCE_DATE,
  fetchFinanceSummary,
  parseDecimal,
  resolveFinancePeriod,
} from "@/services/finance-api";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("ProfitPilot finance API adapter (P06)", () => {
  it("maps every period selector key to half-open intervals anchored to 2026-10-31", () => {
    expect(SYNTHETIC_REFERENCE_DATE).toBe("2026-10-31");
    expect(resolveFinancePeriod("current_month")).toEqual({
      start: "2026-10-01",
      end: "2026-11-01",
    });
    expect(resolveFinancePeriod("previous_month")).toEqual({
      start: "2026-09-01",
      end: "2026-10-01",
    });
    expect(resolveFinancePeriod("3m")).toEqual({
      start: "2026-08-01",
      end: "2026-11-01",
    });
    expect(resolveFinancePeriod("6m")).toEqual({
      start: "2026-05-01",
      end: "2026-11-01",
    });
    expect(resolveFinancePeriod("ytd")).toEqual({
      start: "2026-01-01",
      end: "2026-11-01",
    });
    expect(resolveFinancePeriod("12m")).toEqual({
      start: "2025-11-01",
      end: "2026-11-01",
    });
    expect(resolveFinancePeriod("all")).toEqual({
      start: "2025-01-01",
      end: "2026-11-01",
    });
    expect(
      resolveFinancePeriod("custom", { start: "2026-03-01", end: "2026-04-01" })
    ).toEqual({
      start: "2026-03-01",
      end: "2026-04-01",
    });
  });

  it("parses exact decimal strings without turning null into zero", () => {
    expect(parseDecimal("4215292.50")).toBe(4215292.5);
    expect(parseDecimal("0.00")).toBe(0);
    expect(parseDecimal(null)).toBeNull();
    expect(parseDecimal(undefined)).toBeNull();
    expect(parseDecimal("")).toBeNull();
  });

  it("parses expected summary payload shape and keeps string precision", async () => {
    const sample = {
      period: {
        start: "2025-01-01",
        end_exclusive: "2026-11-01",
        timezone: "Asia/Kolkata",
        reference_date: "2026-10-31",
        system_current_date: "2026-12-21",
      },
      currency: "INR",
      data_source: "postgresql_synthetic",
      workspace_name: "Bluebird Stationers (Synthetic Demo)",
      is_synthetic: true,
      definition_version: "fin-defs-v1",
      as_of: "2026-10-31",
      status: "incomplete",
      incomplete_reasons: [
        { metric: "cogs", reason: "missing_unit_cost_at_sale", count: 1 },
      ],
      metrics: {
        revenue: "120.00",
        cogs: null,
        gross_profit: null,
        gross_margin_pct: null,
        operating_expenses: "0.00",
        non_operating_expenses_excluded: "0.00",
        net_profit_pre_tax: null,
        net_margin_pct: null,
        refunds_subtracted: "0.00",
        cancelled_sales_excluded: "0.00",
        cash_in: "0.00",
        cash_out: "0.00",
        net_cash_movement: "0.00",
        unpaid_recorded_amount: "0.00",
        invoice_payments_in: "0.00",
        invoice_payments_out: "0.00",
      },
      receivables_open: "73100.00",
      receivables_overdue: "66900.00",
      payables_open: "31600.00",
      payables_overdue: "3200.00",
      comparison: {
        previous_start: "2023-03-01",
        previous_end_exclusive: "2025-01-01",
        current_revenue: "120.00",
        previous_revenue: "0.00",
        revenue_delta: "120.00",
        revenue_change_pct: null,
        previous_net_profit_pre_tax: "0.00",
        net_profit_delta: null,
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

    const res = await fetchFinanceSummary({ start: "2025-01-01", end: "2026-11-01" });
    expect(res.definition_version).toBe("fin-defs-v1");
    expect(res.status).toBe("incomplete");
    expect(res.metrics.cogs).toBeNull();
    expect(res.metrics.revenue).toBe("120.00");
    expect(res.comparison.revenue_change_pct).toBeNull();
  });

  it("throws FinanceApiError instead of falling back to hardcoded numbers", async () => {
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
      fetchFinanceSummary({ start: "2026-10-15", end: "2026-10-15" })
    ).rejects.toThrowError(FinanceApiError);
  });
});
