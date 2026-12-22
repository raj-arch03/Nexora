/** Shared API response and navigation types for Nexora frontend. */

export interface DatabaseCheck {
  status: "connected" | "unreachable" | "error" | string;
  detail: string;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  milestone: string;
  currency: string;
  timezone: string;
  timestamp: string;
  database: DatabaseCheck;
}

export type ImplementationClass = "IMPLEMENTED" | "SIMULATED" | "FUTURE";

export type PrototypeMode =
  | "overview"
  | "integrated-target"
  | "ai-assistant"
  | "demo"
  | "future-concept";

export type ModuleGroup =
  | "Workspace"
  | "Analytics"
  | "Intelligence"
  | "More Modules";

export type ModuleIconName =
  | "layout-dashboard"
  | "bar-chart-3"
  | "trending-up"
  | "boxes"
  | "activity"
  | "shield-alert"
  | "users"
  | "git-branch"
  | "user-cog"
  | "plug"
  | "workflow"
  | "shield-check"
  | "network"
  | "message-square"
  | "settings";

export interface ModuleItem {
  id: string;
  href: string;
  label: string;
  shortLabel?: string;
  summary: string;
  group: ModuleGroup;
  icon: ModuleIconName;
  /** Target milestone in docs/PROTOTYPE_ROADMAP.md (e.g. P06, P03). */
  milestone: string;
  /** Target implementation class in the prototype scope. */
  targetClass: ImplementationClass;
  prototypeMode: PrototypeMode;
  /** Honest badge shown inside the sidebar and page header during P02. */
  badgeLabel: string;
  plannedFeatures: string[];
  disclaimer?: string;
}

export interface BreadcrumbItem {
  label: string;
  href?: string;
}
