import * as React from "react";
import { cn } from "@/lib/utils";

export type BadgeVariant =
  | "default"
  | "success"
  | "warning"
  | "danger"
  | "muted"
  | "info"
  | "simulated";

const variantStyles: Record<BadgeVariant, string> = {
  default:
    "bg-brand-50 text-brand-600 border-brand-100 dark:bg-indigo-950/60 dark:text-indigo-300 dark:border-indigo-900",
  info:
    "bg-accent-50 text-accent-700 border-accent-100 dark:bg-teal-950/60 dark:text-teal-300 dark:border-teal-900",
  success:
    "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-900",
  warning:
    "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-900",
  simulated:
    "bg-indigo-50/70 text-brand-700 border-indigo-200/80 dark:bg-indigo-950/50 dark:text-indigo-300 dark:border-indigo-900",
  danger:
    "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-900",
  muted:
    "bg-slate-100 text-slate-600 border-[#E2E8F0] dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
};

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
}

export function Badge({ className, variant = "default", ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-[11px] font-medium",
        variantStyles[variant],
        className
      )}
      {...props}
    />
  );
}
