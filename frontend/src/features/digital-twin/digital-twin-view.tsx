"use client";

import * as React from "react";
import { ComparisonBarChart } from "@/components/charts/recharts-widgets";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ChartContainer } from "@/components/ui/chart-container";
import { DemoBanner } from "@/components/ui/demo-banner";
import { Select } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { StatCard } from "@/components/ui/stat-card";
import { formatINR } from "@/lib/format";
import { runDigitalTwinProjection } from "@/services/demo-data";

export function DigitalTwinView() {
  const [quarters, setQuarters] = React.useState<4 | 6 | 8>(4);
  const [growthPct, setGrowthPct] = React.useState(5);
  const [costInflationPct, setCostInflationPct] = React.useState(2);
  const [efficiencyGainPct, setEfficiencyGainPct] = React.useState(1);

  const rows = React.useMemo(
    () =>
      runDigitalTwinProjection({
        quarters,
        quarterlyGrowthPct: growthPct,
        costInflationPct,
        efficiencyGainPct,
      }),
    [quarters, growthPct, costInflationPct, efficiencyGainPct]
  );

  const totalBaseNet = rows.reduce((sum, r) => sum + r.baselineNet, 0);
  const totalSimNet = rows.reduce((sum, r) => sum + r.simulatedNet, 0);
  const delta = totalSimNet - totalBaseNet;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Business Digital Twin"
        description="Long-term multi-quarter simulation concept preview exploring linked revenue, supplier cost, and efficiency trajectories."
        badges={
          <>
            <Badge variant="muted">Future Concept</Badge>
            <Badge variant="muted">FUTURE · Backlog</Badge>
          </>
        }
      />

      <DemoBanner
        tone="future"
        title="Future Concept Preview — Not a Live Digital Twin Engine"
        description="A full cross-module Business Digital Twin is outside prototype engineering scope (docs/ROADMAP.md production backlog). Curves below are simple browser compounding illustrations starting from the Bluebird Stationers synthetic average."
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Projected Baseline Net" value={formatINR(totalBaseNet)} subtitle={`Cumulative over ${quarters} quarters`} />
        <StatCard label="Simulated Scenario Net" value={formatINR(totalSimNet)} subtitle="Illustrative concept projection" />
        <StatCard
          label="Cumulative Difference"
          value={`${delta >= 0 ? "+" : ""}${formatINR(delta)}`}
          subtitle="Concept illustration only"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-sm">Simulation Inputs (Concept)</CardTitle>
            <CardDescription>Adjust assumptions to see illustrative trajectory shifts.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div className="flex items-center justify-between">
              <label htmlFor="twin-horizon" className="font-medium">Time horizon</label>
              <Select
                id="twin-horizon"
                value={String(quarters)}
                onChange={(e) => setQuarters(Number(e.target.value) as 4 | 6 | 8)}
              >
                <option value="4">4 quarters (1 yr)</option>
                <option value="6">6 quarters (1.5 yrs)</option>
                <option value="8">8 quarters (2 yrs)</option>
              </Select>
            </div>
            <div>
              <div className="mb-1 flex justify-between">
                <label htmlFor="twin-g" className="font-medium">Quarterly revenue growth</label>
                <span className="font-semibold">+{growthPct}%</span>
              </div>
              <input id="twin-g" type="range" min={-5} max={15} value={growthPct} onChange={(e) => setGrowthPct(Number(e.target.value))} className="w-full accent-blue-600" />
            </div>
            <div>
              <div className="mb-1 flex justify-between">
                <label htmlFor="twin-c" className="font-medium">Quarterly COGS inflation</label>
                <span className="font-semibold">+{costInflationPct}%</span>
              </div>
              <input id="twin-c" type="range" min={0} max={12} value={costInflationPct} onChange={(e) => setCostInflationPct(Number(e.target.value))} className="w-full accent-amber-500" />
            </div>
            <div>
              <div className="mb-1 flex justify-between">
                <label htmlFor="twin-e" className="font-medium">OpEx efficiency gain / qtr</label>
                <span className="font-semibold">{efficiencyGainPct}%</span>
              </div>
              <input id="twin-e" type="range" min={0} max={6} value={efficiencyGainPct} onChange={(e) => setEfficiencyGainPct(Number(e.target.value))} className="w-full accent-emerald-600" />
            </div>
          </CardContent>
        </Card>

        <div className="space-y-6 lg:col-span-3">
          <ChartContainer
            title="Baseline vs Simulated Revenue"
            description="Illustrative quarterly compounding starting from synthetic Bluebird baseline."
            badge={<Badge variant="muted">Future Concept</Badge>}
          >
            <ComparisonBarChart
              data={rows.map((r) => ({ name: r.quarter, baseline: r.baselineRevenue, simulated: r.simulatedRevenue }))}
              leftKey="baseline"
              leftName="Baseline"
              rightKey="simulated"
              rightName="Simulated Concept"
            />
          </ChartContainer>

          <ChartContainer
            title="Baseline vs Simulated Net Profit"
            description="Simple deterministic illustration — not a calibrated economic model."
          >
            <ComparisonBarChart
              data={rows.map((r) => ({ name: r.quarter, baseline: r.baselineNet, simulated: r.simulatedNet }))}
              leftKey="baseline"
              leftName="Baseline Net"
              rightKey="simulated"
              rightName="Simulated Net"
            />
          </ChartContainer>
        </div>
      </div>
    </div>
  );
}
