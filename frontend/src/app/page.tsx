import Link from "next/link";
import { ArrowRight, BarChart3, ShieldCheck, Sparkles } from "lucide-react";
import { BackendHealthCard } from "@/components/health/backend-health-card";
import { ModuleIcon } from "@/components/layout/module-icon";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { DEMO_MODULES, INTEGRATED_MODULES } from "@/lib/modules";

export default function OverviewPage() {
  const moreModules = DEMO_MODULES.filter((item) => item.group === "More Modules");

  return (
    <div className="space-y-7">
      <PageHeader
        title="Overview"
        description="Executive workspace for Bluebird Stationers (synthetic data). Track financial performance, inventory health, demand forecasts, and evidence-backed insights."
        badges={<Badge variant="muted">Synthetic Workspace · INR</Badge>}
        actions={
          <Link
            href="/nexora-ai"
            className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-brand-600 px-4 text-xs font-medium text-white shadow-sm transition hover:bg-brand-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
          >
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Ask Nexora AI
          </Link>
        }
      />

      {/* Executive highlight strip */}
      <div className="grid gap-4 sm:grid-cols-3">
        <Card className="relative overflow-hidden p-5">
          <span aria-hidden="true" className="absolute inset-x-0 top-0 h-[2.5px] bg-brand-600" />
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-slate-500 dark:text-slate-400">
              Live Analytics
            </span>
            <BarChart3 className="h-4 w-4 text-brand-600 dark:text-indigo-400" aria-hidden="true" />
          </div>
          <p className="mt-2 text-xl font-semibold tracking-tight text-[#17243B] dark:text-white">
            4 Core Modules
          </p>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            NeuroBiz · ProfitPilot · SupplyIQ · Pulse
          </p>
        </Card>

        <Card className="relative overflow-hidden p-5">
          <span aria-hidden="true" className="absolute inset-x-0 top-0 h-[2.5px] bg-accent-600" />
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-slate-500 dark:text-slate-400">
              Intelligence
            </span>
            <Sparkles className="h-4 w-4 text-accent-600 dark:text-teal-400" aria-hidden="true" />
          </div>
          <p className="mt-2 text-xl font-semibold tracking-tight text-[#17243B] dark:text-white">
            Nexora AI Assistant
          </p>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Verified answers with traceable citations
          </p>
        </Card>

        <Card className="relative overflow-hidden p-5">
          <span aria-hidden="true" className="absolute inset-x-0 top-0 h-[2.5px] bg-slate-300 dark:bg-slate-600" />
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-slate-500 dark:text-slate-400">
              Reporting Window
            </span>
            <ShieldCheck className="h-4 w-4 text-slate-400" aria-hidden="true" />
          </div>
          <p className="mt-2 text-xl font-semibold tracking-tight text-[#17243B] dark:text-white">
            Jan 2025 – Oct 2026
          </p>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Reference date 2026-10-31 · Synthetic data
          </p>
        </Card>
      </div>

      {/* Analytics modules */}
      <section className="space-y-3.5">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-[15px] font-semibold tracking-tight text-[#17243B] dark:text-white">
              Analytics
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Connected to PostgreSQL and deterministic reporting services.
            </p>
          </div>
          <Badge variant="info">Live Data</Badge>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {INTEGRATED_MODULES.map((item) => (
            <Link
              key={item.id}
              href={item.href}
              className="group block rounded-2xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
            >
              <Card className="h-full transition group-hover:border-brand-500/50 group-hover:shadow-elevated dark:group-hover:border-indigo-700">
                <CardHeader className="p-5 pb-2">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-600 ring-1 ring-inset ring-brand-100 dark:bg-indigo-950/60 dark:text-indigo-300 dark:ring-indigo-900">
                    <ModuleIcon name={item.icon} />
                  </div>
                  <CardTitle className="mt-4 text-[14.5px]">{item.label}</CardTitle>
                  <CardDescription className="text-xs leading-relaxed">
                    {item.summary}
                  </CardDescription>
                </CardHeader>
                <CardContent className="p-5 pt-2">
                  <span className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 transition group-hover:gap-1.5 dark:text-indigo-400">
                    Open module
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </span>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      </section>

      {/* More modules */}
      <section className="space-y-3.5">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-[15px] font-semibold tracking-tight text-[#17243B] dark:text-white">
              More Modules
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Interactive demonstrations and concept previews running on synthetic browser data.
            </p>
          </div>
          <Badge variant="simulated">Demo &amp; Concept</Badge>
        </div>

        <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          {moreModules.map((item) => (
            <Link
              key={item.id}
              href={item.href}
              className="group block rounded-2xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
            >
              <Card className="h-full transition group-hover:border-slate-300 group-hover:shadow-elevated dark:group-hover:border-slate-700">
                <CardHeader className="p-4">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex min-w-0 items-center gap-2.5">
                      <ModuleIcon
                        name={item.icon}
                        className="h-4 w-4 shrink-0 text-slate-400 group-hover:text-brand-600 dark:group-hover:text-indigo-400"
                      />
                      <CardTitle className="truncate text-[13.5px]">{item.label}</CardTitle>
                    </div>
                    <Badge
                      variant={item.prototypeMode === "future-concept" ? "muted" : "simulated"}
                    >
                      {item.prototypeMode === "future-concept" ? "Concept" : "Demo"}
                    </Badge>
                  </div>
                  <CardDescription className="mt-2 line-clamp-2 text-xs leading-relaxed">
                    {item.summary}
                  </CardDescription>
                </CardHeader>
              </Card>
            </Link>
          ))}
        </div>
      </section>

      {/* Compact expandable system status */}
      <details className="group rounded-2xl border border-[#E2E8F0] bg-white px-5 py-3 shadow-card dark:border-slate-800/80 dark:bg-[#111A2E]">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-2 text-xs font-medium text-slate-600 dark:text-slate-300">
          <span>System &amp; API Diagnostics</span>
          <span className="text-[11px] text-slate-400 group-open:hidden">Show details</span>
          <span className="hidden text-[11px] text-slate-400 group-open:inline">Hide details</span>
        </summary>
        <div className="mt-4 border-t border-[#E2E8F0] pt-4 dark:border-slate-800">
          <BackendHealthCard />
        </div>
      </details>
    </div>
  );
}
