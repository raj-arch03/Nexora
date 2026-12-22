import * as React from "react";
import { ChevronDown, Database } from "lucide-react";
import { cn } from "@/lib/utils";

interface TechnicalDetailsProps {
  summaryLabel: string;
  badges?: React.ReactNode;
  children?: React.ReactNode;
  className?: string;
}

/**
 * Compact expandable metadata bar for live analytics modules.
 * Keeps headers executive while preserving full provenance, definition versions, and reference dates.
 */
export function TechnicalDetails({
  summaryLabel,
  badges,
  children,
  className,
}: TechnicalDetailsProps) {
  return (
    <details
      className={cn(
        "group rounded-xl border border-[#E2E8F0] bg-white/80 px-4 py-2 text-xs text-slate-600 dark:border-slate-800/80 dark:bg-[#111A2E]/70 dark:text-slate-300",
        className
      )}
    >
      <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-2">
        <span className="inline-flex items-center gap-2 font-medium text-[#17243B] dark:text-slate-200">
          <Database className="h-3.5 w-3.5 shrink-0 text-accent-600 dark:text-teal-400" aria-hidden="true" />
          <span>{summaryLabel}</span>
        </span>
        <span className="flex flex-wrap items-center gap-2">
          {badges}
          <ChevronDown
            className="h-3.5 w-3.5 text-slate-400 transition-transform group-open:rotate-180"
            aria-hidden="true"
          />
        </span>
      </summary>
      {children ? (
        <div className="mt-2.5 border-t border-[#E2E8F0]/80 pt-2.5 text-[11px] leading-relaxed text-slate-500 dark:border-slate-800 dark:text-slate-400">
          {children}
        </div>
      ) : null}
    </details>
  );
}
