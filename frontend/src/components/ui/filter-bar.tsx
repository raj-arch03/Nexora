import * as React from "react";
import { cn } from "@/lib/utils";

interface FilterBarProps {
  children: React.ReactNode;
  className?: string;
}

/** Responsive container for period pickers, search inputs, and dropdown filters. */
export function FilterBar({ children, className }: FilterBarProps) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E2E8F0] bg-white px-4 py-3 shadow-card dark:border-slate-800/80 dark:bg-[#111A2E]",
        className
      )}
    >
      {children}
    </div>
  );
}
