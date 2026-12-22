/**
 * Thin replaceable data-adapter layer for P03 demonstration modules.
 *
 * In P06–P09, the four integrated modules (ProfitPilot, SupplyIQ, NeuroBiz,
 * Nexora Pulse) swap these synchronous demo adapters for FastAPI REST calls
 * without rewriting page or chart components.
 */

import {
  DEMO_APPROVALS,
  DEMO_AUDIT_RECORDS,
  DEMO_BRANCHES,
  DEMO_CONNECTORS,
  DEMO_DEPARTMENTS,
  DEMO_EXPENSES,
  DEMO_FORECAST_EXAMPLES,
  DEMO_GOVERNANCE_REVIEWS,
  DEMO_IMPORT_HISTORY,
  DEMO_IMPORT_PREVIEW_ROWS,
  DEMO_INVOICES,
  DEMO_ORG,
  DEMO_PURCHASE_ORDERS,
  DEMO_RECONCILIATION,
  DEMO_SALES,
  DEMO_SCENARIOS_INITIAL,
  DEMO_STOCK_MOVEMENTS,
  DEMO_SUPPLIERS,
  DEMO_WORKFLOWS,
  DEMO_WORKFLOW_RUNS,
} from "@/data/demo/bluebird";
import {
  computeCustomerMetrics,
  computeFinanceSummary,
  computeInventorySummary,
  computeMonthlySeries,
  computeTopProducts,
  filterExpensesByMonths,
  filterSalesByMonths,
  getMonthsForPeriod,
  runDecisionScenario,
  runDigitalTwinProjection,
} from "@/data/demo/transforms";
import type { CustomerMetricRow, MonthlyMetricRow, ProductBalanceRow } from "@/data/demo/transforms";
import type { ForecastExampleSeries, PeriodKey } from "@/types/demo";

export type { CustomerMetricRow, MonthlyMetricRow, ProductBalanceRow };
export { runDecisionScenario, runDigitalTwinProjection };

export function getWorkspaceMeta() {
  return DEMO_ORG;
}

export function getNeuroBizSnapshot(period: PeriodKey) {
  return {
    dataMode: "demo" as const,
    meta: DEMO_ORG,
    summary: computeFinanceSummary(period),
    monthly: computeMonthlySeries(period),
    inventory: computeInventorySummary(),
    topProducts: computeTopProducts(period, 6),
    recentSales: [...DEMO_SALES]
      .sort((a, b) => b.date.localeCompare(a.date))
      .slice(0, 6),
    recentExpenses: [...DEMO_EXPENSES]
      .sort((a, b) => b.date.localeCompare(a.date))
      .slice(0, 4),
  };
}

export function getProfitPilotSnapshot(period: PeriodKey) {
  const months = getMonthsForPeriod(period);
  return {
    dataMode: "demo" as const,
    meta: DEMO_ORG,
    summary: computeFinanceSummary(period),
    monthly: computeMonthlySeries(period),
    sales: filterSalesByMonths(DEMO_SALES, months).sort((a, b) => b.date.localeCompare(a.date)),
    expenses: filterExpensesByMonths(DEMO_EXPENSES, months).sort((a, b) =>
      b.date.localeCompare(a.date)
    ),
    invoices: [...DEMO_INVOICES].sort((a, b) => b.issueDate.localeCompare(a.issueDate)),
  };
}

export function getSupplyIQSnapshot() {
  return {
    dataMode: "demo" as const,
    meta: DEMO_ORG,
    summary: computeInventorySummary(),
    movements: [...DEMO_STOCK_MOVEMENTS].sort((a, b) => b.date.localeCompare(a.date)),
    purchaseOrders: [...DEMO_PURCHASE_ORDERS].sort((a, b) => b.orderDate.localeCompare(a.orderDate)),
    suppliers: DEMO_SUPPLIERS,
  };
}

export function getPulseDemoExamples(): {
  dataMode: "illustrative_example";
  meta: typeof DEMO_ORG;
  series: ForecastExampleSeries[];
} {
  // Derive historical revenue points directly from the shared Bluebird dataset
  // so Pulse matches NeuroBiz and ProfitPilot exactly. Only future points remain illustrative.
  const recent6m = computeMonthlySeries("6m");
  const series: ForecastExampleSeries[] = DEMO_FORECAST_EXAMPLES.map((example) => {
    if (example.id !== "fc-rev") return example;
    const futurePoints = example.points.filter((p) => p.actual === undefined);
    const historicalPoints = recent6m.map((row) => ({
      period: row.month,
      actual: row.revenue,
    }));
    return {
      ...example,
      notes: [
        "Historical revenue points (last 6 months) come directly from the shared Bluebird Stationers synthetic dataset and match NeuroBiz & ProfitPilot.",
        "Future forecast curves and shaded bands are hand-constructed illustrative UI examples — NO model has been trained or evaluated yet.",
        "Real seasonal naive baseline and Statsmodels ETS (Holt-Winters) runs with computed MAE/RMSE/WAPE start in milestone P09.",
      ],
      points: [...historicalPoints, ...futurePoints],
    };
  });

  return {
    dataMode: "illustrative_example" as const,
    meta: DEMO_ORG,
    series,
  };
}

export function getSentinelDemoData() {
  return {
    dataMode: "demo" as const,
    items: DEMO_RECONCILIATION,
  };
}

export function getCustomerIQDemoData() {
  return {
    dataMode: "demo" as const,
    meta: DEMO_ORG,
    customers: computeCustomerMetrics(),
    sales: DEMO_SALES,
  };
}

export function getDecisionOSInitialScenarios() {
  return DEMO_SCENARIOS_INITIAL;
}

export function getOrgMindDemoData() {
  return {
    dataMode: "demo" as const,
    departments: DEMO_DEPARTMENTS,
    branches: DEMO_BRANCHES,
    sales: DEMO_SALES,
    expenses: DEMO_EXPENSES,
  };
}

export function getConnectDemoData() {
  return {
    dataMode: "demo" as const,
    previewRows: DEMO_IMPORT_PREVIEW_ROWS,
    history: DEMO_IMPORT_HISTORY,
    connectors: DEMO_CONNECTORS,
  };
}

export function getAutomateDemoData() {
  return {
    dataMode: "demo" as const,
    workflows: DEMO_WORKFLOWS,
    approvals: DEMO_APPROVALS,
    runs: DEMO_WORKFLOW_RUNS,
  };
}

export function getShieldDemoData() {
  return {
    dataMode: "demo" as const,
    audits: DEMO_AUDIT_RECORDS,
    reviews: DEMO_GOVERNANCE_REVIEWS,
  };
}
