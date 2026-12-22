"use client";

import { Select } from "@/components/ui/input";
import type { PeriodKey } from "@/types/demo";

export const PERIOD_OPTIONS: Array<{ value: PeriodKey; label: string }> = [
  { value: "3m", label: "Last 3 months" },
  { value: "6m", label: "Last 6 months" },
  { value: "12m", label: "Last 12 months" },
  { value: "all", label: "All 22 months" },
];

interface PeriodSelectProps {
  value: PeriodKey;
  onChange: (value: PeriodKey) => void;
  ariaLabel?: string;
}

/** Shared reporting-period selector so NeuroBiz and ProfitPilot stay consistent. */
export function PeriodSelect({
  value,
  onChange,
  ariaLabel = "Reporting period",
}: PeriodSelectProps) {
  return (
    <Select
      aria-label={ariaLabel}
      value={value}
      onChange={(e) => onChange(e.target.value as PeriodKey)}
    >
      {PERIOD_OPTIONS.map((opt) => (
        <option key={opt.value} value={opt.value}>
          {opt.label}
        </option>
      ))}
    </Select>
  );
}
