import type { BreadcrumbItem, ModuleGroup, ModuleItem } from "@/types/api";

export const GROUP_ORDER: ModuleGroup[] = [
  "Workspace",
  "Analytics",
  "Intelligence",
  "More Modules",
];

/**
 * Nexora navigation catalogue.
 *
 * - Workspace: Overview (`/`) and Settings (`/settings`).
 * - Analytics: Four live PostgreSQL/Statsmodels modules (NeuroBiz, ProfitPilot, SupplyIQ, Nexora Pulse).
 * - Intelligence: Evidence-verified conversational workspace (Nexora AI).
 * - More Modules: Clearly labelled client-side demonstration and future-concept screens.
 */
export const NEXORA_MODULES: ModuleItem[] = [
  {
    id: "overview",
    href: "/",
    label: "Overview",
    shortLabel: "Overview",
    summary: "Executive workspace status, live service health, and module directory.",
    group: "Workspace",
    icon: "layout-dashboard",
    milestone: "P01–P04",
    targetClass: "IMPLEMENTED",
    prototypeMode: "overview",
    badgeLabel: "Active",
    plannedFeatures: [
      "Live FastAPI and PostgreSQL health check",
      "Executive module directory",
      "Dataset boundary and synthetic data disclosures",
    ],
  },
  // --- Four live analytics capabilities ---
  {
    id: "neurobiz",
    href: "/neurobiz",
    label: "NeuroBiz",
    summary: "Executive overview combining revenue, expenses, inventory health, and key drivers.",
    group: "Analytics",
    icon: "bar-chart-3",
    milestone: "P08",
    targetClass: "IMPLEMENTED",
    prototypeMode: "integrated-target",
    badgeLabel: "Live",
    plannedFeatures: [
      "Consolidated executive KPI summary cards",
      "Revenue and expense trend charts",
      "Inventory health and low-stock summaries",
      "Period filters and drill-downs into ProfitPilot and SupplyIQ",
    ],
  },
  {
    id: "profitpilot",
    href: "/profitpilot",
    label: "ProfitPilot",
    summary: "Revenue, operating expenses, margins, cash movement, receivables, and payables.",
    group: "Analytics",
    icon: "trending-up",
    milestone: "P06",
    targetClass: "IMPLEMENTED",
    prototypeMode: "integrated-target",
    badgeLabel: "Live",
    plannedFeatures: [
      "Revenue, operating expenses, gross profit, and margin breakdowns",
      "Cash-in, cash-out, and net cash movement view",
      "Receivables and payables aging tables",
      "Transaction and invoice detail drawers",
    ],
  },
  {
    id: "supplyiq",
    href: "/supplyiq",
    label: "SupplyIQ",
    summary: "Product catalogue, stock ledger, reorder alerts, purchase history, and valuation.",
    group: "Analytics",
    icon: "boxes",
    milestone: "P07",
    targetClass: "IMPLEMENTED",
    prototypeMode: "integrated-target",
    badgeLabel: "Live",
    plannedFeatures: [
      "Product catalogue with category and status filters",
      "Append-only stock movement ledger and current balances",
      "Low-stock, stock-out, and dead-stock reorder alerts",
      "Weighted-average inventory valuation where cost data permits",
    ],
  },
  {
    id: "pulse",
    href: "/pulse",
    label: "Nexora Pulse",
    summary: "Revenue and demand forecasting with prediction intervals and model evaluation.",
    group: "Analytics",
    icon: "activity",
    milestone: "P09",
    targetClass: "IMPLEMENTED",
    prototypeMode: "integrated-target",
    badgeLabel: "Live",
    plannedFeatures: [
      "Revenue and product demand forecasting",
      "Seasonal naive baseline compared against Statsmodels ETS",
      "Historical actuals and forecast chart with prediction interval bands",
      "Backtest evaluation metrics (MAE, RMSE, WAPE, interval coverage)",
    ],
  },
  // --- Intelligence workspace ---
  {
    id: "nexora-ai",
    href: "/nexora-ai",
    label: "Nexora AI",
    shortLabel: "AI",
    summary: "Evidence-verified conversational assistant grounded in business data and policy documents.",
    group: "Intelligence",
    icon: "message-square",
    milestone: "AI04",
    targetClass: "IMPLEMENTED",
    prototypeMode: "ai-assistant",
    badgeLabel: "Live",
    plannedFeatures: [
      "Persistent PostgreSQL conversation threads and messages",
      "Structured business retrieval across analytics modules",
      "Hybrid document retrieval with verifiable citations and abstention",
    ],
    disclaimer:
      "Uses synthetic Bluebird Stationers data and local LLM inference grounded strictly in retrieved evidence.",
  },
  // --- Workspace settings ---
  {
    id: "settings",
    href: "/settings",
    label: "Settings",
    shortLabel: "Settings",
    summary: "Workspace profile, appearance preferences, currency, and reporting defaults.",
    group: "Workspace",
    icon: "settings",
    milestone: "P03",
    targetClass: "SIMULATED",
    prototypeMode: "demo",
    badgeLabel: "Demo",
    plannedFeatures: [
      "Workspace profile display (synthetic Bluebird Stationers demo)",
      "Theme, timezone (Asia/Kolkata), and currency (INR) reference settings",
      "Local prototype data-mode configuration",
    ],
    disclaimer: "Single-workspace prototype settings preview.",
  },
  // --- Clearly labelled demonstration / concept modules ---
  {
    id: "sentinel",
    href: "/sentinel",
    label: "Nexora Sentinel",
    summary: "Reconciliation checks, duplicate candidates, and discrepancy review queue preview.",
    group: "More Modules",
    icon: "shield-alert",
    milestone: "P03",
    targetClass: "SIMULATED",
    prototypeMode: "demo",
    badgeLabel: "Demo",
    plannedFeatures: [
      "Sample invoice-to-payment reconciliation table",
      "Rule-based anomaly & duplicate flag cards",
      "Local reviewer queue preview",
    ],
    disclaimer:
      "Uses synthetic demonstration data only. Findings never accuse individuals or alter business records.",
  },
  {
    id: "customeriq",
    href: "/customeriq",
    label: "CustomerIQ",
    summary: "Customer profiles, RFM segments, repeat purchases, and retention indicators.",
    group: "More Modules",
    icon: "users",
    milestone: "P03",
    targetClass: "SIMULATED",
    prototypeMode: "demo",
    badgeLabel: "Demo",
    plannedFeatures: [
      "Customer directory with segment filters and search",
      "RFM segment breakdown chart",
      "Customer detail view with purchase history preview",
    ],
    disclaimer: "Uses synthetic demonstration data only; no real customer records or CRM sync.",
  },
  {
    id: "decisionos",
    href: "/decisionos",
    label: "DecisionOS",
    summary: "Interactive what-if pricing, supplier cost, and cash-flow scenario builder.",
    group: "More Modules",
    icon: "git-branch",
    milestone: "P03",
    targetClass: "SIMULATED",
    prototypeMode: "demo",
    badgeLabel: "Demo",
    plannedFeatures: [
      "Local pricing and supplier-cost scenario controls",
      "Baseline vs scenario comparison chart",
      "Sensitivity preview table",
    ],
    disclaimer:
      "Uses local browser calculations on synthetic demonstration data only; never writes to business tables.",
  },
  {
    id: "orgmind",
    href: "/orgmind",
    label: "OrgMind",
    summary: "Department headcount, capacity utilization, and masked workforce cost overview.",
    group: "More Modules",
    icon: "user-cog",
    milestone: "P03",
    targetClass: "SIMULATED",
    prototypeMode: "demo",
    badgeLabel: "Demo",
    plannedFeatures: [
      "Department capacity and allocation summary cards",
      "Workforce cost distribution chart",
      "Masked employee role table",
    ],
    disclaimer: "Uses fictional synthetic workforce records only; individual costs remain masked.",
  },
  {
    id: "connect",
    href: "/connect",
    label: "Nexora Connect",
    summary: "File import, column mapping, data-quality validation, and connector preview.",
    group: "More Modules",
    icon: "plug",
    milestone: "P03",
    targetClass: "SIMULATED",
    prototypeMode: "demo",
    badgeLabel: "Demo",
    plannedFeatures: [
      "Interactive upload dropzone & validation preview",
      "Sample messy-row quality report table",
      "Simulated connector cards",
    ],
    disclaimer:
      "Simulated UI preview only. No files are uploaded and no external APIs are contacted.",
  },
  {
    id: "automate",
    href: "/automate",
    label: "Nexora Automate",
    summary: "Workflow catalog, approval checkpoints, and simulated run-history preview.",
    group: "More Modules",
    icon: "workflow",
    milestone: "P03",
    targetClass: "SIMULATED",
    prototypeMode: "demo",
    badgeLabel: "Demo",
    plannedFeatures: [
      "Allowlisted trigger-and-action workflow list",
      "Approval checkpoint inbox (local state only)",
      "Simulated run history preview",
    ],
    disclaimer:
      "Simulated interface only. Actions update local browser state and never execute external operations.",
  },
  {
    id: "shield",
    href: "/shield",
    label: "Nexora Shield",
    summary: "Governance overview, synthetic audit activity, and access review checklist.",
    group: "More Modules",
    icon: "shield-check",
    milestone: "P03",
    targetClass: "SIMULATED",
    prototypeMode: "demo",
    badgeLabel: "Demo",
    plannedFeatures: [
      "Filterable synthetic audit log viewer",
      "Security event summary cards",
      "Production controls checklist",
    ],
    disclaimer: "Demonstration UI only.",
  },
  {
    id: "digital-twin",
    href: "/digital-twin",
    label: "Business Digital Twin",
    summary: "Long-term cross-module simulation concept preview.",
    group: "More Modules",
    icon: "network",
    milestone: "P03",
    targetClass: "FUTURE",
    prototypeMode: "future-concept",
    badgeLabel: "Future",
    plannedFeatures: [
      "Conceptual cross-module simulation controls",
      "Roadmap status distinguishing concept UI from live engine",
    ],
    disclaimer:
      "Future concept preview. No live digital twin simulation engine is built in this prototype.",
  },
];

export const INTEGRATED_MODULES = NEXORA_MODULES.filter(
  (item) => item.prototypeMode === "integrated-target"
);

export const DEMO_MODULES = NEXORA_MODULES.filter(
  (item) => item.prototypeMode === "demo" || item.prototypeMode === "future-concept"
);

export const AI_MODULES = NEXORA_MODULES.filter(
  (item) => item.prototypeMode === "ai-assistant"
);

/** Match the active module item from a Next.js App Router pathname. */
export function getModuleByPath(pathname: string): ModuleItem | undefined {
  const normalized = pathname.length > 1 ? pathname.replace(/\/+$/, "") : "/";
  return NEXORA_MODULES.find((item) => item.href === normalized);
}

/** Build breadcrumb items for the sticky header. */
export function getBreadcrumbs(pathname: string): BreadcrumbItem[] {
  const current = getModuleByPath(pathname);
  if (!current || current.href === "/") {
    return [{ label: "Nexora", href: "/" }, { label: "Overview" }];
  }
  return [
    { label: "Nexora", href: "/" },
    { label: current.group },
    { label: current.label },
  ];
}
