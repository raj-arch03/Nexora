"use client";

import * as React from "react";
import { ComparisonBarChart, SimpleBarMetricChart } from "@/components/charts/recharts-widgets";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ChartContainer } from "@/components/ui/chart-container";
import { DataTable } from "@/components/ui/data-table";
import { DemoBanner } from "@/components/ui/demo-banner";
import { PageHeader } from "@/components/ui/page-header";
import { StatCard } from "@/components/ui/stat-card";
import { formatINR } from "@/lib/format";
import { getOrgMindDemoData } from "@/services/demo-data";

export function OrgMindView() {
  const { departments, branches, sales, expenses } = React.useMemo(() => getOrgMindDemoData(), []);

  const totalHeadcount = departments.reduce((sum, d) => sum + d.headcount, 0);
  const avgCapacity = Math.round(
    departments.reduce((sum, d) => sum + d.capacityUtilizationPct, 0) / departments.length
  );
  const totalBudget = departments.reduce((sum, d) => sum + d.monthlyBudget, 0);
  const totalActual = departments.reduce((sum, d) => sum + d.monthlyActual, 0);

  const branchComparison = React.useMemo(() => {
    return branches.map((b) => {
      const rev = Math.round(
        sales
          .filter((s) => s.branchId === b.id && s.status !== "cancelled")
          .reduce((sum, s) => sum + s.netTotal, 0)
      );
      const exp = Math.round(
        expenses
          .filter((e) => e.branchId === b.id && e.isOperating)
          .reduce((sum, e) => sum + e.amount, 0)
      );
      return { name: b.city, revenue: rev, expenses: exp };
    });
  }, [branches, sales, expenses]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="OrgMind"
        description="Department headcount, capacity indicators, masked workforce cost bands, and branch comparison."
        badges={
          <>
            <Badge variant="simulated">Synthetic Demo Data</Badge>
            <Badge variant="muted">SIMULATED · P03</Badge>
          </>
        }
      />

      <DemoBanner
        title="Synthetic Demo Data — Individual Workforce Costs Masked"
        description="No real employee, HR, or salary data is used. Branch revenue and expense totals come from the shared synthetic Bluebird Stationers dataset."
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Synthetic Headcount" value={String(totalHeadcount)} subtitle="Across 4 departments" />
        <StatCard label="Avg Capacity Utilization" value={`${avgCapacity}%`} subtitle="Illustrative workload index" />
        <StatCard label="Monthly Dept Budget" value={formatINR(totalBudget)} subtitle="Aggregated masked bands" />
        <StatCard label="Monthly Dept Actual" value={formatINR(totalActual)} subtitle={`${totalActual > totalBudget ? "Above" : "Within"} demo budget`} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <ChartContainer title="Department Capacity Utilization" description="Illustrative percentage across teams.">
          <SimpleBarMetricChart
            data={departments.map((d) => ({ name: d.name.split(" ")[0] ?? d.name, pct: d.capacityUtilizationPct }))}
            dataKey="pct"
            label="Utilization"
            unit="pct"
            color="#7c3aed"
          />
        </ChartContainer>

        <ChartContainer title="Branch Revenue vs Operating Expenses" description="22-month totals split by Bhubaneswar and Cuttack branches.">
          <ComparisonBarChart
            data={branchComparison}
            leftKey="expenses"
            leftName="Operating Expenses"
            rightKey="revenue"
            rightName="Revenue"
          />
        </ChartContainer>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        {branches.map((b) => (
          <Card key={b.id}>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="text-sm">{b.name}</CardTitle>
                <Badge variant="muted">{b.id}</Badge>
              </div>
              <CardDescription>{b.city} · {b.operatingHours}</CardDescription>
            </CardHeader>
            <CardContent className="text-sm text-slate-600 dark:text-slate-300">
              Assigned synthetic headcount: <strong>{b.headcount}</strong>
            </CardContent>
          </Card>
        ))}
      </div>

      <DataTable
        caption="Department workforce summaries"
        rowKey={(d) => d.id}
        rows={departments}
        columns={[
          { key: "name", header: "Department", sortValue: (d) => d.name, render: (d) => <span className="font-medium">{d.name}</span> },
          { key: "branch", header: "Branch", render: (d) => <Badge variant="muted">{d.branchId}</Badge> },
          { key: "hc", header: "Headcount", align: "right", sortValue: (d) => d.headcount, render: (d) => d.headcount },
          { key: "cap", header: "Capacity", align: "right", sortValue: (d) => d.capacityUtilizationPct, render: (d) => `${d.capacityUtilizationPct}%` },
          { key: "band", header: "Cost Band (Masked)", render: (d) => <span className="text-xs text-slate-500">{d.monthlyCostMaskedBand}</span> },
        ]}
      />
    </div>
  );
}
