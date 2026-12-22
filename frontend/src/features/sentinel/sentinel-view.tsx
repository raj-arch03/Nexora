"use client";

import * as React from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { DemoBanner } from "@/components/ui/demo-banner";
import { Drawer } from "@/components/ui/drawer";
import { FilterBar } from "@/components/ui/filter-bar";
import { PageHeader } from "@/components/ui/page-header";
import { StatCard } from "@/components/ui/stat-card";
import { Tabs } from "@/components/ui/tabs";
import { formatINR, formatShortDate } from "@/lib/format";
import { getSentinelDemoData } from "@/services/demo-data";
import type { ReconciliationItem } from "@/types/demo";

type ReviewerDecision = "pending" | "confirmed" | "rejected";

export function SentinelView() {
  const { items } = React.useMemo(() => getSentinelDemoData(), []);
  const [tab, setTab] = React.useState<"all" | "review" | "matched">("all");
  const [selected, setSelected] = React.useState<ReconciliationItem | null>(null);
  const [decisions, setDecisions] = React.useState<Record<string, ReviewerDecision>>({});

  const getDecision = (id: string): ReviewerDecision => decisions[id] ?? "pending";

  const filtered = React.useMemo(() => {
    if (tab === "review") return items.filter((i) => i.matchStatus !== "matched");
    if (tab === "matched") return items.filter((i) => i.matchStatus === "matched");
    return items;
  }, [items, tab]);

  const setDecision = (id: string, value: ReviewerDecision) => {
    setDecisions((prev) => ({ ...prev, [id]: value }));
  };

  const duplicateCount = items.filter((i) => i.matchStatus === "duplicate_review").length;
  const unmatchedCount = items.filter((i) => i.matchStatus === "unmatched").length;
  const varianceCount = items.filter((i) => i.matchStatus === "variance").length;
  const pendingCount = items.filter(
    (i) => i.matchStatus !== "matched" && getDecision(i.id) === "pending"
  ).length;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Nexora Sentinel"
        description="Reconciliation overview, duplicate invoice/vendor candidates, unmatched items, and reviewer queue."
        badges={
          <>
            <Badge variant="simulated">Demonstration Only</Badge>
            <Badge variant="muted">SIMULATED · P03</Badge>
          </>
        }
      />

      <DemoBanner
        title="Demonstration Only — Decision Support, Not Fraud Accusations"
        description="Findings below are synthetic reconciliation examples. Reviewer confirm/reject buttons update local browser state only and never modify source records, block payments, or contact suppliers."
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Pending Review" value={String(pendingCount)} subtitle="Local demo queue state" />
        <StatCard label="Duplicate Candidates" value={String(duplicateCount)} subtitle="Bill & vendor checks" />
        <StatCard label="Unmatched Invoices" value={String(unmatchedCount)} subtitle="No receipt linked yet" />
        <StatCard label="PO/Invoice Variances" value={String(varianceCount)} subtitle="Amount differences flagged" />
      </div>

      <FilterBar>
        <Tabs
          value={tab}
          onChange={setTab}
          options={[
            { value: "all", label: "All Records", count: items.length },
            { value: "review", label: "Review Queue", count: items.filter((i) => i.matchStatus !== "matched").length },
            { value: "matched", label: "Matched", count: items.filter((i) => i.matchStatus === "matched").length },
          ]}
        />
        <span className="text-xs text-slate-500">Click any row to inspect evidence &amp; decide locally</span>
      </FilterBar>

      <DataTable
        caption="Reconciliation and review queue"
        rowKey={(r) => r.id}
        rows={filtered}
        onRowClick={(r) => setSelected(r)}
        columns={[
          { key: "date", header: "Date", sortValue: (r) => r.date, render: (r) => formatShortDate(r.date) },
          {
            key: "pair",
            header: "Records",
            render: (r) => (
              <div className="text-xs">
                <p className="font-mono font-medium">{r.leftRef}</p>
                <p className="font-mono text-slate-500">{r.rightRef}</p>
              </div>
            ),
          },
          { key: "party", header: "Party", sortValue: (r) => r.partyName, render: (r) => r.partyName },
          { key: "amt", header: "Amount", align: "right", sortValue: (r) => r.amountLeft, render: (r) => formatINR(r.amountLeft) },
          {
            key: "match",
            header: "Flag",
            render: (r) => (
              <Badge
                variant={
                  r.matchStatus === "matched"
                    ? "success"
                    : r.matchStatus === "unmatched"
                      ? "danger"
                      : "warning"
                }
              >
                {r.matchStatus}
              </Badge>
            ),
          },
          {
            key: "decision",
            header: "Local Review",
            render: (r) => {
              const d = r.matchStatus === "matched" ? "confirmed" : getDecision(r.id);
              return (
                <Badge variant={d === "confirmed" ? "success" : d === "rejected" ? "muted" : "info"}>
                  {d}
                </Badge>
              );
            },
          },
        ]}
      />

      <Drawer
        open={selected !== null}
        onClose={() => setSelected(null)}
        title={selected ? `${selected.leftRef} ↔ ${selected.rightRef}` : "Evidence detail"}
        subtitle={selected ? `${selected.partyName} · Confidence ${(selected.confidence * 100).toFixed(0)}% (synthetic)` : undefined}
      >
        {selected ? (
          <div className="space-y-4 text-sm">
            <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950">
              <p className="text-xs font-medium text-slate-500">Explanation</p>
              <p className="mt-1 text-slate-700 dark:text-slate-200">{selected.explanation}</p>
            </div>

            <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Illustrative Evidence
              </p>
              <ul className="space-y-1.5 font-mono text-xs text-slate-700 dark:text-slate-300">
                {selected.evidenceLines.map((line) => (
                  <li key={line}>• {line}</li>
                ))}
              </ul>
            </div>

            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-900/70 dark:bg-amber-950/40 dark:text-amber-200">
              <strong>Uncertainty &amp; limits:</strong> {selected.caveat}
            </div>

            {selected.matchStatus !== "matched" ? (
              <div className="space-y-2 border-t border-slate-200 pt-4 dark:border-slate-800">
                <p className="text-xs text-slate-500">
                  Local demonstration decision (stored in React state only):{" "}
                  <strong className="capitalize">{getDecision(selected.id)}</strong>
                </p>
                <div className="flex flex-wrap gap-2">
                  <Button
                    variant="primary"
                    onClick={() => setDecision(selected.id, "confirmed")}
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Confirm Finding (Demo)
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => setDecision(selected.id, "rejected")}
                  >
                    <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                    Dismiss (Demo)
                  </Button>
                </div>
              </div>
            ) : null}
          </div>
        ) : null}
      </Drawer>
    </div>
  );
}
