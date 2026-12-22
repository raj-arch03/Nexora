/**
 * Shared TypeScript types matching backend `/api/v1/finance/*` Pydantic schemas (`P06`).
 *
 * Monetary fields are exact decimal strings (e.g. "4215292.50") — never JSON numbers.
 * Quantities are 3-decimal strings. Parse to JS `number` strictly at Recharts / display boundaries.
 */

export type FinancePeriodKey =
  | "current_month"
  | "previous_month"
  | "3m"
  | "6m"
  | "ytd"
  | "12m"
  | "all"
  | "custom";

export interface DateRange {
  start: string; // inclusive YYYY-MM-DD
  end: string; // exclusive YYYY-MM-DD
}

export interface PeriodInfo {
  start: string;
  end_exclusive: string;
  timezone: string;
  reference_date: string;
  system_current_date: string;
}

export interface IncompleteReason {
  metric: string;
  reason: string;
  count: number;
}

export interface PeriodComparisonInfo {
  previous_start: string;
  previous_end_exclusive: string;
  current_revenue: string;
  previous_revenue: string;
  revenue_delta: string;
  revenue_change_pct: string | null;
  previous_net_profit_pre_tax: string | null;
  net_profit_delta: string | null;
}

export interface FinanceSummaryMetrics {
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
  unpaid_recorded_amount: string | null;
  invoice_payments_in: string | null;
  invoice_payments_out: string | null;
}

export interface FinanceSummaryResponse {
  period: PeriodInfo;
  currency: "INR";
  data_source: "postgresql_synthetic";
  workspace_name: string;
  is_synthetic: boolean;
  definition_version: string;
  as_of: string;
  status: "complete" | "incomplete";
  incomplete_reasons: IncompleteReason[];
  metrics: FinanceSummaryMetrics;
  receivables_open: string;
  receivables_overdue: string;
  payables_open: string;
  payables_overdue: string;
  comparison: PeriodComparisonInfo;
}

export interface MonthlyCashFlowPoint {
  month: string;
  start: string;
  end_exclusive: string;
  status: "complete" | "incomplete";
  revenue: string;
  cogs: string | null;
  gross_profit: string | null;
  operating_expenses: string;
  net_profit_pre_tax: string | null;
  cash_in: string;
  cash_out: string;
  net_cash_flow: string;
}

export interface CashFlowResponse {
  period: PeriodInfo;
  currency: "INR";
  data_source: "postgresql_synthetic";
  definition_version: string;
  as_of: string;
  totals: Record<string, string>;
  monthly: MonthlyCashFlowPoint[];
}

export interface TransactionListItem {
  id: string;
  source: "sale" | "expense";
  date: string;
  reference: string;
  category: string;
  status: string;
  payment_status: string;
  operating_flag: string;
  amount: string;
  cogs: string | null;
  cost_status: "complete" | "incomplete" | null;
  detail: string;
  branch_code: string | null;
}

export interface TransactionListResponse {
  period: PeriodInfo;
  currency: "INR";
  data_source: "postgresql_synthetic";
  definition_version: string;
  page: number;
  page_size: number;
  total: number;
  items: TransactionListItem[];
}

export interface SaleDetailLine {
  line_number: number;
  sku: string;
  product_name: string;
  quantity: string;
  unit_price: string;
  discount: string;
  line_net: string;
  tax_amount: string;
  unit_cost_at_sale: string | null;
}

export interface TransactionDetailResponse {
  id: string;
  source: "sale" | "expense";
  reference: string;
  date: string;
  status: string;
  payment_status: string;
  operating_flag: string;
  category: string;
  branch_code: string | null;
  party_name: string | null;
  currency: "INR";
  amount: string;
  tax_amount: string | null;
  cogs: string | null;
  cost_status: "complete" | "incomplete" | null;
  description: string;
  source_type: string;
  source_ref: string | null;
  linked_refund_of_sale_number: string | null;
  linked_financial_transaction_ref: string | null;
  lines: SaleDetailLine[];
  definition_version: string;
  data_source: "postgresql_synthetic";
}

export interface OpenInvoiceItem {
  invoice_id: string;
  invoice_number: string;
  direction: "sales" | "purchase";
  party_id: string;
  party_name: string;
  issue_date: string;
  due_date: string | null;
  total_amount: string;
  paid_amount: string;
  open_balance: string;
  days_past_due: number | null;
  aging_bucket: string;
  status: string;
  currency: "INR";
  reference_note: string | null;
}

export interface AgingListResponse {
  direction: "receivables" | "payables";
  as_of: string;
  reference_date: string;
  system_current_date: string;
  aging_source: "pg_view_current_date" | "historical_as_of_allocations";
  currency: "INR";
  data_source: "postgresql_synthetic";
  definition_version: string;
  total_open: string;
  overdue_total: string;
  by_bucket: Record<string, string>;
  items: OpenInvoiceItem[];
}

export interface InvoiceListItem {
  id: string;
  invoice_number: string;
  direction: "sales" | "purchase";
  party_name: string;
  issue_date: string;
  due_date: string | null;
  total_amount: string;
  paid_amount: string;
  open_balance: string;
  days_past_due: number | null;
  aging_bucket: string | null;
  invoice_status: string;
  derived_status: "open" | "partial" | "paid" | "overdue" | "cancelled";
  currency: "INR";
  reference_note: string | null;
}

export interface InvoiceListResponse {
  as_of: string;
  reference_date: string;
  system_current_date: string;
  aging_source: "pg_view_current_date" | "historical_as_of_allocations";
  currency: "INR";
  data_source: "postgresql_synthetic";
  definition_version: string;
  page: number;
  page_size: number;
  total: number;
  totals: Record<string, string>;
  items: InvoiceListItem[];
}

export interface InvoiceDetailLine {
  line_number: number;
  sku: string | null;
  description: string;
  quantity: string;
  unit_price: string;
  line_total: string;
  tax_amount: string;
}

export interface InvoiceAllocationDetail {
  payment_id: string;
  payment_ref: string;
  payment_date: string;
  direction: string;
  method: string;
  payment_amount: string;
  amount_allocated: string;
  note: string | null;
}

export interface InvoiceDetailResponse {
  id: string;
  invoice_number: string;
  direction: "sales" | "purchase";
  party_name: string;
  issue_date: string;
  due_date: string | null;
  as_of: string;
  reference_date: string;
  system_current_date: string;
  total_amount: string;
  tax_amount: string;
  paid_amount: string;
  open_balance: string;
  days_past_due: number | null;
  aging_bucket: string | null;
  invoice_status: string;
  derived_status: "open" | "partial" | "paid" | "overdue" | "cancelled";
  currency: "INR";
  reference_note: string | null;
  linked_sale_number: string | null;
  linked_po_number: string | null;
  source_type: string;
  source_ref: string | null;
  lines: InvoiceDetailLine[];
  allocations: InvoiceAllocationDetail[];
  definition_version: string;
  data_source: "postgresql_synthetic";
}
