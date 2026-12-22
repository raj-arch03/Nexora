import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface StatCardProps {
  label: string;
  value?: string;
  subtitle?: string;
  badge?: React.ReactNode;
  accent?: "indigo" | "teal" | "amber" | "rose" | "neutral";
  className?: string;
}

const ACCENT_BAR: Record<NonNullable<StatCardProps["accent"]>, string> = {
  indigo: "bg-brand-600",
  teal: "bg-accent-600",
  amber: "bg-amber-500",
  rose: "bg-rose-500",
  neutral: "bg-transparent",
};

/**
 * Executive KPI card primitive.
 * Defaults value to '—' so empty/incomplete states never invent fake numbers.
 */
export function StatCard({
  label,
  value = "—",
  subtitle,
  badge,
  accent = "neutral",
  className,
}: StatCardProps) {
  return (
    <Card
      className={cn(
        "relative h-full overflow-hidden transition-shadow hover:shadow-elevated",
        className
      )}
    >
      {accent !== "neutral" ? (
        <span
          aria-hidden="true"
          className={cn("absolute inset-x-0 top-0 h-[2.5px]", ACCENT_BAR[accent])}
        />
      ) : null}
      <CardContent className="p-5">
        <div className="flex items-start justify-between gap-2">
          <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-slate-500 dark:text-slate-400">
            {label}
          </p>
          {badge}
        </div>
        <p className="mt-2.5 text-[24px] font-semibold tracking-tight text-[#17243B] tabular-nums dark:text-white">
          {value}
        </p>
        {subtitle ? (
          <p className="mt-1.5 text-xs leading-snug text-slate-500 dark:text-slate-400">{subtitle}</p>
        ) : null}
      </CardContent>
    </Card>
  );
}
