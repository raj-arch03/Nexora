"use client";

import * as React from "react";
import { BackendHealthCard } from "@/components/health/backend-health-card";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DemoBanner } from "@/components/ui/demo-banner";
import { Input, Select } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { getWorkspaceMeta } from "@/services/demo-data";

export function SettingsView() {
  const meta = React.useMemo(() => getWorkspaceMeta(), []);
  const [workspaceName, setWorkspaceName] = React.useState(meta.name);
  const [defaultWindow, setDefaultWindow] = React.useState("12m");
  const [deadStockDays, setDeadStockDays] = React.useState("90");

  return (
    <div className="space-y-6">
      <PageHeader
        title="Workspace Settings"
        description="Local prototype profile, appearance preferences, and synthetic demonstration configuration."
        badges={
          <>
            <Badge variant="simulated">Demonstration Only</Badge>
            <Badge variant="muted">SIMULATED · P03</Badge>
          </>
        }
      />

      <DemoBanner
        title="Local Preferences Preview — Single Synthetic Workspace"
        description="Theme selection persists in localStorage. Workspace profile fields below update browser state only; full user management, MFA, custom roles, and tenant settings belong to long-term milestone M2."
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Workspace Profile (Synthetic)</CardTitle>
            <CardDescription>Fictional SME identity shared across P03 screens.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div>
              <label htmlFor="ws-name" className="mb-1 block font-medium text-slate-600 dark:text-slate-300">
                Organisation Name
              </label>
              <Input
                id="ws-name"
                className="w-full"
                value={workspaceName}
                onChange={(e) => setWorkspaceName(e.target.value)}
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950">
                <p className="text-slate-500">Currency (locked)</p>
                <p className="mt-0.5 font-semibold">{meta.currency}</p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950">
                <p className="text-slate-500">Timezone (locked)</p>
                <p className="mt-0.5 font-semibold">{meta.timezone}</p>
              </div>
            </div>
            <p className="text-[11px] text-slate-500">
              Dataset seed: <code>{meta.seed}</code> · As-of date: <code>{meta.asOfDate}</code>
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Appearance &amp; Demo Configuration</CardTitle>
            <CardDescription>Control local theme and review prototype scope settings.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div className="flex items-center justify-between rounded-lg border border-slate-200 p-3 dark:border-slate-800">
              <div>
                <p className="font-medium text-slate-900 dark:text-slate-100">Color Theme</p>
                <p className="text-slate-500">Light / Dark mode saved in browser localStorage.</p>
              </div>
              <ThemeToggle />
            </div>

            <div className="grid grid-cols-2 items-center gap-3">
              <label htmlFor="ws-period" className="font-medium text-slate-600 dark:text-slate-300">
                Default demo period
              </label>
              <Select id="ws-period" value={defaultWindow} onChange={(e) => setDefaultWindow(e.target.value)}>
                <option value="3m">Last 3 months</option>
                <option value="6m">Last 6 months</option>
                <option value="12m">Last 12 months</option>
                <option value="all">All 22 months</option>
              </Select>
            </div>

            <div className="grid grid-cols-2 items-center gap-3">
              <label htmlFor="ws-dead" className="font-medium text-slate-600 dark:text-slate-300">
                Dead-stock threshold (N days, O-9)
              </label>
              <Input
                id="ws-dead"
                type="number"
                min={1}
                value={deadStockDays}
                onChange={(e) => setDeadStockDays(e.target.value)}
              />
            </div>

            {Number(deadStockDays) < 1 || Number.isNaN(Number(deadStockDays)) ? (
              <p className="rounded-lg bg-rose-50 p-2 text-[11px] text-rose-700 dark:bg-rose-950/40 dark:text-rose-300">
                Enter a positive whole number of days (decision O-9 remains open).
              </p>
            ) : (
              <p className="text-[11px] text-slate-500">
                Session preview only — changing these values does not alter other modules until backend persistence is added.
              </p>
            )}

            <div className="flex flex-wrap gap-2 pt-1">
              <Badge variant="muted">Nexora AI: Excluded (D16)</Badge>
              <Badge variant="muted">Data Mode: Synthetic Only</Badge>
            </div>
          </CardContent>
        </Card>
      </div>

      <BackendHealthCard />
    </div>
  );
}
