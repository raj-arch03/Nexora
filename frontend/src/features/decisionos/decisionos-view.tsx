"use client";

import * as React from "react";
import { Plus } from "lucide-react";
import { ComparisonBarChart } from "@/components/charts/recharts-widgets";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ChartContainer } from "@/components/ui/chart-container";
import { DemoBanner } from "@/components/ui/demo-banner";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { StatCard } from "@/components/ui/stat-card";
import { formatINR, formatPercent } from "@/lib/format";
import { getDecisionOSInitialScenarios, runDecisionScenario } from "@/services/demo-data";
import type { ScenarioInput } from "@/types/demo";

export function DecisionOSView() {
  const initialScenarios = React.useMemo(() => getDecisionOSInitialScenarios(), []);
  const firstScenario = initialScenarios[0];
  const [scenarios, setScenarios] = React.useState<ScenarioInput[]>(() => initialScenarios);
  const [selectedId, setSelectedId] = React.useState<string>(firstScenario?.id ?? "SCN-1");
  const [draftName, setDraftName] = React.useState(firstScenario?.name ?? "Custom Scenario");
  const [pricePct, setPricePct] = React.useState(firstScenario?.priceChangePct ?? 0);
  const [costPct, setCostPct] = React.useState(firstScenario?.supplierCostChangePct ?? 0);
  const [volumePct, setVolumePct] = React.useState(firstScenario?.demandVolumeChangePct ?? 0);
  const [overheadDelta, setOverheadDelta] = React.useState(
    firstScenario?.monthlyOverheadDelta ?? 0
  );

  const liveDraft: ScenarioInput = React.useMemo(
    () => ({
      id: "LIVE-DRAFT",
      name: draftName.trim() || "Untitled Scenario",
      description: "Interactive browser-only scenario estimate.",
      priceChangePct: pricePct,
      supplierCostChangePct: costPct,
      demandVolumeChangePct: volumePct,
      monthlyOverheadDelta: overheadDelta,
      createdAt: "Local session",
    }),
    [draftName, pricePct, costPct, volumePct, overheadDelta]
  );

  const result = React.useMemo(() => runDecisionScenario(liveDraft), [liveDraft]);

  const loadScenario = (scn: ScenarioInput) => {
    setSelectedId(scn.id);
    setDraftName(scn.name);
    setPricePct(scn.priceChangePct);
    setCostPct(scn.supplierCostChangePct);
    setVolumePct(scn.demandVolumeChangePct);
    setOverheadDelta(scn.monthlyOverheadDelta);
  };

  const saveLocalScenario = (event: React.FormEvent) => {
    event.preventDefault();
    const id = `SCN-LOCAL-${scenarios.length + 1}`;
    const saved: ScenarioInput = { ...liveDraft, id, createdAt: "Saved locally" };
    setScenarios((prev) => [saved, ...prev]);
    setSelectedId(id);
  };

  const chartData = [
    { name: "Revenue", baseline: result.baseline.revenue, alternative: result.alternative.revenue },
    { name: "COGS", baseline: result.baseline.cogs, alternative: result.alternative.cogs },
    { name: "Gross Profit", baseline: result.baseline.grossProfit, alternative: result.alternative.grossProfit },
    { name: "Net Profit", baseline: result.baseline.netProfit, alternative: result.alternative.netProfit },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="DecisionOS"
        description="Interactive what-if scenario sandbox comparing baseline monthly averages against alternative pricing, cost, and demand assumptions."
        badges={
          <>
            <Badge variant="simulated">Demonstration Only</Badge>
            <Badge variant="muted">SIMULATED · P03</Badge>
          </>
        }
      />

      <DemoBanner
        title="Demonstration Only — Estimates Calculated Locally in Browser"
        description="Baseline comes from the shared Bluebird Stationers 12-month synthetic average. Saving a scenario stores it in React state only and never modifies business records or PostgreSQL."
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Baseline Monthly Net" value={formatINR(result.baseline.netProfit)} subtitle={`Margin ${formatPercent(result.baseline.grossMarginPct)}`} />
        <StatCard label="Scenario Monthly Net" value={formatINR(result.alternative.netProfit)} subtitle={`Margin ${formatPercent(result.alternative.grossMarginPct)}`} />
        <StatCard
          label="Net Profit Impact"
          value={`${result.deltaNetProfit >= 0 ? "+" : ""}${formatINR(result.deltaNetProfit)}`}
          subtitle="Monthly estimate vs baseline"
        />
        <StatCard
          label="Revenue Impact"
          value={`${result.deltaRevenue >= 0 ? "+" : ""}${formatINR(result.deltaRevenue)}`}
          subtitle="Assumptions shown below"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-sm">Scenario Builder</CardTitle>
            <CardDescription>Adjust inputs and save to your local demonstration list.</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={saveLocalScenario} className="space-y-4 text-xs">
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300" htmlFor="scn-name">
                  Scenario name
                </label>
                <Input id="scn-name" className="w-full" value={draftName} onChange={(e) => setDraftName(e.target.value)} />
              </div>
              <div>
                <div className="mb-1 flex justify-between">
                  <label htmlFor="scn-price" className="font-medium">Selling price change</label>
                  <span className="font-semibold">{pricePct >= 0 ? `+${pricePct}%` : `${pricePct}%`}</span>
                </div>
                <input id="scn-price" type="range" min={-20} max={25} value={pricePct} onChange={(e) => setPricePct(Number(e.target.value))} className="w-full accent-blue-600" />
              </div>
              <div>
                <div className="mb-1 flex justify-between">
                  <label htmlFor="scn-cost" className="font-medium">Supplier cost change</label>
                  <span className="font-semibold">{costPct >= 0 ? `+${costPct}%` : `${costPct}%`}</span>
                </div>
                <input id="scn-cost" type="range" min={-15} max={25} value={costPct} onChange={(e) => setCostPct(Number(e.target.value))} className="w-full accent-amber-500" />
              </div>
              <div>
                <div className="mb-1 flex justify-between">
                  <label htmlFor="scn-vol" className="font-medium">Unit volume change</label>
                  <span className="font-semibold">{volumePct >= 0 ? `+${volumePct}%` : `${volumePct}%`}</span>
                </div>
                <input id="scn-vol" type="range" min={-25} max={35} value={volumePct} onChange={(e) => setVolumePct(Number(e.target.value))} className="w-full accent-emerald-600" />
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-600 dark:text-slate-300" htmlFor="scn-oh">
                  Monthly overhead delta (INR)
                </label>
                <Input
                  id="scn-oh"
                  type="number"
                  className="w-full"
                  value={overheadDelta}
                  onChange={(e) => setOverheadDelta(Number(e.target.value) || 0)}
                />
              </div>
              <Button type="submit" variant="primary" size="md" className="w-full">
                <Plus className="h-4 w-4" aria-hidden="true" />
                Save Scenario Locally (Demo)
              </Button>
            </form>
          </CardContent>
        </Card>

        <div className="space-y-6 lg:col-span-3">
          <ChartContainer
            title="Baseline vs Alternative (Monthly Estimate)"
            description="Deterministic what-if comparison using latest 12-month synthetic average."
            badge={<Badge variant="warning">Estimate</Badge>}
          >
            <ComparisonBarChart
              data={chartData}
              leftKey="baseline"
              leftName="Baseline"
              rightKey="alternative"
              rightName="Alternative"
            />
          </ChartContainer>

          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Saved Local Scenarios ({scenarios.length})</CardTitle>
              <CardDescription>Click any scenario to load its assumptions into the builder.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {scenarios.map((scn) => (
                <button
                  key={scn.id}
                  type="button"
                  onClick={() => loadScenario(scn)}
                  className={`flex w-full items-start justify-between gap-3 rounded-lg border p-3 text-left text-xs transition ${
                    selectedId === scn.id
                      ? "border-brand-500 bg-brand-50/60 dark:border-blue-600 dark:bg-blue-950/40"
                      : "border-slate-200 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/50"
                  }`}
                >
                  <div>
                    <p className="font-semibold text-slate-900 dark:text-slate-100">{scn.name}</p>
                    <p className="mt-0.5 text-slate-500">{scn.description}</p>
                  </div>
                  <Badge variant="muted">{scn.createdAt}</Badge>
                </button>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
