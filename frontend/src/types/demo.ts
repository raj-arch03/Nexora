/**
 * Shared TypeScript types for the fictional Bluebird Stationers demonstration dataset.
 *
 * Notice: all monetary values inside the frontend P03 demo adapter are numeric only for
 * illustrative browser charts/sorting. In P06–P09, real FastAPI responses return exact
 * decimal strings computed server-side (`fin-defs-v1`, `inv-defs-v1`).
 */

export type PeriodKey = "3m" | "6m" | "12m" | "all";

export interface Supplier {
  id: string;
  name: string;
  city: string;
  categoryFocus: string;
  leadTimeDays: number;
  rating: number;
  paymentTermsNote: string;
}

export interface Product {
  sku: string;
  name: string;
  category: "Writing" | "Paper" | "Filing" | "Desk Tools" | "Packaging";
  supplierId: string;
  /** Null models missing selling price (unanswerable / incomplete edge case). */
  unitPrice: number | null;
  /** Null models missing cost record (incomplete valuation edge case). */
  baseUnitCost: number | null;
  /** Null models unset reorder level (never treated as zero). */
  reorderLevel: number | null;
  unit: string;
  isActive: boolean;
}

export type StockMovementType =
  | "opening"
  | "purchase_receipt"
  | "customer_return"
  | "sale"
  | "supplier_return"
  | "write_off"
  | "adjustment";

export interface StockMovement {
  id: string;
  sku: string;
  date: string; // YYYY-MM-DD
  type: StockMovementType;
  quantitySigned: number;
  unitCost: number | null;
  reference: string;
  reason?: string;
}

export interface PurchaseOrder {
  id: string;
  poNumber: string;
  supplierId: string;
  orderDate: string;
  expectedDate: string;
  status: "ordered" | "partially_received" | "received" | "cancelled";
  sku: string;
  quantityOrdered: number;
  quantityReceived: number;
  unitCost: number;
  totalAmount: number;
}

export interface Customer {
  id: string;
  name: string;
  segment: "Champions" | "Loyal" | "At Risk" | "New" | "Lapsed";
  type: "Office" | "School" | "Retail" | "Wholesale";
  city: string;
  joinedDate: string;
  branchId: "BR-BBSR" | "BR-CTC";
}

export interface SaleLine {
  sku: string;
  quantity: number;
  unitPrice: number;
  discount: number;
  lineNet: number;
  unitCostAtSale: number | null;
}

export interface Sale {
  id: string;
  saleNumber: string;
  date: string; // YYYY-MM-DD
  month: string; // YYYY-MM
  customerId: string;
  branchId: "BR-BBSR" | "BR-CTC";
  status: "completed" | "cancelled" | "refund";
  paymentStatus: "paid" | "unpaid" | "partial";
  lines: SaleLine[];
  netTotal: number;
  cogsTotal: number | null;
}

export interface Expense {
  id: string;
  date: string;
  month: string;
  category: "Rent" | "Salaries" | "Utilities" | "Logistics" | "Marketing" | "Tax Payment" | "Owner Withdrawal";
  isOperating: boolean;
  amount: number;
  paymentStatus: "paid" | "unpaid";
  description: string;
  branchId: "BR-BBSR" | "BR-CTC";
}

export interface Invoice {
  id: string;
  invoiceNumber: string;
  direction: "sales" | "purchase";
  partyId: string; // customerId or supplierId
  partyName: string;
  issueDate: string;
  dueDate: string | null;
  totalAmount: number;
  paidAmount: number;
  status: "open" | "paid" | "cancelled";
  referenceNote: string;
}

export interface ForecastExamplePoint {
  period: string;
  actual?: number;
  seasonalNaive?: number;
  statisticalExample?: number;
  lower?: number;
  upper?: number;
}

export interface ForecastExampleSeries {
  id: string;
  targetType: "revenue" | "demand";
  label: string;
  unit: "INR" | "units";
  sku?: string;
  points: ForecastExamplePoint[];
  /** Explicit disclosure — never presented as a trained/evaluated model output. */
  statusLabel: "Illustrative Example Only — Not Evaluated";
  notes: string[];
}

export interface ReconciliationItem {
  id: string;
  kind: "invoice_payment" | "po_invoice" | "duplicate_candidate";
  leftRef: string;
  rightRef: string;
  partyName: string;
  amountLeft: number;
  amountRight: number | null;
  date: string;
  matchStatus: "matched" | "variance" | "unmatched" | "duplicate_review";
  confidence: number;
  explanation: string;
  evidenceLines: string[];
  caveat: string;
}

export interface ScenarioInput {
  id: string;
  name: string;
  description: string;
  priceChangePct: number;
  supplierCostChangePct: number;
  demandVolumeChangePct: number;
  monthlyOverheadDelta: number;
  createdAt: string;
}

export interface DepartmentSummary {
  id: string;
  name: string;
  headcount: number;
  capacityUtilizationPct: number;
  monthlyCostMaskedBand: string;
  monthlyBudget: number;
  monthlyActual: number;
  branchId: "BR-BBSR" | "BR-CTC";
}

export interface BranchSummary {
  id: "BR-BBSR" | "BR-CTC";
  name: string;
  city: string;
  headcount: number;
  operatingHours: string;
}

export interface ImportPreviewRow {
  rowNumber: number;
  dateRaw: string;
  skuRaw: string;
  qtyRaw: string;
  amountRaw: string;
  status: "valid" | "error" | "possible_duplicate";
  issueCode?: string;
  message: string;
}

export interface ImportJobDemo {
  id: string;
  fileName: string;
  kind: "sales" | "expenses" | "products" | "invoice_pdf";
  uploadedAt: string;
  rowsTotal: number;
  rowsValid: number;
  rowsError: number;
  status: "preview_ready" | "demo_reviewed" | "needs_ocr";
}

export interface ConnectorDemo {
  id: string;
  name: string;
  category: "Accounting" | "POS" | "ERP" | "E-Commerce";
  status: "Simulated Adapter" | "Not Connected";
  lastSyncNote: string;
}

export interface WorkflowDemo {
  id: string;
  name: string;
  trigger: string;
  action: string;
  requiresApproval: boolean;
  enabled: boolean;
  category: "Inventory" | "Finance" | "Reporting";
}

export interface ApprovalDemo {
  id: string;
  workflowId: string;
  workflowName: string;
  requestedAction: string;
  contextSummary: string;
  requestedAt: string;
  severity: "info" | "warning";
  initialStatus: "pending" | "approved" | "rejected";
}

export interface WorkflowRunDemo {
  id: string;
  workflowName: string;
  ranAt: string;
  status: "completed_simulated" | "waiting_approval" | "skipped";
  note: string;
}

export interface AuditRecordDemo {
  id: string;
  occurredAt: string;
  actor: string;
  action: string;
  entity: string;
  severity: "info" | "warning";
  detail: string;
}

export interface GovernanceReviewCard {
  id: string;
  title: string;
  status: "Planned (M2)" | "Qualified Review" | "Active (Local)" | "Pending Approval";
  owner: string;
  summary: string;
}
