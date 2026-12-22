import { describe, expect, it } from "vitest";
import {
  DEMO_CUSTOMERS,
  DEMO_FORECAST_EXAMPLES,
  DEMO_INVOICES,
  DEMO_PRODUCTS,
  DEMO_PURCHASE_ORDERS,
  DEMO_SALES,
  DEMO_SCENARIOS_INITIAL,
  DEMO_STOCK_MOVEMENTS,
  DEMO_SUPPLIERS,
} from "@/data/demo/bluebird";
import {
  computeInventorySummary,
  computeMonthlySeries,
  computeProductBalances,
  runDecisionScenario,
  runDigitalTwinProjection,
} from "@/data/demo/transforms";
import {
  getNeuroBizSnapshot,
  getProfitPilotSnapshot,
  getPulseDemoExamples,
  getSupplyIQSnapshot,
} from "@/services/demo-data";

describe("shared Bluebird Stationers demo dataset consistency", () => {
  it("matches revenue, COGS, operating expenses, and net profit between NeuroBiz and ProfitPilot", () => {
    const nb = getNeuroBizSnapshot("12m");
    const pp = getProfitPilotSnapshot("12m");
    expect(nb.summary.revenue).toBe(pp.summary.revenue);
    expect(nb.summary.cogs).toBe(pp.summary.cogs);
    expect(nb.summary.operatingExpenses).toBe(pp.summary.operatingExpenses);
    expect(nb.summary.netProfitPreTax).toBe(pp.summary.netProfitPreTax);
  });

  it("matches inventory valuation and alert counts between NeuroBiz and SupplyIQ", () => {
    const nb = getNeuroBizSnapshot("12m");
    const sq = getSupplyIQSnapshot();
    expect(nb.inventory.knownValuation).toBe(sq.summary.knownValuation);
    expect(nb.inventory.lowStockCount).toBe(sq.summary.lowStockCount);
    expect(nb.inventory.stockoutCount).toBe(sq.summary.stockoutCount);
  });

  it("reproduces the docs BB-PEN-001 worked example and planted inventory edge cases", () => {
    const balances = computeProductBalances();
    const pen = balances.find((b) => b.sku === "BB-PEN-001");
    expect(pen?.onHand).toBe(42);
    expect(pen?.avgCost).toBeCloseTo(77.8571, 3);
    expect(pen?.inventoryValue).toBeCloseTo(3270, 0);
    expect(pen?.stockStatus).toBe("low_stock");

    const ink = balances.find((b) => b.sku === "BB-INK-030");
    expect(ink?.onHand).toBe(0);
    expect(ink?.stockStatus).toBe("stockout");

    const dead = balances.find((b) => b.sku === "BB-CRT-088");
    expect(dead?.stockStatus).toBe("dead_stock");

    const missing = balances.find((b) => b.sku === "BB-SPC-021");
    expect(missing?.avgCost).toBeNull();
    expect(missing?.inventoryValue).toBeNull();
    expect(missing?.stockStatus).toBe("incomplete_cost");
    expect(computeInventorySummary().incompleteValuationCount).toBe(1);
  });

  it("maintains valid supplier foreign keys on every product", () => {
    const supplierIds = new Set(DEMO_SUPPLIERS.map((s) => s.id));
    for (const product of DEMO_PRODUCTS) {
      expect(supplierIds.has(product.supplierId)).toBe(true);
    }
  });

  it("marks all Nexora Pulse examples explicitly as illustrative and not evaluated", () => {
    const pulse = getPulseDemoExamples();
    expect(pulse.dataMode).toBe("illustrative_example");
    for (const s of pulse.series) {
      expect(s.statusLabel).toBe("Illustrative Example Only — Not Evaluated");
    }
  });

  it("runs DecisionOS and Digital Twin projections deterministically", () => {
    const first = runDecisionScenario(DEMO_SCENARIOS_INITIAL[0]!);
    const second = runDecisionScenario(DEMO_SCENARIOS_INITIAL[0]!);
    expect(first).toEqual(second);

    const twin = runDigitalTwinProjection({
      quarters: 6,
      quarterlyGrowthPct: 4,
      costInflationPct: 2,
      efficiencyGainPct: 1,
    });
    expect(twin).toHaveLength(6);
  });

  it("derives Nexora Pulse historical revenue points from the shared Bluebird dataset", () => {
    const pulse = getPulseDemoExamples();
    const revSeries = pulse.series.find((s) => s.id === "fc-rev");
    const historical = revSeries?.points.filter((p) => p.actual !== undefined) ?? [];
    const expected = computeMonthlySeries("6m").map((r) => ({ period: r.month, actual: r.revenue }));
    expect(historical).toEqual(expected);
  });

  it("keeps product, customer, and supplier IDs referentially consistent across all modules", () => {
    const skuSet = new Set(DEMO_PRODUCTS.map((p) => p.sku));
    const customerSet = new Set(DEMO_CUSTOMERS.map((c) => c.id));
    const supplierSet = new Set(DEMO_SUPPLIERS.map((s) => s.id));

    for (const s of DEMO_SALES) {
      expect(customerSet.has(s.customerId)).toBe(true);
      for (const line of s.lines) {
        expect(skuSet.has(line.sku)).toBe(true);
      }
    }
    for (const m of DEMO_STOCK_MOVEMENTS) {
      expect(skuSet.has(m.sku)).toBe(true);
    }
    for (const po of DEMO_PURCHASE_ORDERS) {
      expect(skuSet.has(po.sku)).toBe(true);
      expect(supplierSet.has(po.supplierId)).toBe(true);
    }
    for (const inv of DEMO_INVOICES) {
      expect(customerSet.has(inv.partyId) || supplierSet.has(inv.partyId)).toBe(true);
    }
    for (const f of DEMO_FORECAST_EXAMPLES) {
      if (f.sku) expect(skuSet.has(f.sku)).toBe(true);
    }
  });

  it("keeps weighted-average cost unchanged after sales (BB-NBK-014)", () => {
    const balances = computeProductBalances();
    const nbk = balances.find((b) => b.sku === "BB-NBK-014");
    expect(nbk?.onHand).toBe(44);
    expect(nbk?.avgCost).toBe(42);
    expect(nbk?.stockStatus).toBe("low_stock");
  });
});
