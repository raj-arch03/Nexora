import Link from "next/link";
import { ArrowLeft, CheckSquare, Info } from "lucide-react";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ChartContainer } from "@/components/ui/chart-container";
import { PageHeader } from "@/components/ui/page-header";
import { StatCard } from "@/components/ui/stat-card";
import type { ModuleItem } from "@/types/api";

function badgeVariantFor(item: ModuleItem): BadgeVariant {
  if (item.prototypeMode === "integrated-target") return "info";
  if (item.prototypeMode === "future-concept") return "muted";
  return "simulated";
}

interface ModulePlaceholderProps {
  moduleItem: ModuleItem;
}

/**
 * Honest P02 placeholder page for modules whose full screens are scheduled for P03
 * and whose live backend/DB/ML integration (for the 4 integrated modules) starts in P06–P09.
 * Never displays fabricated numbers or pretends features are already connected.
 */
export function ModulePlaceholder({ moduleItem }: ModulePlaceholderProps) {
  const isIntegratedTarget = moduleItem.prototypeMode === "integrated-target";
  const isFutureConcept = moduleItem.prototypeMode === "future-concept";

  return (
    <div className="space-y-6">
      <PageHeader
        title={moduleItem.label}
        description={moduleItem.summary}
        badges={
          <>
            <Badge variant={badgeVariantFor(moduleItem)}>{moduleItem.badgeLabel}</Badge>
            <Badge variant="muted">
              {isFutureConcept ? "FUTURE (Concept Only)" : `Class: ${moduleItem.targetClass}`}
            </Badge>
          </>
        }
        actions={
          <Link
            href="/"
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Overview
          </Link>
        }
      />

      <div
        className={
          isIntegratedTarget
            ? "flex items-start gap-3 rounded-xl border border-sky-200 bg-sky-50/80 p-4 text-sm text-sky-900 dark:border-sky-900/70 dark:bg-sky-950/40 dark:text-sky-200"
            : isFutureConcept
              ? "flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-100/80 p-4 text-sm text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
              : "flex items-start gap-3 rounded-xl border border-violet-200 bg-violet-50/80 p-4 text-sm text-violet-900 dark:border-violet-900/70 dark:bg-violet-950/40 dark:text-violet-200"
        }
      >
        <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <p>
          {isIntegratedTarget
            ? `Placeholder route created in P02. Visual screen preview arrives in P03 (clearly labelled demo data) and live FastAPI + PostgreSQL integration arrives in ${moduleItem.milestone}. No placeholder figures are shown here.`
            : moduleItem.disclaimer ??
              "Placeholder route created in P02. Synthetic demonstration screen arrives in P03."}
        </p>
      </div>

      {/* Reusable layout slot preview — explicitly empty, no fake data */}
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Primary Metric" subtitle="Awaiting P03 UI / data binding" />
        <StatCard label="Secondary Metric" subtitle="Awaiting P03 UI / data binding" />
        <StatCard
          label="Data Source"
          value={isIntegratedTarget ? moduleItem.milestone : isFutureConcept ? "Concept" : "Demo"}
          subtitle={
            isIntegratedTarget
              ? "Target: PostgreSQL (synthetic)"
              : isFutureConcept
                ? "Not built in prototype"
                : "Target: Local demo state (P03)"
          }
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <CheckSquare className="h-4 w-4 text-brand-600 dark:text-blue-400" aria-hidden="true" />
              Planned Capabilities
            </CardTitle>
            <CardDescription>
              Scope tracked in <code>docs/PROTOTYPE_ROADMAP.md</code>.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2.5 text-sm text-slate-700 dark:text-slate-300">
              {moduleItem.plannedFeatures.map((feature) => (
                <li key={feature} className="flex items-start gap-2">
                  <span
                    className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-slate-400 dark:bg-slate-500"
                    aria-hidden="true"
                  />
                  <span>{feature}</span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <div className="lg:col-span-3">
          <ChartContainer
            title={`${moduleItem.label} Workspace Preview`}
            description="Charts, tables, filters, and detail views will mount inside this reusable layout container."
            badge={<Badge variant="muted">{moduleItem.milestone}</Badge>}
            emptyTitle="No module screen built in P02"
            emptyDescription={
              isIntegratedTarget
                ? `The interactive Recharts UI preview is scheduled for P03, and live backend integration is scheduled for ${moduleItem.milestone}.`
                : `The interactive demonstration preview is scheduled for P03 using clearly labelled synthetic data.`
            }
          />
        </div>
      </div>
    </div>
  );
}
