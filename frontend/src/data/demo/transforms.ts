import {
  DEMO_CUSTOMERS,
  DEMO_EXPENSES,
  DEMO_INVOICES,
  DEMO_MONTHS,
  DEMO_ORG,
  DEMO_PRODUCTS,
  DEMO_PURCHASE_ORDERS,
  DEMO_SALES,
  DEMO_STOCK_MOVEMENTS,
  DEMO_SUPPLIERS,
} from "@/data/demo/bluebird";
import { formatMonthLabel, round2, round4 } from "@/lib/format";
import type { Customer, Expense, PeriodKey, Sale, ScenarioInput } from "@/types/demo";

export interface MonthlyMetricRow {
  month: string;
  label: string;
  revenue: number;
  cogs: number;
  grossProfit: number;
  operatingExpenses: number;
  netProfit: number;
  cashIn: number;
  cashOut: number;
  netCashFlow: number;
}

export interface FinanceSummary {
  revenue: number;
  cogs: number;
  grossProfit: number;
  grossMarginPct: number | null;
  operatingExpenses: number;
  nonOperatingOutflows: number;
  netProfitPreTax: number;
  netMarginPct: number | null;
  cashIn: number;
  cashOut: number;
  netCashFlow: number;
  receivablesOpen: number;
  payablesOpen: number;
  receivablesOverdue: number;
  payablesOverdue: number;
  monthsIncluded: number;
}

export interface ProductBalanceRow {
  sku: string;
  name: string;
  category: string;
  supplierId: string;
  supplierName: string;
  unitPrice: number | null;
  reorderLevel: number | null;
  onHand: number;
  onOrder: number;
  avgCost: number | null;
  inventoryValue: number | null;
  stockStatus: "stockout" | "low_stock" | "dead_stock" | "no_reorder" | "incomplete_cost" | "healthy";
  lastSaleDate: string | null;
}

export interface CustomerMetricRow {
  customer: Customer;
  ordersCount: number;
  revenueTotal: number;
  grossProfit: number;
  avgOrderValue: number;
  lastOrderDate: string | null;
  recencyDays: number | null;
}

export function getMonthsForPeriod(period: PeriodKey): string[] {
  if (period === "3m") return DEMO_MONTHS.slice(-3);
  if (period === "6m") return DEMO_MONTHS.slice(-6);
  if (period === "12m") return DEMO_MONTHS.slice(-12);
  return [...DEMO_MONTHS];
}

export function filterSalesByMonths(sales: Sale[], months: string[]): Sale[] {
  const allowed = new Set(months);
  return sales.filter((s) => allowed.has(s.month));
}

export function filterExpensesByMonths(expenses: Expense[], months: string[]): Expense[] {
  const allowed = new Set(months);
  return expenses.filter((e) => allowed.has(e.month));
}

/**
 * Compute monthly P&L + cash-flow rows strictly from DEMO_SALES and DEMO_EXPENSES.
 * Follows fin-defs-v1 conventions: cancelled sales excluded, refunds subtracted,
 * operating expenses exclude Tax Payment and Owner Withdrawal.
 */
export function computeMonthlySeries(period: PeriodKey = "12m"): MonthlyMetricRow[] {
  const months = getMonthsForPeriod(period);
  return months.map((month) => {
    const mSales = DEMO_SALES.filter((s) => s.month === month && s.status !== "cancelled");
    const mExpenses = DEMO_EXPENSES.filter((e) => e.month === month);

    const revenue = round2(mSales.reduce((sum, s) => sum + s.netTotal, 0));
    const cogs = round2(mSales.reduce((sum, s) => sum + (s.cogsTotal ?? 0), 0));
    const grossProfit = round2(revenue - cogs);
    const operatingExpenses = round2(
      mExpenses.filter((e) => e.isOperating).reduce((sum, e) => sum + e.amount, 0)
    );
    const netProfit = round2(grossProfit - operatingExpenses);

    // Cash movement approximation from paid sales & paid expenses (demo adapter only)
    const cashIn = round2(
      mSales.reduce((sum, s) => {
        if (s.paymentStatus === "paid") return sum + s.netTotal;
        if (s.paymentStatus === "partial") return sum + s.netTotal * 0.5;
        return sum;
      }, 0)
    );
    const cashOut = round2(
      mExpenses.filter((e) => e.paymentStatus === "paid").reduce((sum, e) => sum + e.amount, 0) +
        cogs * 0.85
    );

    return {
      month,
      label: formatMonthLabel(month),
      revenue,
      cogs,
      grossProfit,
      operatingExpenses,
      netProfit,
      cashIn,
      cashOut,
      netCashFlow: round2(cashIn - cashOut),
    };
  });
}

export function computeFinanceSummary(period: PeriodKey = "12m"): FinanceSummary {
  const monthly = computeMonthlySeries(period);
  const months = getMonthsForPeriod(period);
  const nonOperatingOutflows = round2(
    filterExpensesByMonths(DEMO_EXPENSES, months)
      .filter((e) => !e.isOperating)
      .reduce((sum, e) => sum + e.amount, 0)
  );

  const revenue = round2(monthly.reduce((sum, r) => sum + r.revenue, 0));
  const cogs = round2(monthly.reduce((sum, r) => sum + r.cogs, 0));
  const grossProfit = round2(revenue - cogs);
  const operatingExpenses = round2(monthly.reduce((sum, r) => sum + r.operatingExpenses, 0));
  const netProfitPreTax = round2(grossProfit - operatingExpenses);
  const cashIn = round2(monthly.reduce((sum, r) => sum + r.cashIn, 0));
  const cashOut = round2(monthly.reduce((sum, r) => sum + r.cashOut, 0));

  const asOf = DEMO_ORG.asOfDate;
  const openReceivables = DEMO_INVOICES.filter(
    (inv) => inv.direction === "sales" && inv.status === "open" && inv.totalAmount > inv.paidAmount
  );
  const openPayables = DEMO_INVOICES.filter(
    (inv) =>
      inv.direction === "purchase" && inv.status === "open" && inv.totalAmount > inv.paidAmount
  );

  const receivablesOpen = round2(
    openReceivables.reduce((sum, inv) => sum + (inv.totalAmount - inv.paidAmount), 0)
  );
  const payablesOpen = round2(
    openPayables.reduce((sum, inv) => sum + (inv.totalAmount - inv.paidAmount), 0)
  );
  const receivablesOverdue = round2(
    openReceivables
      .filter((inv) => inv.dueDate !== null && inv.dueDate < asOf)
      .reduce((sum, inv) => sum + (inv.totalAmount - inv.paidAmount), 0)
  );
  const payablesOverdue = round2(
    openPayables
      .filter((inv) => inv.dueDate !== null && inv.dueDate < asOf)
      .reduce((sum, inv) => sum + (inv.totalAmount - inv.paidAmount), 0)
  );

  return {
    revenue,
    cogs,
    grossProfit,
    grossMarginPct: revenue > 0 ? round2((grossProfit / revenue) * 100) : null,
    operatingExpenses,
    nonOperatingOutflows,
    netProfitPreTax,
    netMarginPct: revenue > 0 ? round2((netProfitPreTax / revenue) * 100) : null,
    cashIn,
    cashOut,
    netCashFlow: round2(cashIn - cashOut),
    receivablesOpen,
    payablesOpen,
    receivablesOverdue,
    payablesOverdue,
    monthsIncluded: months.length,
  };
}

/**
 * Compute weighted-average cost & on-hand balances directly from DEMO_STOCK_MOVEMENTS
 * following inv-defs-v1 (sales do not change average; missing cost -> null/incomplete).
 */
export function computeProductBalances(): ProductBalanceRow[] {
  const supplierMap = new Map(DEMO_SUPPLIERS.map((s) => [s.id, s.name]));
  const asOfMs = new Date(`${DEMO_ORG.asOfDate}T00:00:00`).getTime();

  return DEMO_PRODUCTS.map((product) => {
    const moves = [...DEMO_STOCK_MOVEMENTS]
      .filter((m) => m.sku === product.sku)
      .sort((a, b) => a.date.localeCompare(b.date) || a.id.localeCompare(b.id));

    let qty: number = 0;
    let avgCost: number | null = null;
    let hasMissingCost = false;

    for (const m of moves) {
      if (m.type === "opening" || m.type === "purchase_receipt") {
        if (m.unitCost === null) {
          hasMissingCost = true;
        } else {
          const prevVal: number = qty * (avgCost ?? 0);
          const nextQty: number = qty + m.quantitySigned;
          avgCost = nextQty > 0 ? round4((prevVal + m.quantitySigned * m.unitCost) / nextQty) : null;
        }
        qty += m.quantitySigned;
      } else {
        qty += m.quantitySigned;
      }
    }

    const onOrder = DEMO_PURCHASE_ORDERS.filter(
      (po) => po.sku === product.sku && (po.status === "ordered" || po.status === "partially_received")
    ).reduce((sum, po) => sum + (po.quantityOrdered - po.quantityReceived), 0);

    const lastSale = [...moves]
      .filter((m) => m.type === "sale")
      .sort((a, b) => b.date.localeCompare(a.date))[0];
    const lastSaleDate = lastSale?.date ?? null;
    const daysSinceSale = lastSaleDate
      ? Math.floor((asOfMs - new Date(`${lastSaleDate}T00:00:00`).getTime()) / 86400000)
      : null;

    let stockStatus: ProductBalanceRow["stockStatus"] = "healthy";
    if (hasMissingCost || avgCost === null) {
      stockStatus = "incomplete_cost";
    } else if (qty <= 0) {
      stockStatus = "stockout";
    } else if (product.reorderLevel === null) {
      stockStatus = "no_reorder";
    } else if (qty < product.reorderLevel) {
      stockStatus = "low_stock";
    } else if (daysSinceSale !== null && daysSinceSale > 90) {
      stockStatus = "dead_stock";
    }

    return {
      sku: product.sku,
      name: product.name,
      category: product.category,
      supplierId: product.supplierId,
      supplierName: supplierMap.get(product.supplierId) ?? product.supplierId,
      unitPrice: product.unitPrice,
      reorderLevel: product.reorderLevel,
      onHand: round2(qty),
      onOrder: round2(onOrder),
      avgCost: hasMissingCost ? null : avgCost,
      inventoryValue: hasMissingCost || avgCost === null ? null : round2(qty * avgCost),
      stockStatus,
      lastSaleDate,
    };
  });
}

export function computeInventorySummary() {
  const balances = computeProductBalances();
  const knownValuation = round2(
    balances.reduce((sum, row) => sum + (row.inventoryValue ?? 0), 0)
  );
  return {
    balances,
    totalSkus: balances.length,
    totalUnitsOnHand: round2(balances.reduce((sum, r) => sum + r.onHand, 0)),
    totalUnitsOnOrder: round2(balances.reduce((sum, r) => sum + r.onOrder, 0)),
    knownValuation,
    incompleteValuationCount: balances.filter((r) => r.inventoryValue === null).length,
    lowStockCount: balances.filter((r) => r.stockStatus === "low_stock").length,
    stockoutCount: balances.filter((r) => r.stockStatus === "stockout").length,
    deadStockCount: balances.filter((r) => r.stockStatus === "dead_stock").length,
    openPurchaseOrderValue: round2(
      DEMO_PURCHASE_ORDERS.filter(
        (po) => po.status === "ordered" || po.status === "partially_received"
      ).reduce((sum, po) => sum + po.totalAmount, 0)
    ),
  };
}

export function computeTopProducts(period: PeriodKey = "12m", limit = 6) {
  const months = getMonthsForPeriod(period);
  const sales = filterSalesByMonths(DEMO_SALES, months).filter((s) => s.status !== "cancelled");
  const map = new Map<string, { sku: string; name: string; revenue: number; units: number }>();
  const productMap = new Map(DEMO_PRODUCTS.map((p) => [p.sku, p.name]));

  for (const sale of sales) {
    const mult = sale.status === "refund" ? -1 : 1;
    for (const line of sale.lines) {
      const existing = map.get(line.sku) ?? {
        sku: line.sku,
        name: productMap.get(line.sku) ?? line.sku,
        revenue: 0,
        units: 0,
      };
      existing.revenue += line.lineNet * mult;
      existing.units += line.quantity * mult;
      map.set(line.sku, existing);
    }
  }

  return [...map.values()]
    .map((item) => ({ ...item, revenue: round2(item.revenue) }))
    .sort((a, b) => b.revenue - a.revenue)
    .slice(0, limit);
}

export function computeCustomerMetrics(): CustomerMetricRow[] {
  const asOfMs = new Date(`${DEMO_ORG.asOfDate}T00:00:00`).getTime();
  return DEMO_CUSTOMERS.map((customer) => {
    const custSales = DEMO_SALES.filter(
      (s) => s.customerId === customer.id && s.status !== "cancelled"
    );
    const revenueTotal = round2(custSales.reduce((sum, s) => sum + s.netTotal, 0));
    const cogsTotal = round2(custSales.reduce((sum, s) => sum + (s.cogsTotal ?? 0), 0));
    const completed = custSales.filter((s) => s.status === "completed");
    const lastSale = [...completed].sort((a, b) => b.date.localeCompare(a.date))[0];
    const lastOrderDate = lastSale?.date ?? null;
    const recencyDays = lastOrderDate
      ? Math.floor((asOfMs - new Date(`${lastOrderDate}T00:00:00`).getTime()) / 86400000)
      : null;

    return {
      customer,
      ordersCount: completed.length,
      revenueTotal,
      grossProfit: round2(revenueTotal - cogsTotal),
      avgOrderValue: completed.length > 0 ? round2(revenueTotal / completed.length) : 0,
      lastOrderDate,
      recencyDays,
    };
  }).sort((a, b) => b.revenueTotal - a.revenueTotal);
}

/**
 * Deterministic browser-only scenario calculation based on latest 12-month monthly average.
 * Never writes to PostgreSQL.
 */
export function runDecisionScenario(input: ScenarioInput) {
  const base = computeFinanceSummary("12m");
  const baseMonthlyRev = round2(base.revenue / base.monthsIncluded);
  const baseMonthlyCogs = round2(base.cogs / base.monthsIncluded);
  const baseMonthlyOpEx = round2(base.operatingExpenses / base.monthsIncluded);
  const baseMonthlyGross = round2(baseMonthlyRev - baseMonthlyCogs);
  const baseMonthlyNet = round2(baseMonthlyGross - baseMonthlyOpEx);

  const volFactor = 1 + input.demandVolumeChangePct / 100;
  const priceFactor = 1 + input.priceChangePct / 100;
  const costFactor = 1 + input.supplierCostChangePct / 100;

  const altRevenue = round2(baseMonthlyRev * volFactor * priceFactor);
  const altCogs = round2(baseMonthlyCogs * volFactor * costFactor);
  const altOpEx = round2(baseMonthlyOpEx + input.monthlyOverheadDelta);
  const altGross = round2(altRevenue - altCogs);
  const altNet = round2(altGross - altOpEx);

  return {
    baseline: {
      revenue: baseMonthlyRev,
      cogs: baseMonthlyCogs,
      grossProfit: baseMonthlyGross,
      operatingExpenses: baseMonthlyOpEx,
      netProfit: baseMonthlyNet,
      grossMarginPct: baseMonthlyRev > 0 ? round2((baseMonthlyGross / baseMonthlyRev) * 100) : 0,
    },
    alternative: {
      revenue: altRevenue,
      cogs: altCogs,
      grossProfit: altGross,
      operatingExpenses: altOpEx,
      netProfit: altNet,
      grossMarginPct: altRevenue > 0 ? round2((altGross / altRevenue) * 100) : 0,
    },
    deltaNetProfit: round2(altNet - baseMonthlyNet),
    deltaRevenue: round2(altRevenue - baseMonthlyRev),
  };
}

/** Multi-quarter illustrative projection for the Business Digital Twin concept preview. */
export function runDigitalTwinProjection(params: {
  quarters: number;
  quarterlyGrowthPct: number;
  costInflationPct: number;
  efficiencyGainPct: number;
}) {
  const base = computeFinanceSummary("12m");
  const baseQuarterlyRev = (base.revenue / base.monthsIncluded) * 3;
  const baseQuarterlyCogs = (base.cogs / base.monthsIncluded) * 3;
  const baseQuarterlyOpEx = (base.operatingExpenses / base.monthsIncluded) * 3;

  const rows = [];
  for (let q = 1; q <= params.quarters; q += 1) {
    const baseRev = round2(baseQuarterlyRev * Math.pow(1.015, q));
    const baseNet = round2(baseRev - baseQuarterlyCogs * Math.pow(1.012, q) - baseQuarterlyOpEx);

    const simRev = round2(baseQuarterlyRev * Math.pow(1 + params.quarterlyGrowthPct / 100, q));
    const simCogs = round2(baseQuarterlyCogs * Math.pow(1 + params.costInflationPct / 100, q));
    const simOpEx = round2(
      baseQuarterlyOpEx * Math.pow(1 - params.efficiencyGainPct / 100, Math.min(q, 4))
    );
    const simNet = round2(simRev - simCogs - simOpEx);

    rows.push({
      quarter: `Q${q}`,
      baselineRevenue: baseRev,
      simulatedRevenue: simRev,
      baselineNet: baseNet,
      simulatedNet: simNet,
    });
  }
  return rows;
}
