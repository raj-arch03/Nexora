import {
  Activity,
  BarChart3,
  Boxes,
  GitBranch,
  LayoutDashboard,
  MessageSquare,
  Network,
  Plug,
  Settings,
  ShieldAlert,
  ShieldCheck,
  TrendingUp,
  UserCog,
  Users,
  Workflow,
} from "lucide-react";
import type { ModuleIconName } from "@/types/api";

interface ModuleIconProps {
  name: ModuleIconName;
  className?: string;
}

export function ModuleIcon({ name, className = "h-4 w-4 shrink-0" }: ModuleIconProps) {
  switch (name) {
    case "layout-dashboard":
      return <LayoutDashboard className={className} aria-hidden="true" />;
    case "bar-chart-3":
      return <BarChart3 className={className} aria-hidden="true" />;
    case "trending-up":
      return <TrendingUp className={className} aria-hidden="true" />;
    case "boxes":
      return <Boxes className={className} aria-hidden="true" />;
    case "activity":
      return <Activity className={className} aria-hidden="true" />;
    case "shield-alert":
      return <ShieldAlert className={className} aria-hidden="true" />;
    case "users":
      return <Users className={className} aria-hidden="true" />;
    case "git-branch":
      return <GitBranch className={className} aria-hidden="true" />;
    case "user-cog":
      return <UserCog className={className} aria-hidden="true" />;
    case "plug":
      return <Plug className={className} aria-hidden="true" />;
    case "workflow":
      return <Workflow className={className} aria-hidden="true" />;
    case "shield-check":
      return <ShieldCheck className={className} aria-hidden="true" />;
    case "network":
      return <Network className={className} aria-hidden="true" />;
    case "message-square":
      return <MessageSquare className={className} aria-hidden="true" />;
    case "settings":
      return <Settings className={className} aria-hidden="true" />;
  }
}
