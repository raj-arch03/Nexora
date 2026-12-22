"use client";

import * as React from "react";
import { SegmentDonutChart, SimpleBarMetricChart } from "@/components/charts/recharts-widgets";
import { Badge } from "@/components/ui/badge";
import { ChartContainer } from "@/components/ui/chart-container";
import { DataTable } from "@/components/ui/data-table";
import { DemoBanner } from "@/components/ui/demo-banner";
import { Drawer } from "@/components/ui/drawer";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input, Select } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { StatCard } from "@/components/ui/stat-card";
import { formatINR, formatShortDate } from "@/lib/format";
import { getCustomerIQDemoData, type CustomerMetricRow } from "@/services/demo-data";

function segmentVariant(segment: CustomerMetricRow["customer"]["segment"]) {
  if (segment === "Champions") return "success" as const;
  if (segment === "Loyal") return "info" as const;
  if (segment === "At Risk") return "warning" as const;
  if (segment === "Lapsed") return "danger" as const;
  return "muted" as const;
}

export function CustomerIQView() {
  const { customers, sales } = React.useMemo(() => getCustomerIQDemoData(), []);
  const [search, setSearch] = React.useState("");
  const [segment, setSegment] = React.useState("all");
  const [selected, setSelected] = React.useState<CustomerMetricRow | null>(null);

  const filtered = React.useMemo(() => {
    return customers.filter((row) => {
      if (segment !== "all" && row.customer.segment !== segment) return false;
      if (search.trim()) {
        const q = search.toLowerCase();
        return (
          row.customer.name.toLowerCase().includes(q) ||
          row.customer.city.toLowerCase().includes(q) ||
          row.customer.type.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [customers, segment, search]);

  const segmentChart = React.useMemo(() => {
    const counts = new Map<string, number>();
    for (const c of customers) {
      counts.set(c.customer.segment, (counts.get(c.customer.segment) ?? 0) + 1);
    }
    return [...counts.entries()].map(([name, value]) => ({ name, value }));
  }, [customers]);

  const totalRevenue = customers.reduce((sum, c) => sum + c.revenueTotal, 0);
  const totalOrders = customers.reduce((sum, c) => sum + c.ordersCount, 0);
  const atRiskOrLapsed = customers.filter(
    (c) => c.customer.segment === "At Risk" || c.customer.segment === "Lapsed"
  ).length;

  const customerHistory = React.useMemo(() => {
    if (!selected) return [];
    return sales
      .filter((s) => s.customerId === selected.customer.id)
      .sort((a, b) => b.date.localeCompare(a.date))
      .slice(0, 10);
  }, [sales, selected]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="CustomerIQ"
        description="Customer segments, purchase frequency, revenue concentration, and purchase history preview."
        badges={
          <>
            <Badge variant="simulated">Synthetic Demo Data</Badge>
            <Badge variant="muted">SIMULATED · P03</Badge>
          </>
        }
      />

      <DemoBanner
        title="Synthetic Demo Data — Fictional Customer Profiles"
        description="Derived from the shared Bluebird Stationers synthetic sales dataset. Segments and retention notes are illustrative only — no real personal data or CRM sync exists."
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Total Customers" value={String(customers.length)} subtitle="Across 2 demo branches" />
        <StatCard label="Total Revenue (22m)" value={formatINR(totalRevenue)} subtitle="Matches Bluebird sales history" />
        <StatCard label="Avg Orders / Customer" value={(totalOrders / customers.length).toFixed(1)} subtitle="Completed sales count" />
        <StatCard label="At Risk / Lapsed" value={String(atRiskOrLapsed)} subtitle="Illustrative recency indicator" />
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-2">
          <ChartContainer title="Customer Segments" description="Distribution across illustrative RFM groups.">
            <SegmentDonutChart data={segmentChart} />
          </ChartContainer>
        </div>
        <div className="lg:col-span-3">
          <ChartContainer title="Revenue by Top Customers" description="Total net sales across the synthetic dataset.">
            <SimpleBarMetricChart
              data={customers.slice(0, 6).map((c) => ({ name: c.customer.id, revenue: c.revenueTotal }))}
              dataKey="revenue"
              label="Revenue"
              unit="INR"
            />
          </ChartContainer>
        </div>
      </div>

      <FilterBar>
        <div className="flex flex-wrap items-center gap-2">
          <Input
            placeholder="Search customer, city, type..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label="Search customers"
            className="w-60"
          />
          <Select aria-label="Filter by segment" value={segment} onChange={(e) => setSegment(e.target.value)}>
            <option value="all">All segments</option>
            <option value="Champions">Champions</option>
            <option value="Loyal">Loyal</option>
            <option value="New">New</option>
            <option value="At Risk">At Risk</option>
            <option value="Lapsed">Lapsed</option>
          </Select>
        </div>
        <span className="text-xs text-slate-500">Click any customer to inspect purchase history</span>
      </FilterBar>

      <DataTable
        caption="Synthetic customer directory"
        rowKey={(r) => r.customer.id}
        rows={filtered}
        onRowClick={(r) => setSelected(r)}
        columns={[
          { key: "id", header: "ID", sortValue: (r) => r.customer.id, render: (r) => <span className="font-mono text-xs">{r.customer.id}</span> },
          { key: "name", header: "Customer", sortValue: (r) => r.customer.name, render: (r) => r.customer.name },
          { key: "type", header: "Type", sortValue: (r) => r.customer.type, render: (r) => r.customer.type },
          { key: "seg", header: "Segment", render: (r) => <Badge variant={segmentVariant(r.customer.segment)}>{r.customer.segment}</Badge> },
          { key: "ord", header: "Orders", align: "right", sortValue: (r) => r.ordersCount, render: (r) => r.ordersCount },
          { key: "rev", header: "Revenue", align: "right", sortValue: (r) => r.revenueTotal, render: (r) => formatINR(r.revenueTotal) },
          { key: "last", header: "Last Order", sortValue: (r) => r.lastOrderDate ?? "", render: (r) => (r.lastOrderDate ? formatShortDate(r.lastOrderDate) : "—") },
        ]}
      />

      <Drawer
        open={selected !== null}
        onClose={() => setSelected(null)}
        title={selected?.customer.name ?? "Customer detail"}
        subtitle={selected ? `${selected.customer.id} · ${selected.customer.type} · ${selected.customer.city}` : undefined}
      >
        {selected ? (
          <div className="space-y-4 text-sm">
            <div className="flex items-center gap-2">
              <Badge variant={segmentVariant(selected.customer.segment)}>{selected.customer.segment}</Badge>
              <Badge variant="muted">Branch {selected.customer.branchId}</Badge>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950">
                <p className="text-xs text-slate-500">Total revenue</p>
                <p className="mt-0.5 text-lg font-semibold">{formatINR(selected.revenueTotal)}</p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950">
                <p className="text-xs text-slate-500">Avg order value</p>
                <p className="mt-0.5 text-lg font-semibold">{formatINR(selected.avgOrderValue)}</p>
              </div>
            </div>
            <p className="text-xs text-slate-500">
              Last order: {selected.lastOrderDate ? formatShortDate(selected.lastOrderDate) : "None"} (
              {selected.recencyDays !== null ? `${selected.recencyDays} days before as-of date` : "N/A"}). Churn risk labels are illustrative indicators, not predictions of certainty.
            </p>
            <div>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Recent Synthetic Orders ({customerHistory.length})
              </h3>
              <ul className="space-y-2">
                {customerHistory.map((s) => (
                  <li
                    key={s.id}
                    className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
                  >
                    <div>
                      <p className="font-mono font-medium">{s.saleNumber}</p>
                      <p className="text-slate-500">{formatShortDate(s.date)} · {s.status}</p>
                    </div>
                    <span className="font-semibold">{formatINR(s.netTotal)}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        ) : null}
      </Drawer>
    </div>
  );
}
