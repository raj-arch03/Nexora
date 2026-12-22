"use client";

import * as React from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import { DemoBanner } from "@/components/ui/demo-banner";
import { PageHeader } from "@/components/ui/page-header";
import { StatCard } from "@/components/ui/stat-card";
import { Tabs } from "@/components/ui/tabs";
import { getAutomateDemoData } from "@/services/demo-data";

export function AutomateView() {
  const initial = React.useMemo(() => getAutomateDemoData(), []);
  const [tab, setTab] = React.useState<"approvals" | "workflows" | "history">("approvals");
  const [enabledMap, setEnabledMap] = React.useState<Record<string, boolean>>(() =>
    Object.fromEntries(initial.workflows.map((w) => [w.id, w.enabled]))
  );
  const [decisionMap, setDecisionMap] = React.useState<
    Record<string, "pending" | "approved" | "rejected">
  >(() => Object.fromEntries(initial.approvals.map((a) => [a.id, a.initialStatus])));

  const pendingCount = initial.approvals.filter(
    (a) => (decisionMap[a.id] ?? "pending") === "pending"
  ).length;
  const activeWfCount = initial.workflows.filter((w) => enabledMap[w.id]).length;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Nexora Automate"
        description="Allowlisted workflow definitions, human approval queue, and simulated execution history."
        badges={
          <>
            <Badge variant="simulated">Simulated · No Real Actions</Badge>
            <Badge variant="muted">SIMULATED · P03</Badge>
          </>
        }
      />

      <DemoBanner
        title="Demonstration Only — Approvals Never Execute Real Actions"
        description="Toggling workflows or clicking Approve / Reject changes local browser state only. Nexora never sends real emails, creates real supplier orders, or initiates payments."
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Pending Approvals" value={String(pendingCount)} subtitle="Local demo queue" />
        <StatCard label="Enabled Workflows" value={`${activeWfCount} / ${initial.workflows.length}`} subtitle="Allowlisted rules only" />
        <StatCard label="Simulated Runs" value={String(initial.runs.length)} subtitle="No outbound systems contacted" />
      </div>

      <Tabs
        value={tab}
        onChange={setTab}
        options={[
          { value: "approvals", label: "Approval Queue", count: pendingCount },
          { value: "workflows", label: "Workflows", count: initial.workflows.length },
          { value: "history", label: "Run History", count: initial.runs.length },
        ]}
      />

      {tab === "approvals" ? (
        <div className="space-y-3">
          {initial.approvals.map((apr) => {
            const state = decisionMap[apr.id] ?? "pending";
            return (
              <Card key={apr.id}>
                <CardHeader className="pb-2">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <CardTitle className="text-sm">{apr.requestedAction}</CardTitle>
                      <CardDescription>
                        {apr.workflowName} · {apr.requestedAt}
                      </CardDescription>
                    </div>
                    <Badge
                      variant={
                        state === "approved"
                          ? "success"
                          : state === "rejected"
                            ? "muted"
                            : "warning"
                      }
                    >
                      {state === "pending" ? "Pending Approval" : `${state} (Demo)`}
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="flex flex-wrap items-center justify-between gap-3">
                  <p className="text-xs text-slate-600 dark:text-slate-300">{apr.contextSummary}</p>
                  <div className="flex gap-2">
                    <Button
                      variant="primary"
                      disabled={state === "approved"}
                      onClick={() =>
                        setDecisionMap((prev) => ({ ...prev, [apr.id]: "approved" }))
                      }
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      Approve (Demo)
                    </Button>
                    <Button
                      variant="outline"
                      disabled={state === "rejected"}
                      onClick={() =>
                        setDecisionMap((prev) => ({ ...prev, [apr.id]: "rejected" }))
                      }
                    >
                      <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                      Reject (Demo)
                    </Button>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      ) : null}

      {tab === "workflows" ? (
        <div className="grid gap-4 md:grid-cols-3">
          {initial.workflows.map((wf) => {
            const on = Boolean(enabledMap[wf.id]);
            return (
              <Card key={wf.id}>
                <CardHeader>
                  <div className="flex items-start justify-between gap-2">
                    <CardTitle className="text-sm">{wf.name}</CardTitle>
                    <Badge variant={on ? "success" : "muted"}>{on ? "Enabled" : "Paused"}</Badge>
                  </div>
                  <CardDescription>{wf.category}</CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <div>
                    <p className="font-semibold text-slate-500">Trigger</p>
                    <p className="mt-0.5 text-slate-700 dark:text-slate-300">{wf.trigger}</p>
                  </div>
                  <div>
                    <p className="font-semibold text-slate-500">Allowlisted Action</p>
                    <p className="mt-0.5 text-slate-700 dark:text-slate-300">{wf.action}</p>
                  </div>
                  <Button
                    variant="outline"
                    className="w-full"
                    onClick={() =>
                      setEnabledMap((prev) => ({ ...prev, [wf.id]: !prev[wf.id] }))
                    }
                  >
                    {on ? "Pause Locally (Demo)" : "Enable Locally (Demo)"}
                  </Button>
                </CardContent>
              </Card>
            );
          })}
        </div>
      ) : null}

      {tab === "history" ? (
        <DataTable
          caption="Simulated workflow run history"
          rowKey={(r) => r.id}
          rows={initial.runs}
          columns={[
            { key: "id", header: "Run ID", render: (r) => <span className="font-mono text-xs">{r.id}</span> },
            { key: "wf", header: "Workflow", render: (r) => r.workflowName },
            { key: "at", header: "Ran At", render: (r) => r.ranAt },
            {
              key: "st",
              header: "Status",
              render: (r) => (
                <Badge variant={r.status === "waiting_approval" ? "warning" : "simulated"}>
                  {r.status}
                </Badge>
              ),
            },
            { key: "note", header: "Note", render: (r) => <span className="text-xs text-slate-500">{r.note}</span> },
          ]}
        />
      ) : null}
    </div>
  );
}
