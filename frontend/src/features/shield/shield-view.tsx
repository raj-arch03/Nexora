"use client";

import * as React from "react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import { DemoBanner } from "@/components/ui/demo-banner";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input, Select } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { StatCard } from "@/components/ui/stat-card";
import { getShieldDemoData } from "@/services/demo-data";

export function ShieldView() {
  const { audits, reviews } = React.useMemo(() => getShieldDemoData(), []);
  const [search, setSearch] = React.useState("");
  const [severity, setSeverity] = React.useState<"all" | "info" | "warning">("all");

  const filteredAudits = React.useMemo(() => {
    return audits.filter((a) => {
      if (severity !== "all" && a.severity !== severity) return false;
      if (search.trim()) {
        const q = search.toLowerCase();
        return (
          a.action.toLowerCase().includes(q) ||
          a.entity.toLowerCase().includes(q) ||
          a.actor.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [audits, severity, search]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Nexora Shield"
        description="Governance overview, illustrative audit activity, and honest tracking of pending security & specialist reviews."
        badges={
          <>
            <Badge variant="simulated">Demonstration Only</Badge>
            <Badge variant="muted">SIMULATED · P03</Badge>
          </>
        }
      />

      <DemoBanner
        title="Demonstration Records — Production Security Controls Deferred"
        description="Audit rows below are illustrative examples. Real multi-tenant auth, MFA, RBAC, PostgreSQL RLS enforcement, SIEM, WAF, KMS, and penetration testing belong to long-term milestones M2/M11 and require qualified review before any real business data is used."
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Review Items Tracked" value={String(reviews.length)} subtitle="From docs/STATUS.md queue" />
        <StatCard label="Qualified Reviews Open" value={String(reviews.filter((r) => r.status === "Qualified Review").length)} subtitle="Accountant, legal, security" />
        <StatCard label="Pending Owner Approval" value={String(reviews.filter((r) => r.status === "Pending Approval").length)} subtitle="next CVE & D15 image" />
        <StatCard label="Runtime DB Role" value="nexora_app" subtitle="Verified non-super, no BYPASSRLS" />
      </div>

      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
          Governance &amp; Readiness Review Status
        </h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {reviews.map((rev) => (
            <Card key={rev.id}>
              <CardHeader className="pb-2">
                <div className="flex items-start justify-between gap-2">
                  <CardTitle className="text-sm">{rev.title}</CardTitle>
                  <Badge
                    variant={
                      rev.status === "Active (Local)"
                        ? "success"
                        : rev.status === "Pending Approval"
                          ? "danger"
                          : "warning"
                    }
                  >
                    {rev.status}
                  </Badge>
                </div>
                <CardDescription>Owner: {rev.owner}</CardDescription>
              </CardHeader>
              <CardContent className="text-xs text-slate-600 dark:text-slate-300">
                {rev.summary}
              </CardContent>
            </Card>
          ))}
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
          Illustrative Audit Activity (Synthetic)
        </h2>
        <FilterBar>
          <div className="flex flex-wrap items-center gap-2">
            <Input
              placeholder="Search actor, action, entity..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              aria-label="Search illustrative audit log"
              className="w-60"
            />
            <Select
              aria-label="Filter severity"
              value={severity}
              onChange={(e) => setSeverity(e.target.value as "all" | "info" | "warning")}
            >
              <option value="all">All severities</option>
              <option value="info">Info</option>
              <option value="warning">Warning</option>
            </Select>
          </div>
          <Badge variant="muted">Demo records only</Badge>
        </FilterBar>

        <DataTable
          caption="Illustrative synthetic audit log"
          rowKey={(a) => a.id}
          rows={filteredAudits}
          columns={[
            { key: "at", header: "Occurred At", render: (a) => <span className="text-xs">{a.occurredAt}</span> },
            { key: "actor", header: "Actor", render: (a) => <span className="font-mono text-xs">{a.actor}</span> },
            { key: "act", header: "Action", render: (a) => <Badge variant="muted">{a.action}</Badge> },
            { key: "ent", header: "Entity", render: (a) => a.entity },
            { key: "sev", header: "Severity", render: (a) => <Badge variant={a.severity === "warning" ? "warning" : "info"}>{a.severity}</Badge> },
            { key: "det", header: "Note", render: (a) => <span className="text-xs text-slate-500">{a.detail}</span> },
          ]}
        />
      </section>
    </div>
  );
}
