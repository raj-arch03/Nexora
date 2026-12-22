/**
 * Shared TypeScript types matching backend `/api/v1/neurobiz/*` Pydantic schemas (`P08`).
 *
 * Reuses `PeriodInfo`, `IncompleteReason`, `PeriodComparisonInfo`, `MonthlyCashFlowPoint`,
 * and `TransactionListItem` from `types/finance.ts` so field definitions stay single-sourced.
 */

import type {
  IncompleteReason,
  MonthlyCashFlowPoint,
  PeriodComparisonInfo,
  PeriodInfo,
  TransactionListItem,
} from "@/types/finance";

export interface DefinitionVersions {
  finance: string;
  inventory: string;
}

export interface ConsolidatedFinanceMetrics {
  status: "complete" | "incomplete";
  incomplete_reasons: IncompleteReason[];
  revenue: string | null;
  cogs: string | null;
  gross_profit: string | null;
  gross_margin_pct: string | null;
  operating_expenses: string | null;
  non_operating_expenses_excluded: string | null;
  net_profit_pre_tax: string | null;
  net_margin_pct: string | null;
  refunds_subtracted: string | null;
  cancelled_sales_excluded: string | null;
  cash_in: string | null;
  cash_out: string | null;
  net_cash_movement: string | null;
  receivables_open: string;
  receivables_overdue: string;
  payables_open: string;
  payables_overdue: string;
  comparison: PeriodComparisonInfo;
}

export interface ConsolidatedInventoryMetrics {
  as_of: string;
  status: "complete" | "incomplete";
  total_skus: number;
  total_units_on_hand: string;
  total_units_on_order: string;
  known_valuation: string;
  complete_valuation: string | null;
  incomplete_valuation_count: number;
  incomplete_skus: string[];
  low_stock_count: number;
  stockout_count: number;
  dead_stock_count: number;
  new_item_count: number;
  no_reorder_count: number;
  open_purchase_order_value: string;
  dead_stock_days: number;
  cache_in_sync: boolean | null;
  incomplete_reason: string | null;
}

export interface NeuroBizSummaryResponse {
  period: PeriodInfo;
  inventory_as_of: string;
  reference_date: string;
  system_current_date: string;
  date_semantics_note: string;
  workspace_name: string;
  is_synthetic: boolean;
  data_source: "postgresql_synthetic";
  definition_versions: DefinitionVersions;
  currency: "INR";
  financials: ConsolidatedFinanceMetrics;
  inventory: ConsolidatedInventoryMetrics;
}

export interface NeuroBizTrendsResponse {
  period: PeriodInfo;
  as_of: string;
  data_source: "postgresql_synthetic";
  definition_version: string;
  currency: "INR";
  totals: Record<string, string>;
  monthly: MonthlyCashFlowPoint[];
}

export interface TopProductItem {
  sku: string;
  name: string;
  revenue: string;
  units: string;
  share_of_revenue_pct: string | null;
}

export interface NeuroBizTopProductsResponse {
  period: PeriodInfo;
  data_source: "postgresql_synthetic";
  definition_version: string;
  currency: "INR";
  total_period_revenue: string;
  items: TopProductItem[];
}

export interface NeuroBizActivityResponse {
  as_of: string;
  reference_date: string;
  system_current_date: string;
  data_source: "postgresql_synthetic";
  definition_version: string;
  currency: "INR";
  note: string;
  items: TransactionListItem[];
}
