import { afterEach, describe, expect, it, vi } from "vitest";
import {
  ForecastApiError,
  fetchRevenueForecast,
  parseForecastDecimal,
} from "@/services/forecast-api";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Nexora Pulse forecast API adapter (P09)", () => {
  it("keeps null metrics as null instead of coercing to zero", () => {
    expect(parseForecastDecimal("1234.50")).toBe(1234.5);
    expect(parseForecastDecimal("0.00")).toBe(0);
    expect(parseForecastDecimal(null)).toBeNull();
    expect(parseForecastDecimal(undefined)).toBeNull();
  });

  it("parses insufficient_data response faithfully", async () => {
    const sample = {
      run_id: "00000000-0000-0000-0000-000000000001",
      generated_at: "2026-12-21T02:20:00Z",
      target_metric: "demand",
      sku: "BB-NEW-050",
      label: "Neon Gel Highlighter (New Launch) (BB-NEW-050)",
      unit: "units",
      horizon: 6,
      data_from: "2026-10-01",
      data_through: "2026-10-31",
      reference_date: "2026-10-31",
      system_current_date: "2026-12-21",
      dataset_version: "bluebird-v1.0.0",
      definition_version: "inv-defs-v1",
      observation_count: 1,
      status: "insufficient_data",
      data_quality: {},
      historical_points: [{ period: "2026-10", value: "0.000", is_zero_sales_month: true }],
      models: [],
      limitations: ["Only 1 month(s) available."],
      data_source: "postgresql_synthetic",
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

    const res = await fetchRevenueForecast(6);
    expect(res.status).toBe("insufficient_data");
    expect(res.models).toEqual([]);
  });

  it("throws ForecastApiError instead of substituting hardcoded forecasts", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: {
              code: "NOT_FOUND",
              message: "No forecast runs recorded yet.",
              details: {},
            },
          }),
          { status: 404, headers: { "Content-Type": "application/json" } }
        )
      )
    );

    await expect(fetchRevenueForecast(6)).rejects.toThrowError(ForecastApiError);
  });
});
