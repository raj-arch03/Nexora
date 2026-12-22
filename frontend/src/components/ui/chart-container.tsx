import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/states";
import { cn } from "@/lib/utils";

interface ChartContainerProps {
  title: string;
  description?: string;
  badge?: React.ReactNode;
  children?: React.ReactNode;
  emptyTitle?: string;
  emptyDescription?: string;
  className?: string;
}

/** Clean executive chart frame wrapping Recharts visualisations. */
export function ChartContainer({
  title,
  description,
  badge,
  children,
  emptyTitle = "No chart data available",
  emptyDescription = "Adjust the selected period or filters to load data.",
  className,
}: ChartContainerProps) {
  return (
    <Card className={cn("h-full", className)}>
      <CardHeader className="flex flex-row items-start justify-between gap-3 pb-3">
        <div className="min-w-0">
          <CardTitle className="text-[14px]">{title}</CardTitle>
          {description ? <CardDescription>{description}</CardDescription> : null}
        </div>
        {badge ? <div className="shrink-0">{badge}</div> : null}
      </CardHeader>
      <CardContent>
        {children ?? (
          <EmptyState title={emptyTitle} description={emptyDescription} className="min-h-[180px]" />
        )}
      </CardContent>
    </Card>
  );
}
