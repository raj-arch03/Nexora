/**
 * Shared TypeScript types matching backend `/api/v1/inventory/*` Pydantic schemas (`P07`).
 *
 * Monetary values are 2-decimal strings, unit costs 4-decimal strings, and quantities
 * 3-decimal strings — never JSON floats. Parse to `number` strictly for Recharts / display.
 */

export type PrimaryStockStatus =
  | "stockout"
  | "incomplete_cost"
  | "dead_stock"
  | "low_stock"
  | "new_item"
  | "no_reorder"
  | "healthy";

export interface MovementBreakdown {
  opening_qty: string;
  receipts_qty: string;
  issues_qty: string;
  returns_qty: string;
  adjustments_qty: string;
  closing_qty: string;
}

export interface InventorySummaryResponse {
  as_of: string;
  reference_date: string;
  system_current_date: string;
  workspace_name: string;
  is_synthetic: boolean;
  data_source: "postgresql_synthetic";
  definition_version: string;
  costing_method: "weighted_average";
  dead_stock_days: number;
  currency: "INR";
  status: "complete" | "incomplete";
  total_skus: number;
  total_units_on_hand: string;
  total_units_available: string;
  total_units_on_order: string;
  known_valuation: string;
  complete_valuation: string | null;
  incomplete_valuation_count: number;
  incomplete_skus: string[];
  stockout_count: number;
  low_stock_count: number;
  dead_stock_count: number;
  new_item_count: number;
  no_reorder_count: number;
  open_purchase_order_value: string;
  movement_totals: MovementBreakdown;
  cache_in_sync: boolean | null;
  incomplete_reason: string | null;
}

export interface ProductCatalogItem {
  product_id: string;
  sku: string;
  name: string;
  category: string;
  supplier_code: string | null;
  supplier_name: string | null;
  unit: string;
  unit_price: string | null;
  reorder_level: string | null;
  launched_date: string | null;
  is_active: boolean;
  on_hand: string;
  available_stock: string;
  on_order: string;
  avg_cost: string | null;
  inventory_value: string | null;
  cost_status: "complete" | "incomplete";
  primary_status: PrimaryStockStatus;
  flags: string[];
  first_stocked_date: string | null;
  last_sale_date: string | null;
  last_movement_date: string | null;
  days_idle: number | null;
  inventory_aging_bucket: string | null;
  source_type: string;
  source_ref: string | null;
}

export interface ProductListResponse {
  as_of: string;
  reference_date: string;
  system_current_date: string;
  data_source: "postgresql_synthetic";
  definition_version: string;
  currency: "INR";
  categories: string[];
  page: number;
  page_size: number;
  total: number;
  items: ProductCatalogItem[];
}

export interface StockMovementItem {
  id: string;
  sku: string;
  product_name: string;
  movement_ref: string;
  movement_date: string;
  movement_type: string;
  quantity_signed: string;
  unit_cost: string | null;
  reason: string | null;
  reference_type: string | null;
  reference_id: string | null;
  source_type: string;
  source_ref: string | null;
}

export interface StockMovementListResponse {
  as_of: string | null;
  reference_date: string;
  system_current_date: string;
  data_source: "postgresql_synthetic";
  definition_version: string;
  page: number;
  page_size: number;
  total: number;
  items: StockMovementItem[];
}

export interface PurchaseOrderItemRow {
  id: string;
  po_number: string;
  supplier_code: string;
  supplier_name: string;
  order_date: string;
  expected_date: string | null;
  status: string;
  sku: string;
  product_name: string;
  quantity_ordered: string;
  quantity_received: string;
  quantity_pending: string;
  unit_cost: string;
  total_amount: string;
  currency: "INR";
  source_type: string;
  source_ref: string | null;
}

export interface PurchaseOrderListResponse {
  as_of: string;
  reference_date: string;
  system_current_date: string;
  data_source: "postgresql_synthetic";
  definition_version: string;
  currency: "INR";
  page: number;
  page_size: number;
  total: number;
  open_po_value: string;
  items: PurchaseOrderItemRow[];
}

export interface ProductDetailResponse {
  as_of: string;
  reference_date: string;
  system_current_date: string;
  data_source: "postgresql_synthetic";
  definition_version: string;
  currency: "INR";
  product: ProductCatalogItem;
  movement_breakdown: MovementBreakdown;
  movements: StockMovementItem[];
  purchase_orders: PurchaseOrderItemRow[];
}

export interface InventoryAlertItem {
  sku: string;
  name: string;
  alert_type: "stockout" | "low_stock" | "dead_stock" | "incomplete_cost" | "no_reorder";
  severity: "critical" | "warning" | "info";
  on_hand: string;
  reorder_level: string | null;
  on_order: string;
  days_idle: number | null;
  message: string;
}

export interface InventoryAlertsResponse {
  as_of: string;
  reference_date: string;
  system_current_date: string;
  dead_stock_days: number;
  data_source: "postgresql_synthetic";
  definition_version: string;
  counts: Record<string, number>;
  new_item_grace_skus: string[];
  items: InventoryAlertItem[];
}

export interface AgingBucketSummary {
  bucket: string;
  label: string;
  sku_count: number;
  units_on_hand: string;
  known_value: string;
  skus: string[];
}

export interface InventoryAgingResponse {
  as_of: string;
  reference_date: string;
  system_current_date: string;
  dead_stock_days: number;
  data_source: "postgresql_synthetic";
  definition_version: string;
  currency: "INR";
  dead_stock_skus: string[];
  new_item_grace_skus: string[];
  buckets: AgingBucketSummary[];
}

export interface ValuationSkuItem {
  sku: string;
  name: string;
  category: string;
  on_hand: string;
  avg_cost: string | null;
  inventory_value: string | null;
  cost_status: "complete" | "incomplete";
}

export interface InventoryValuationResponse {
  as_of: string;
  reference_date: string;
  system_current_date: string;
  costing_method: "weighted_average";
  data_source: "postgresql_synthetic";
  definition_version: string;
  currency: "INR";
  status: "complete" | "incomplete";
  known_stock_value: string;
  complete_stock_value: string | null;
  valued_sku_count: number;
  incomplete_sku_count: number;
  incomplete_skus: string[];
  explanation: string;
  items: ValuationSkuItem[];
}
