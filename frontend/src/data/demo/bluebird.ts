import type {
  ApprovalDemo,
  AuditRecordDemo,
  BranchSummary,
  ConnectorDemo,
  Customer,
  DepartmentSummary,
  Expense,
  ForecastExampleSeries,
  GovernanceReviewCard,
  ImportJobDemo,
  ImportPreviewRow,
  Invoice,
  Product,
  PurchaseOrder,
  ReconciliationItem,
  Sale,
  ScenarioInput,
  StockMovement,
  Supplier,
  WorkflowDemo,
  WorkflowRunDemo,
} from "@/types/demo";
import { round2 } from "@/lib/format";

/** Deterministic seeded PRNG (Mulberry32). Never uses Math.random(). */
function createSeededRandom(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const DEMO_ORG = {
  id: "demo-bluebird",
  name: "Bluebird Stationers (Synthetic Demo)",
  businessType: "Wholesale & Retail Stationery SME",
  city: "Bhubaneswar, Odisha",
  currency: "INR" as const,
  timezone: "Asia/Kolkata" as const,
  asOfDate: "2026-10-31",
  seed: 20261031,
};

export const DEMO_BRANCHES: BranchSummary[] = [
  {
    id: "BR-BBSR",
    name: "Bhubaneswar HQ & Store",
    city: "Bhubaneswar",
    headcount: 14,
    operatingHours: "Mon–Sat, 09:30–20:00 IST",
  },
  {
    id: "BR-CTC",
    name: "Cuttack Distribution Outlet",
    city: "Cuttack",
    headcount: 8,
    operatingHours: "Mon–Sat, 10:00–19:30 IST",
  },
];

export const DEMO_SUPPLIERS: Supplier[] = [
  {
    id: "SUP-01",
    name: "PaperWorld",
    city: "Kolkata",
    categoryFocus: "Paper & Notebooks",
    leadTimeDays: 5,
    rating: 4.6,
    paymentTermsNote: "Net 30 days from invoice date (illustrative agreement).",
  },
  {
    id: "SUP-02",
    name: "InkCraft India",
    city: "Pune",
    categoryFocus: "Writing Instruments",
    leadTimeDays: 7,
    rating: 4.4,
    paymentTermsNote: "Net 21 days; bulk discount above 100 boxes.",
  },
  {
    id: "SUP-03",
    name: "DeskPro Goods",
    city: "Ahmedabad",
    categoryFocus: "Desk Tools",
    leadTimeDays: 6,
    rating: 4.1,
    paymentTermsNote: "50% advance on custom orders, balance Net 15.",
  },
  {
    id: "SUP-04",
    name: "BindMate Supplies",
    city: "Hyderabad",
    categoryFocus: "Filing & Folders",
    leadTimeDays: 8,
    rating: 3.9,
    paymentTermsNote: "Net 30 days (subject to invoice verification).",
  },
  {
    id: "SUP-05",
    name: "PackFast Logistics",
    city: "Cuttack",
    categoryFocus: "Packaging",
    leadTimeDays: 3,
    rating: 4.7,
    paymentTermsNote: "Net 14 days from delivery note.",
  },
  {
    id: "SUP-06",
    name: "PaperWorld Distributors",
    city: "Kolkata",
    categoryFocus: "Paper (Possible duplicate vendor review)",
    leadTimeDays: 5,
    rating: 4.2,
    paymentTermsNote: "Flagged in Sentinel demo as similar name to SUP-01.",
  },
];

export const DEMO_PRODUCTS: Product[] = [
  {
    sku: "BB-PEN-001",
    name: "Blue Gel Pen (Box of 10)",
    category: "Writing",
    supplierId: "SUP-02",
    unitPrice: 120,
    baseUnitCost: 77.8571,
    reorderLevel: 50,
    unit: "box",
    isActive: true,
  },
  {
    sku: "BB-NBK-014",
    name: "A5 Ruled Notebook",
    category: "Paper",
    supplierId: "SUP-01",
    unitPrice: 65,
    baseUnitCost: 42.5,
    reorderLevel: 60,
    unit: "pcs",
    isActive: true,
  },
  {
    sku: "BB-PAP-100",
    name: "A4 Copier Paper Ream (500 sheets)",
    category: "Paper",
    supplierId: "SUP-01",
    unitPrice: 310,
    baseUnitCost: 245,
    reorderLevel: 40,
    unit: "ream",
    isActive: true,
  },
  {
    sku: "BB-STP-007",
    name: "Heavy-Duty Stapler",
    category: "Desk Tools",
    supplierId: "SUP-03",
    unitPrice: 180,
    baseUnitCost: 118,
    reorderLevel: 20,
    unit: "pcs",
    isActive: true,
  },
  {
    sku: "BB-MRK-022",
    name: "Whiteboard Marker Set (4 colours)",
    category: "Writing",
    supplierId: "SUP-02",
    unitPrice: 145,
    baseUnitCost: 92,
    reorderLevel: 35,
    unit: "set",
    isActive: true,
  },
  {
    sku: "BB-FIL-019",
    name: "Box Lever Arch File",
    category: "Filing",
    supplierId: "SUP-04",
    unitPrice: 210,
    baseUnitCost: 140,
    reorderLevel: 25,
    unit: "pcs",
    isActive: true,
  },
  {
    sku: "BB-HLT-011",
    name: "Pastel Highlighter Pack",
    category: "Writing",
    supplierId: "SUP-02",
    unitPrice: 95,
    baseUnitCost: 58,
    reorderLevel: 30,
    unit: "pack",
    isActive: true,
  },
  {
    sku: "BB-PCK-031",
    name: "Corrugated Dispatch Box (Medium)",
    category: "Packaging",
    supplierId: "SUP-05",
    unitPrice: 48,
    baseUnitCost: 31,
    reorderLevel: 80,
    unit: "pcs",
    isActive: true,
  },
  {
    sku: "BB-STK-009",
    name: "Sticky Note Cube (400 sheets)",
    category: "Paper",
    supplierId: "SUP-01",
    unitPrice: 85,
    baseUnitCost: 51,
    reorderLevel: 25,
    unit: "cube",
    isActive: true,
  },
  {
    sku: "BB-INK-030",
    name: "Refill Ink Cartridge (Black)",
    category: "Writing",
    supplierId: "SUP-02",
    unitPrice: 260,
    baseUnitCost: 175,
    reorderLevel: 15,
    unit: "pcs",
    isActive: true,
  },
  {
    sku: "BB-CRT-088",
    name: "Archival Ledger Binder (Legacy)",
    category: "Filing",
    supplierId: "SUP-04",
    unitPrice: 420,
    baseUnitCost: 280,
    reorderLevel: 10,
    unit: "pcs",
    isActive: true,
  },
  {
    sku: "BB-SPC-021",
    name: "Specialty Embossed Folder",
    category: "Filing",
    supplierId: "SUP-04",
    unitPrice: null, // Deliberately missing price (incomplete edge case)
    baseUnitCost: null, // Deliberately missing cost (incomplete valuation)
    reorderLevel: null, // Deliberately unset reorder level (never treated as 0)
    unit: "pcs",
    isActive: true,
  },
];

export const DEMO_CUSTOMERS: Customer[] = [
  {
    id: "C-001",
    name: "Kalinga Academy Trust",
    segment: "Champions",
    type: "School",
    city: "Bhubaneswar",
    joinedDate: "2024-04-12",
    branchId: "BR-BBSR",
  },
  {
    id: "C-002",
    name: "Utkal Tech Parks Pvt",
    segment: "Champions",
    type: "Office",
    city: "Bhubaneswar",
    joinedDate: "2024-06-03",
    branchId: "BR-BBSR",
  },
  {
    id: "C-003",
    name: "Mahanadi Print House",
    segment: "Loyal",
    type: "Wholesale",
    city: "Cuttack",
    joinedDate: "2024-08-19",
    branchId: "BR-CTC",
  },
  {
    id: "C-004",
    name: "BrightSteps Public School",
    segment: "Loyal",
    type: "School",
    city: "Cuttack",
    joinedDate: "2025-01-10",
    branchId: "BR-CTC",
  },
  {
    id: "C-005",
    name: "EastCoast Advisory LLP",
    segment: "Loyal",
    type: "Office",
    city: "Bhubaneswar",
    joinedDate: "2025-02-21",
    branchId: "BR-BBSR",
  },
  {
    id: "C-006",
    name: "Corner Book Depot",
    segment: "At Risk",
    type: "Retail",
    city: "Cuttack",
    joinedDate: "2024-11-05",
    branchId: "BR-CTC",
  },
  {
    id: "C-007",
    name: "Surya Civic Offices",
    segment: "Champions",
    type: "Office",
    city: "Bhubaneswar",
    joinedDate: "2025-03-14",
    branchId: "BR-BBSR",
  },
  {
    id: "C-008",
    name: "PixelCraft Co-Working",
    segment: "New",
    type: "Office",
    city: "Bhubaneswar",
    joinedDate: "2026-08-08",
    branchId: "BR-BBSR",
  },
  {
    id: "C-009",
    name: "Harbour Retail Mart",
    segment: "Lapsed",
    type: "Retail",
    city: "Puri",
    joinedDate: "2024-05-25",
    branchId: "BR-CTC",
  },
  {
    id: "C-010",
    name: "Nandan Coaching Centre",
    segment: "At Risk",
    type: "School",
    city: "Bhubaneswar",
    joinedDate: "2025-05-11",
    branchId: "BR-BBSR",
  },
];

export const DEMO_MONTHS: string[] = [
  "2025-01",
  "2025-02",
  "2025-03",
  "2025-04",
  "2025-05",
  "2025-06",
  "2025-07",
  "2025-08",
  "2025-09",
  "2025-10",
  "2025-11",
  "2025-12",
  "2026-01",
  "2026-02",
  "2026-03",
  "2026-04",
  "2026-05",
  "2026-06",
  "2026-07",
  "2026-08",
  "2026-09",
  "2026-10",
];

// Seasonality factor: dips in May/Dec, peaks in Jul–Oct (school reopening + festive quarter).
const SEASONALITY: Record<string, number> = {
  "01": 0.92,
  "02": 0.89,
  "03": 1.04,
  "04": 0.96,
  "05": 0.84,
  "06": 1.08,
  "07": 1.24,
  "08": 1.18,
  "09": 1.22,
  "10": 1.32,
  "11": 1.05,
  "12": 0.9,
};

function buildSalesAndExpenses(): { sales: Sale[]; expenses: Expense[] } {
  const rand = createSeededRandom(DEMO_ORG.seed);
  const pricedProducts = DEMO_PRODUCTS.filter(
    (p) => p.unitPrice !== null && p.baseUnitCost !== null && p.sku !== "BB-CRT-088"
  );
  const activeCustomers = DEMO_CUSTOMERS.filter((c) => c.id !== "C-009");
  const sales: Sale[] = [];
  const expenses: Expense[] = [];
  let saleSeq = 1001;
  let expSeq = 5001;

  DEMO_MONTHS.forEach((month, mIdx) => {
    const mm = month.slice(5, 7);
    const seasonal = SEASONALITY[mm] ?? 1;
    const growth = 1 + mIdx * 0.018;
    const ordersInMonth = 6 + (mIdx % 3);

    for (let i = 0; i < ordersInMonth; i += 1) {
      const customerPool =
        month >= "2026-08"
          ? activeCustomers
          : month <= "2025-11" && i === 0
            ? [DEMO_CUSTOMERS[8]!] // C-009 buys early, then lapses
            : activeCustomers.filter((c) => c.id !== "C-008");

      const cust = customerPool[Math.floor(rand() * customerPool.length)] ?? DEMO_CUSTOMERS[0]!;
      const lineCount = 1 + Math.floor(rand() * 3);
      const lines = [];
      let netTotal = 0;
      let cogsTotal = 0;

      for (let l = 0; l < lineCount; l += 1) {
        const prod = pricedProducts[Math.floor(rand() * pricedProducts.length)] ?? DEMO_PRODUCTS[0]!;
        const unitPrice = prod.unitPrice ?? 100;
        const unitCost = prod.baseUnitCost ?? 60;
        const baseQty = prod.category === "Packaging" ? 24 : prod.category === "Paper" ? 18 : 14;
        const qty = Math.max(4, Math.round(baseQty * seasonal * growth * (0.65 + rand() * 0.85)));
        const discount = rand() > 0.78 ? round2(qty * unitPrice * 0.05) : 0;
        const lineNet = round2(qty * unitPrice - discount);
        lines.push({
          sku: prod.sku,
          quantity: qty,
          unitPrice,
          discount,
          lineNet,
          unitCostAtSale: unitCost,
        });
        netTotal += lineNet;
        cogsTotal += qty * unitCost;
      }

      // Plant one legacy dead-stock sale strictly before July 2026 (> 90 days ago).
      if (month === "2026-05" && i === 2) {
        const legacy = DEMO_PRODUCTS.find((p) => p.sku === "BB-CRT-088");
        if (legacy && legacy.unitPrice !== null && legacy.baseUnitCost !== null) {
          lines.push({
            sku: legacy.sku,
            quantity: 3,
            unitPrice: legacy.unitPrice,
            discount: 0,
            lineNet: round2(3 * legacy.unitPrice),
            unitCostAtSale: legacy.baseUnitCost,
          });
          netTotal += 3 * legacy.unitPrice;
          cogsTotal += 3 * legacy.baseUnitCost;
        }
      }

      const day = String(Math.min(28, 3 + i * 3 + Math.floor(rand() * 2))).padStart(2, "0");
      const status: Sale["status"] =
        month === "2026-09" && i === 4
          ? "cancelled"
          : month === "2026-10" && i === 5
            ? "refund"
            : "completed";
      const paymentStatus: Sale["paymentStatus"] =
        month >= "2026-09" && i % 4 === 1 ? "unpaid" : month === "2026-10" && i === 2 ? "partial" : "paid";

      const signedMultiplier = status === "refund" ? -1 : 1;
      sales.push({
        id: `S-${saleSeq}`,
        saleNumber: `BS-${month.replace("-", "")}-${saleSeq}`,
        date: `${month}-${day}`,
        month,
        customerId: cust.id,
        branchId: cust.branchId,
        status,
        paymentStatus,
        lines,
        netTotal: round2(netTotal * signedMultiplier),
        cogsTotal: round2(cogsTotal * signedMultiplier),
      });
      saleSeq += 1;
    }

    // Operating expenses per month
    const rent = 32000;
    const salaries = 46000 + (mIdx >= 12 ? 6000 : 0);
    const utilities = round2(5200 + rand() * 1900 + (seasonal > 1.1 ? 900 : 0));
    const logistics = round2(6500 * seasonal + rand() * 2400);
    const marketing = round2(4500 + (seasonal > 1.15 ? 4000 : 0) + rand() * 1200);

    const monthExpenses: Array<Omit<Expense, "id" | "month">> = [
      {
        date: `${month}-03`,
        category: "Rent",
        isOperating: true,
        amount: rent,
        paymentStatus: "paid",
        description: "Showroom & warehouse lease",
        branchId: "BR-BBSR",
      },
      {
        date: `${month}-05`,
        category: "Salaries",
        isOperating: true,
        amount: salaries,
        paymentStatus: "paid",
        description: "Store & dispatch payroll",
        branchId: "BR-BBSR",
      },
      {
        date: `${month}-12`,
        category: "Utilities",
        isOperating: true,
        amount: utilities,
        paymentStatus: month === "2026-10" ? "unpaid" : "paid",
        description: "Electricity, internet, water",
        branchId: "BR-CTC",
      },
      {
        date: `${month}-18`,
        category: "Logistics",
        isOperating: true,
        amount: logistics,
        paymentStatus: "paid",
        description: "Freight & local delivery",
        branchId: "BR-CTC",
      },
      {
        date: `${month}-22`,
        category: "Marketing",
        isOperating: true,
        amount: marketing,
        paymentStatus: "paid",
        description: "Catalogue & school outreach",
        branchId: "BR-BBSR",
      },
    ];

    // Non-operating cash items (excluded from Operating Expenses per FD-04)
    if (mIdx % 3 === 2) {
      monthExpenses.push({
        date: `${month}-25`,
        category: "Tax Payment",
        isOperating: false,
        amount: 12000,
        paymentStatus: "paid",
        description: "Quarterly tax remittance (non-operating)",
        branchId: "BR-BBSR",
      });
    }
    if (mIdx % 6 === 5) {
      monthExpenses.push({
        date: `${month}-27`,
        category: "Owner Withdrawal",
        isOperating: false,
        amount: 18000,
        paymentStatus: "paid",
        description: "Owner draw (excluded from operating expenses)",
        branchId: "BR-BBSR",
      });
    }

    for (const exp of monthExpenses) {
      expenses.push({
        id: `EXP-${expSeq}`,
        month,
        ...exp,
      });
      expSeq += 1;
    }
  });

  return { sales, expenses };
}

const built = buildSalesAndExpenses();
export const DEMO_SALES: Sale[] = built.sales;
export const DEMO_EXPENSES: Expense[] = built.expenses;

/**
 * Deterministic stock movement ledger reflecting worked examples & planted stories:
 * - BB-PEN-001 matches docs/ARCHITECTURE.md §5.3 (30 + 40 - 20 - 8 = 42, avg ₹77.8571, low stock vs 50)
 * - BB-NBK-014 low stock (44 vs reorder 60)
 * - BB-INK-030 stock-out (0 vs reorder 15)
 * - BB-CRT-088 dead stock (18 on hand, no sale since May 2026)
 * - BB-SPC-021 missing cost (12 on hand, unitCost null → incomplete valuation)
 */
export const DEMO_STOCK_MOVEMENTS: StockMovement[] = [
  { id: "MV-001", sku: "BB-PEN-001", date: "2026-10-01", type: "opening", quantitySigned: 30, unitCost: 75, reference: "OP-2026-10" },
  { id: "MV-002", sku: "BB-PEN-001", date: "2026-10-05", type: "purchase_receipt", quantitySigned: 40, unitCost: 80, reference: "PO-2026-081" },
  { id: "MV-003", sku: "BB-PEN-001", date: "2026-10-12", type: "sale", quantitySigned: -20, unitCost: 77.8571, reference: "BS-202610-1142" },
  { id: "MV-004", sku: "BB-PEN-001", date: "2026-10-20", type: "sale", quantitySigned: -8, unitCost: 77.8571, reference: "BS-202610-1145" },

  { id: "MV-005", sku: "BB-NBK-014", date: "2026-10-01", type: "opening", quantitySigned: 95, unitCost: 42, reference: "OP-2026-10" },
  { id: "MV-006", sku: "BB-NBK-014", date: "2026-10-11", type: "sale", quantitySigned: -51, unitCost: 42.5, reference: "BS-202610-1140" },

  { id: "MV-007", sku: "BB-PAP-100", date: "2026-10-01", type: "opening", quantitySigned: 60, unitCost: 240, reference: "OP-2026-10" },
  { id: "MV-008", sku: "BB-PAP-100", date: "2026-10-04", type: "purchase_receipt", quantitySigned: 100, unitCost: 248, reference: "PO-2026-088" },
  { id: "MV-009", sku: "BB-PAP-100", date: "2026-10-19", type: "sale", quantitySigned: -68, unitCost: 245, reference: "BS-202610-1144" },

  { id: "MV-010", sku: "BB-STP-007", date: "2026-10-01", type: "opening", quantitySigned: 48, unitCost: 118, reference: "OP-2026-10" },
  { id: "MV-011", sku: "BB-STP-007", date: "2026-10-15", type: "sale", quantitySigned: -12, unitCost: 118, reference: "BS-202610-1143" },
  { id: "MV-012", sku: "BB-STP-007", date: "2026-10-21", type: "customer_return", quantitySigned: 2, unitCost: 118, reference: "RET-2026-012", reason: "Damaged carton replaced" },

  { id: "MV-013", sku: "BB-MRK-022", date: "2026-10-01", type: "opening", quantitySigned: 70, unitCost: 92, reference: "OP-2026-10" },
  { id: "MV-014", sku: "BB-MRK-022", date: "2026-10-16", type: "sale", quantitySigned: -22, unitCost: 92, reference: "BS-202610-1141" },

  { id: "MV-015", sku: "BB-FIL-019", date: "2026-10-01", type: "opening", quantitySigned: 55, unitCost: 140, reference: "OP-2026-10" },
  { id: "MV-016", sku: "BB-FIL-019", date: "2026-10-18", type: "sale", quantitySigned: -14, unitCost: 140, reference: "BS-202610-1146" },

  { id: "MV-017", sku: "BB-HLT-011", date: "2026-10-01", type: "opening", quantitySigned: 64, unitCost: 58, reference: "OP-2026-10" },
  { id: "MV-018", sku: "BB-HLT-011", date: "2026-10-22", type: "adjustment", quantitySigned: -4, unitCost: 58, reference: "ADJ-2026-04", reason: "Cycle count shrinkage" },

  { id: "MV-019", sku: "BB-PCK-031", date: "2026-10-01", type: "opening", quantitySigned: 210, unitCost: 31, reference: "OP-2026-10" },
  { id: "MV-020", sku: "BB-PCK-031", date: "2026-10-23", type: "sale", quantitySigned: -55, unitCost: 31, reference: "BS-202610-1147" },

  { id: "MV-021", sku: "BB-STK-009", date: "2026-10-01", type: "opening", quantitySigned: 50, unitCost: 51, reference: "OP-2026-10" },
  { id: "MV-022", sku: "BB-STK-009", date: "2026-10-24", type: "sale", quantitySigned: -16, unitCost: 51, reference: "BS-202610-1148" },

  { id: "MV-023", sku: "BB-INK-030", date: "2026-10-01", type: "opening", quantitySigned: 12, unitCost: 175, reference: "OP-2026-10" },
  { id: "MV-024", sku: "BB-INK-030", date: "2026-10-14", type: "sale", quantitySigned: -10, unitCost: 175, reference: "BS-202610-1139" },
  { id: "MV-025", sku: "BB-INK-030", date: "2026-10-25", type: "write_off", quantitySigned: -2, unitCost: 175, reference: "WO-2026-003", reason: "Leaked seal damaged in storage" },

  { id: "MV-026", sku: "BB-CRT-088", date: "2026-05-01", type: "opening", quantitySigned: 21, unitCost: 280, reference: "OP-2026-05" },
  { id: "MV-027", sku: "BB-CRT-088", date: "2026-05-12", type: "sale", quantitySigned: -3, unitCost: 280, reference: "BS-202605-1091" },

  { id: "MV-028", sku: "BB-SPC-021", date: "2026-10-01", type: "opening", quantitySigned: 12, unitCost: null, reference: "OP-2026-10" },
];

export const DEMO_PURCHASE_ORDERS: PurchaseOrder[] = [
  { id: "PO-1", poNumber: "PO-2026-081", supplierId: "SUP-02", orderDate: "2026-09-29", expectedDate: "2026-10-05", status: "received", sku: "BB-PEN-001", quantityOrdered: 40, quantityReceived: 40, unitCost: 80, totalAmount: 3200 },
  { id: "PO-2", poNumber: "PO-2026-088", supplierId: "SUP-01", orderDate: "2026-10-01", expectedDate: "2026-10-04", status: "received", sku: "BB-PAP-100", quantityOrdered: 100, quantityReceived: 100, unitCost: 248, totalAmount: 24800 },
  { id: "PO-3", poNumber: "PO-2026-092", supplierId: "SUP-02", orderDate: "2026-10-20", expectedDate: "2026-11-03", status: "ordered", sku: "BB-INK-030", quantityOrdered: 30, quantityReceived: 0, unitCost: 175, totalAmount: 5250 },
  { id: "PO-4", poNumber: "PO-2026-095", supplierId: "SUP-01", orderDate: "2026-10-22", expectedDate: "2026-11-04", status: "partially_received", sku: "BB-NBK-014", quantityOrdered: 80, quantityReceived: 30, unitCost: 42.5, totalAmount: 3400 },
  { id: "PO-5", poNumber: "PO-2026-097", supplierId: "SUP-05", orderDate: "2026-10-25", expectedDate: "2026-10-30", status: "received", sku: "BB-PCK-031", quantityOrdered: 120, quantityReceived: 120, unitCost: 31, totalAmount: 3720 },
  { id: "PO-6", poNumber: "PO-2026-099", supplierId: "SUP-03", orderDate: "2026-10-26", expectedDate: "2026-11-05", status: "ordered", sku: "BB-STP-007", quantityOrdered: 25, quantityReceived: 0, unitCost: 118, totalAmount: 2950 },
];

export const DEMO_INVOICES: Invoice[] = [
  { id: "INV-1", invoiceNumber: "INV-2026-0311", direction: "sales", partyId: "C-007", partyName: "Surya Civic Offices", issueDate: "2026-10-12", dueDate: "2026-11-11", totalAmount: 2400, paidAmount: 1000, status: "open", referenceNote: "Partial receipt recorded 25 Oct" },
  { id: "INV-2", invoiceNumber: "INV-2026-0302", direction: "sales", partyId: "C-002", partyName: "Utkal Tech Parks Pvt", issueDate: "2026-09-18", dueDate: "2026-10-18", totalAmount: 38400, paidAmount: 0, status: "open", referenceNote: "13 days past due as of 31 Oct" },
  { id: "INV-3", invoiceNumber: "INV-2026-0289", direction: "sales", partyId: "C-006", partyName: "Corner Book Depot", issueDate: "2026-08-05", dueDate: "2026-09-04", totalAmount: 21500, paidAmount: 5000, status: "open", referenceNote: "57 days past due as of 31 Oct" },
  { id: "INV-4", invoiceNumber: "INV-2026-0318", direction: "sales", partyId: "C-001", partyName: "Kalinga Academy Trust", issueDate: "2026-10-24", dueDate: "2026-11-23", totalAmount: 46200, paidAmount: 46200, status: "paid", referenceNote: "Settled via NEFT (synthetic)" },
  { id: "INV-5", invoiceNumber: "PINV-2026-088", direction: "purchase", partyId: "SUP-01", partyName: "PaperWorld", issueDate: "2026-10-04", dueDate: "2026-11-03", totalAmount: 26300, paidAmount: 0, status: "open", referenceNote: "₹1,500 higher than PO-2026-088 (₹24,800) — review in Sentinel" },
  { id: "INV-6", invoiceNumber: "PINV-2026-081", direction: "purchase", partyId: "SUP-02", partyName: "InkCraft India", issueDate: "2026-10-05", dueDate: "2026-10-26", totalAmount: 3200, paidAmount: 0, status: "open", referenceNote: "5 days past due as of 31 Oct" },
  { id: "INV-7", invoiceNumber: "PINV-2026-081-B", direction: "purchase", partyId: "SUP-02", partyName: "InkCraft India", issueDate: "2026-10-06", dueDate: "2026-10-27", totalAmount: 3200, paidAmount: 3200, status: "paid", referenceNote: "Possible duplicate payment candidate" },
  { id: "INV-8", invoiceNumber: "PINV-2026-097", direction: "purchase", partyId: "SUP-05", partyName: "PackFast Logistics", issueDate: "2026-10-25", dueDate: "2026-11-08", totalAmount: 3720, paidAmount: 3720, status: "paid", referenceNote: "Matched exact to PO-2026-097" },
];

export const DEMO_RECONCILIATION: ReconciliationItem[] = [
  {
    id: "REC-01",
    kind: "po_invoice",
    leftRef: "PO-2026-088",
    rightRef: "PINV-2026-088",
    partyName: "PaperWorld",
    amountLeft: 24800,
    amountRight: 26300,
    date: "2026-10-04",
    matchStatus: "variance",
    confidence: 0.96,
    explanation: "Purchase invoice total exceeds PO-2026-088 by ₹1,500. Check whether freight or surcharge was added outside the PO line.",
    evidenceLines: [
      "PO-2026-088: 100 reams × ₹248.00 = ₹24,800.00",
      "PINV-2026-088 total: ₹26,300.00",
      "Difference: +₹1,500.00 (6.05%)",
    ],
    caveat: "A variance may reflect valid unrecorded freight or price revision. Confirm with supplier bill before action.",
  },
  {
    id: "REC-02",
    kind: "duplicate_candidate",
    leftRef: "PINV-2026-081",
    rightRef: "PINV-2026-081-B",
    partyName: "InkCraft India",
    amountLeft: 3200,
    amountRight: 3200,
    date: "2026-10-06",
    matchStatus: "duplicate_review",
    confidence: 0.89,
    explanation: "Two supplier bills with identical vendor and amount (₹3,200) issued 1 day apart referencing the same box order.",
    evidenceLines: [
      "PINV-2026-081: ₹3,200.00 dated 2026-10-05 (status: open)",
      "PINV-2026-081-B: ₹3,200.00 dated 2026-10-06 (status: paid)",
      "Same supplier ID: SUP-02 (InkCraft India)",
    ],
    caveat: "Decision support only. Two identical orders on consecutive days are possible — never treat a flag as wrongdoing.",
  },
  {
    id: "REC-03",
    kind: "invoice_payment",
    leftRef: "INV-2026-0302",
    rightRef: "No matching payment",
    partyName: "Utkal Tech Parks Pvt",
    amountLeft: 38400,
    amountRight: null,
    date: "2026-09-18",
    matchStatus: "unmatched",
    confidence: 0.99,
    explanation: "Sales invoice INV-2026-0302 has no recorded receipt and passed its due date (2026-10-18).",
    evidenceLines: [
      "Issued: 2026-09-18 | Due: 2026-10-18",
      "Invoice total: ₹38,400.00 | Receipts matched: ₹0.00",
    ],
    caveat: "A payment may exist under an unlinked narration or pending bank statement import.",
  },
  {
    id: "REC-04",
    kind: "duplicate_candidate",
    leftRef: "SUP-01 (PaperWorld)",
    rightRef: "SUP-06 (PaperWorld Distributors)",
    partyName: "PaperWorld",
    amountLeft: 24800,
    amountRight: 0,
    date: "2026-10-10",
    matchStatus: "duplicate_review",
    confidence: 0.81,
    explanation: "Vendor master contains two suppliers in Kolkata with overlapping names and paper categories.",
    evidenceLines: [
      "SUP-01: PaperWorld, Kolkata (active POs)",
      "SUP-06: PaperWorld Distributors, Kolkata",
    ],
    caveat: "Related legal entities can share brand names. Verify GST/registration details manually before merging.",
  },
  {
    id: "REC-05",
    kind: "po_invoice",
    leftRef: "PO-2026-097",
    rightRef: "PINV-2026-097",
    partyName: "PackFast Logistics",
    amountLeft: 3720,
    amountRight: 3720,
    date: "2026-10-25",
    matchStatus: "matched",
    confidence: 1.0,
    explanation: "Exact match between purchase order, invoice, and payment record.",
    evidenceLines: [
      "PO-2026-097: 120 × ₹31.00 = ₹3,720.00",
      "PINV-2026-097 paid on 2026-10-25",
    ],
    caveat: "Exact synthetic match.",
  },
  {
    id: "REC-06",
    kind: "invoice_payment",
    leftRef: "INV-2026-0318",
    rightRef: "PMT-2026-441",
    partyName: "Kalinga Academy Trust",
    amountLeft: 46200,
    amountRight: 46200,
    date: "2026-10-24",
    matchStatus: "matched",
    confidence: 1.0,
    explanation: "Exact receipt match against sales invoice INV-2026-0318.",
    evidenceLines: ["Invoice total ₹46,200.00 = Payment ₹46,200.00"],
    caveat: "Exact synthetic match.",
  },
];

export const DEMO_SCENARIOS_INITIAL: ScenarioInput[] = [
  {
    id: "SCN-1",
    name: "Modest 5% Price Lift",
    description: "Test raising average selling prices by 5% assuming a slight 2% dip in unit volume.",
    priceChangePct: 5,
    supplierCostChangePct: 0,
    demandVolumeChangePct: -2,
    monthlyOverheadDelta: 0,
    createdAt: "2026-10-26",
  },
  {
    id: "SCN-2",
    name: "Paper Supplier Cost Shock (+8%)",
    description: "Estimate margin impact if pulp/paper input costs rise 8% with flat retail pricing.",
    priceChangePct: 0,
    supplierCostChangePct: 8,
    demandVolumeChangePct: 0,
    monthlyOverheadDelta: 0,
    createdAt: "2026-10-27",
  },
  {
    id: "SCN-3",
    name: "Cuttack Expansion Push",
    description: "Add ₹18,000/month marketing & staffing spend targeting 15% higher order volume.",
    priceChangePct: 0,
    supplierCostChangePct: 2,
    demandVolumeChangePct: 15,
    monthlyOverheadDelta: 18000,
    createdAt: "2026-10-28",
  },
];

export const DEMO_DEPARTMENTS: DepartmentSummary[] = [
  {
    id: "DEP-1",
    name: "Sales & Accounts",
    headcount: 6,
    capacityUtilizationPct: 84,
    monthlyCostMaskedBand: "₹1.4L–₹1.7L (masked band)",
    monthlyBudget: 165000,
    monthlyActual: 156000,
    branchId: "BR-BBSR",
  },
  {
    id: "DEP-2",
    name: "Warehouse & Dispatch",
    headcount: 7,
    capacityUtilizationPct: 91,
    monthlyCostMaskedBand: "₹1.1L–₹1.3L (masked band)",
    monthlyBudget: 120000,
    monthlyActual: 128000,
    branchId: "BR-CTC",
  },
  {
    id: "DEP-3",
    name: "Procurement & Finance",
    headcount: 4,
    capacityUtilizationPct: 76,
    monthlyCostMaskedBand: "₹1.2L–₹1.4L (masked band)",
    monthlyBudget: 135000,
    monthlyActual: 129000,
    branchId: "BR-BBSR",
  },
  {
    id: "DEP-4",
    name: "Store Operations",
    headcount: 5,
    capacityUtilizationPct: 79,
    monthlyCostMaskedBand: "₹0.8L–₹1.0L (masked band)",
    monthlyBudget: 95000,
    monthlyActual: 91000,
    branchId: "BR-CTC",
  },
];

export const DEMO_IMPORT_PREVIEW_ROWS: ImportPreviewRow[] = [
  {
    rowNumber: 1,
    dateRaw: "2026-10-05",
    skuRaw: "BB-PEN-001",
    qtyRaw: "10",
    amountRaw: "1200",
    status: "valid",
    message: "Matches canonical sales schema.",
  },
  {
    rowNumber: 2,
    dateRaw: "05/10/2026",
    skuRaw: "bb-pen-001",
    qtyRaw: "10",
    amountRaw: "1,200.00",
    status: "possible_duplicate",
    issueCode: "POSSIBLE_DUPLICATE",
    message: "Same SKU, qty and amount as row 1 after date/number normalisation.",
  },
  {
    rowNumber: 3,
    dateRaw: "2026-10-06",
    skuRaw: "BB-NBK-014",
    qtyRaw: "(empty)",
    amountRaw: "650",
    status: "error",
    issueCode: "MISSING_VALUE",
    message: "Quantity is blank (never auto-filled with zero).",
  },
  {
    rowNumber: 4,
    dateRaw: "2026-10-07",
    skuRaw: "BB-XYZ-999",
    qtyRaw: "2",
    amountRaw: "300",
    status: "error",
    issueCode: "UNKNOWN_PRODUCT",
    message: "SKU not found in Bluebird catalogue.",
  },
  {
    rowNumber: 5,
    dateRaw: "2026-10-09",
    skuRaw: "BB-STP-007",
    qtyRaw: "1",
    amountRaw: "₹180",
    status: "valid",
    message: "Currency symbol stripped during preview normalisation.",
  },
];

export const DEMO_IMPORT_HISTORY: ImportJobDemo[] = [
  {
    id: "IMP-2026-014",
    fileName: "sales_oct_messy_sample.csv",
    kind: "sales",
    uploadedAt: "2026-10-28 14:20 IST",
    rowsTotal: 5,
    rowsValid: 2,
    rowsError: 2,
    status: "preview_ready",
  },
  {
    id: "IMP-2026-013",
    fileName: "paperworld_oct_supply_bill.pdf",
    kind: "invoice_pdf",
    uploadedAt: "2026-10-24 11:05 IST",
    rowsTotal: 1,
    rowsValid: 1,
    rowsError: 0,
    status: "demo_reviewed",
  },
  {
    id: "IMP-2026-012",
    fileName: "scanned_receipt_old.pdf",
    kind: "invoice_pdf",
    uploadedAt: "2026-10-19 16:40 IST",
    rowsTotal: 0,
    rowsValid: 0,
    rowsError: 0,
    status: "needs_ocr",
  },
  {
    id: "IMP-2026-011",
    fileName: "products_opening_q4.xlsx",
    kind: "products",
    uploadedAt: "2026-10-01 09:15 IST",
    rowsTotal: 12,
    rowsValid: 11,
    rowsError: 1,
    status: "demo_reviewed",
  },
];

export const DEMO_CONNECTORS: ConnectorDemo[] = [
  { id: "CON-1", name: "Tally / Accounting Export", category: "Accounting", status: "Simulated Adapter", lastSyncNote: "No real external API contacted" },
  { id: "CON-2", name: "Retail POS Feed", category: "POS", status: "Simulated Adapter", lastSyncNote: "Demo preview only" },
  { id: "CON-3", name: "E-Commerce Order Sync", category: "E-Commerce", status: "Not Connected", lastSyncNote: "Future integration backlog" },
  { id: "CON-4", name: "Warehouse ERP Bridge", category: "ERP", status: "Not Connected", lastSyncNote: "Future integration backlog" },
];

export const DEMO_WORKFLOWS: WorkflowDemo[] = [
  {
    id: "WF-1",
    name: "Low-Stock Draft Purchase Request",
    trigger: "stock.below_reorder (on-hand < reorder level)",
    action: "Create internal draft PO request awaiting approval",
    requiresApproval: true,
    enabled: true,
    category: "Inventory",
  },
  {
    id: "WF-2",
    name: "Overdue Invoice Reminder Draft",
    trigger: "invoice.overdue (> 10 days past due)",
    action: "Write simulated reminder to local outbox (no email sent)",
    requiresApproval: true,
    enabled: true,
    category: "Finance",
  },
  {
    id: "WF-3",
    name: "Weekly Inventory Digest",
    trigger: "schedule.weekly (Monday 09:00 IST)",
    action: "Generate read-only summary snapshot",
    requiresApproval: false,
    enabled: false,
    category: "Reporting",
  },
];

export const DEMO_APPROVALS: ApprovalDemo[] = [
  {
    id: "APR-101",
    workflowId: "WF-1",
    workflowName: "Low-Stock Draft Purchase Request",
    requestedAction: "Draft PO for 50 boxes of BB-PEN-001 (InkCraft India)",
    contextSummary: "Current stock 42 boxes is strictly below reorder level 50.",
    requestedAt: "2026-10-29 10:15 IST",
    severity: "warning",
    initialStatus: "pending",
  },
  {
    id: "APR-102",
    workflowId: "WF-1",
    workflowName: "Low-Stock Draft Purchase Request",
    requestedAction: "Draft PO for 30 cartridges of BB-INK-030 (InkCraft India)",
    contextSummary: "Product is stocked out (0 on hand; PO-2026-092 already ordered).",
    requestedAt: "2026-10-29 10:20 IST",
    severity: "warning",
    initialStatus: "pending",
  },
  {
    id: "APR-103",
    workflowId: "WF-2",
    workflowName: "Overdue Invoice Reminder Draft",
    requestedAction: "Queue simulated payment reminder for INV-2026-0302 (Utkal Tech Parks Pvt)",
    contextSummary: "₹38,400 open balance, 13 days past due as of 31 Oct 2026.",
    requestedAt: "2026-10-30 09:00 IST",
    severity: "info",
    initialStatus: "pending",
  },
];

export const DEMO_WORKFLOW_RUNS: WorkflowRunDemo[] = [
  { id: "RUN-1", workflowName: "Low-Stock Draft Purchase Request", ranAt: "2026-10-29 10:15 IST", status: "waiting_approval", note: "Created APR-101 (no supplier contacted)." },
  { id: "RUN-2", workflowName: "Overdue Invoice Reminder Draft", ranAt: "2026-10-30 09:00 IST", status: "waiting_approval", note: "Created APR-103 (simulated outbox only)." },
  { id: "RUN-3", workflowName: "Weekly Inventory Digest", ranAt: "2026-10-26 09:00 IST", status: "completed_simulated", note: "Demonstration snapshot logged locally." },
];

export const DEMO_AUDIT_RECORDS: AuditRecordDemo[] = [
  { id: "AUD-1", occurredAt: "2026-10-30 14:10 IST", actor: "demo.owner@bluebird.local", action: "demo.export_preview", entity: "ProfitPilot CSV (demo)", severity: "info", detail: "Illustrative audit log record — not persisted to PostgreSQL." },
  { id: "AUD-2", occurredAt: "2026-10-29 10:22 IST", actor: "system.workflow_demo", action: "approval.created", entity: "APR-101 (BB-PEN-001)", severity: "warning", detail: "Pending human approval for draft purchase request." },
  { id: "AUD-3", occurredAt: "2026-10-28 14:20 IST", actor: "demo.finance@bluebird.local", action: "import.preview_ready", entity: "IMP-2026-014", severity: "info", detail: "2 validation errors caught before confirmation." },
  { id: "AUD-4", occurredAt: "2026-10-25 16:05 IST", actor: "demo.inventory@bluebird.local", action: "stock.write_off_logged", entity: "WO-2026-003 (BB-INK-030)", severity: "warning", detail: "Reason recorded: leaked seal damaged in storage." },
];

export const DEMO_GOVERNANCE_REVIEWS: GovernanceReviewCard[] = [
  { id: "GOV-1", title: "Multi-Tenant Auth, MFA & RLS (M2)", status: "Planned (M2)", owner: "Engineering / Security Reviewer", summary: "Paused during P01–P10 single-workspace synthetic prototype; mandatory before real data." },
  { id: "GOV-2", title: "Finance & Inventory Definitions (O-2)", status: "Qualified Review", owner: "Qualified Accountant", summary: "fin-defs-v1 & inv-defs-v1 remain PROPOSED until formal accounting review." },
  { id: "GOV-3", title: "Dependency Audit (next@15.1.6)", status: "Pending Approval", owner: "Project Owner", summary: "npm audit --omit=dev flagged 3 runtime advisories (2 high, 1 critical); fix: next@15.5.31." },
  { id: "GOV-4", title: "Object Storage Image (D15)", status: "Pending Approval", owner: "Project Owner", summary: "minio/minio removed from Docker Hub; choose Chainguard MinIO, RustFS, or SeaweedFS." },
  { id: "GOV-5", title: "Restricted DB Runtime Role", status: "Active (Local)", owner: "Platform Setup", summary: "nexora_app verified rolsuper=f and rolbypassrls=f in local PostgreSQL." },
  { id: "GOV-6", title: "Privacy, Legal, Pen-Test & DR", status: "Qualified Review", owner: "Legal / Security Specialists", summary: "FUTURE backlog items required prior to handling any real SME data." },
];

/**
 * Explicitly illustrative forecast examples for Nexora Pulse P03 UI preview.
 * Real seasonal naive + Statsmodels ETS training & evaluation arrive in P09.
 */
export const DEMO_FORECAST_EXAMPLES: ForecastExampleSeries[] = [
  {
    id: "fc-rev",
    targetType: "revenue",
    label: "Total Monthly Revenue (Illustrative Example)",
    unit: "INR",
    statusLabel: "Illustrative Example Only — Not Evaluated",
    notes: [
      "Historical values shown in P03 come from the synthetic Bluebird Stationers dataset.",
      "Future curve and bands are hand-constructed illustrative UI examples — NO model has been trained or evaluated yet.",
      "Real seasonal naive baseline and Statsmodels ETS (Holt-Winters) runs with computed MAE/RMSE/WAPE start in milestone P09.",
    ],
    points: [
      { period: "2026-05", actual: 168000 },
      { period: "2026-06", actual: 214000 },
      { period: "2026-07", actual: 252000 },
      { period: "2026-08", actual: 239000 },
      { period: "2026-09", actual: 247000 },
      { period: "2026-10", actual: 274000 },
      { period: "2026-11", seasonalNaive: 212000, statisticalExample: 229000, lower: 198000, upper: 260000 },
      { period: "2026-12", seasonalNaive: 186000, statisticalExample: 201000, lower: 167000, upper: 235000 },
      { period: "2027-01", seasonalNaive: 198000, statisticalExample: 216000, lower: 179000, upper: 253000 },
      { period: "2027-02", seasonalNaive: 191000, statisticalExample: 209000, lower: 169000, upper: 249000 },
      { period: "2027-03", seasonalNaive: 226000, statisticalExample: 244000, lower: 201000, upper: 287000 },
      { period: "2027-04", seasonalNaive: 210000, statisticalExample: 228000, lower: 183000, upper: 273000 },
    ],
  },
  {
    id: "fc-pen",
    targetType: "demand",
    sku: "BB-PEN-001",
    label: "Blue Gel Pen Demand (BB-PEN-001)",
    unit: "units",
    statusLabel: "Illustrative Example Only — Not Evaluated",
    notes: [
      "Illustrative demand preview for layout testing only. Actual demand series & Statsmodels runs arrive in P09.",
    ],
    points: [
      { period: "2026-05", actual: 46 },
      { period: "2026-06", actual: 64 },
      { period: "2026-07", actual: 78 },
      { period: "2026-08", actual: 72 },
      { period: "2026-09", actual: 75 },
      { period: "2026-10", actual: 84 },
      { period: "2026-11", seasonalNaive: 66, statisticalExample: 71, lower: 58, upper: 84 },
      { period: "2026-12", seasonalNaive: 54, statisticalExample: 59, lower: 45, upper: 73 },
      { period: "2027-01", seasonalNaive: 60, statisticalExample: 65, lower: 49, upper: 81 },
      { period: "2027-02", seasonalNaive: 58, statisticalExample: 62, lower: 45, upper: 79 },
      { period: "2027-03", seasonalNaive: 70, statisticalExample: 74, lower: 55, upper: 93 },
      { period: "2027-04", seasonalNaive: 62, statisticalExample: 67, lower: 47, upper: 87 },
    ],
  },
  {
    id: "fc-pap",
    targetType: "demand",
    sku: "BB-PAP-100",
    label: "A4 Paper Ream Demand (BB-PAP-100)",
    unit: "units",
    statusLabel: "Illustrative Example Only — Not Evaluated",
    notes: [
      "Illustrative demand preview for layout testing only. Actual demand series & Statsmodels runs arrive in P09.",
    ],
    points: [
      { period: "2026-05", actual: 52 },
      { period: "2026-06", actual: 68 },
      { period: "2026-07", actual: 82 },
      { period: "2026-08", actual: 76 },
      { period: "2026-09", actual: 85 },
      { period: "2026-10", actual: 94 },
      { period: "2026-11", seasonalNaive: 74, statisticalExample: 79, lower: 66, upper: 92 },
      { period: "2026-12", seasonalNaive: 64, statisticalExample: 69, lower: 55, upper: 83 },
      { period: "2027-01", seasonalNaive: 69, statisticalExample: 75, lower: 59, upper: 91 },
      { period: "2027-02", seasonalNaive: 66, statisticalExample: 72, lower: 55, upper: 89 },
      { period: "2027-03", seasonalNaive: 79, statisticalExample: 84, lower: 65, upper: 103 },
      { period: "2027-04", seasonalNaive: 71, statisticalExample: 77, lower: 57, upper: 97 },
    ],
  },
];
