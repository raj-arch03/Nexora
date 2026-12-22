"use client";

import * as React from "react";
import { FileSpreadsheet, FileText, Upload } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/ui/data-table";
import { DemoBanner } from "@/components/ui/demo-banner";
import { Select } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { StatCard } from "@/components/ui/stat-card";
import { Tabs } from "@/components/ui/tabs";
import { getConnectDemoData } from "@/services/demo-data";

export function ConnectView() {
  const { previewRows, history, connectors } = React.useMemo(() => getConnectDemoData(), []);
  const [tab, setTab] = React.useState<"import" | "history" | "connectors">("import");
  const [fileType, setFileType] = React.useState<"CSV" | "Excel" | "PDF">("CSV");
  const [dateFormat, setDateFormat] = React.useState("DD/MM/YYYY");
  const [mapping, setMapping] = React.useState({
    date: "date",
    sku: "sku",
    qty: "qty",
    amount: "amount",
  });
  const [simulatedMessage, setSimulatedMessage] = React.useState<string | null>(null);

  const validCount = previewRows.filter((r) => r.status === "valid").length;
  const errorCount = previewRows.filter((r) => r.status === "error").length;
  const dupCount = previewRows.filter((r) => r.status === "possible_duplicate").length;
  const mappedValues = Object.values(mapping);
  const hasDuplicateMapping = new Set(mappedValues).size !== mappedValues.length;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Nexora Connect"
        description="File upload workflow preview, column mapping, data-quality checks, import history, and simulated connectors."
        badges={
          <>
            <Badge variant="simulated">Demonstration Only</Badge>
            <Badge variant="muted">SIMULATED · P03</Badge>
          </>
        }
      />

      <DemoBanner
        title="Demonstration Only — No Files Uploaded or Persisted to PostgreSQL"
        description="This interactive screen illustrates how CSV, Excel (values only), and text-PDF imports will validate messy records before confirmation. No object storage upload, malware scan, or external connector call runs here."
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Sample Rows" value={String(previewRows.length)} subtitle="sales_oct_messy_sample.csv" />
        <StatCard label="Valid Rows" value={String(validCount)} subtitle="Ready after review" />
        <StatCard label="Blocking Errors" value={String(errorCount)} subtitle="Blank qty & unknown SKU" />
        <StatCard label="Possible Duplicates" value={String(dupCount)} subtitle="Flagged, never auto-deleted" />
      </div>

      <Tabs
        value={tab}
        onChange={setTab}
        options={[
          { value: "import", label: "Import Preview" },
          { value: "history", label: "Import History", count: history.length },
          { value: "connectors", label: "Simulated Connectors", count: connectors.length },
        ]}
      />

      {tab === "import" ? (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">1. Select File Type (Demo)</CardTitle>
                <CardDescription>Choose a sample import format to inspect the preview flow.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-3 gap-2">
                  {(["CSV", "Excel", "PDF"] as const).map((kind) => {
                    const Icon = kind === "PDF" ? FileText : FileSpreadsheet;
                    const active = fileType === kind;
                    return (
                      <button
                        key={kind}
                        type="button"
                        onClick={() => {
                          setFileType(kind);
                          setSimulatedMessage(null);
                        }}
                        className={`flex flex-col items-center gap-1.5 rounded-lg border p-3 text-xs font-medium transition ${
                          active
                            ? "border-brand-600 bg-brand-50 text-brand-700 dark:border-blue-500 dark:bg-blue-950/60 dark:text-blue-300"
                            : "border-slate-200 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/50"
                        }`}
                      >
                        <Icon className="h-5 w-5" aria-hidden="true" />
                        <span>{kind}</span>
                      </button>
                    );
                  })}
                </div>
                <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50 p-5 text-center dark:border-slate-700 dark:bg-slate-950/50">
                  <Upload className="mb-2 h-5 w-5 text-slate-400" aria-hidden="true" />
                  <p className="text-xs font-medium">
                    Sample active: <code>sales_oct_messy_sample.{fileType.toLowerCase()}</code>
                  </p>
                  <p className="mt-1 text-[11px] text-slate-500">
                    {fileType === "PDF"
                      ? "Text-based PDFs only; scanned PDFs are marked needs_ocr."
                      : fileType === "Excel"
                        ? "Read-only values mode — formulas and macros never run."
                        : "UTF-8 strings read first so SKUs keep leading zeros."}
                  </p>
                  <Button
                    variant="outline"
                    size="sm"
                    className="mt-3"
                    onClick={() =>
                      setSimulatedMessage(
                        `Simulated validation check refreshed for ${fileType} sample. No file was sent to the backend or stored in PostgreSQL.`
                      )
                    }
                  >
                    Re-run Demo Preview Check
                  </Button>
                </div>
                {simulatedMessage ? (
                  <p className="rounded-lg bg-amber-50 p-2.5 text-xs text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
                    {simulatedMessage}
                  </p>
                ) : null}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-sm">2. Demonstration Column Mapping</CardTitle>
                <CardDescription>Ambiguous dates require an explicit format — never guessed.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <div className="grid grid-cols-2 items-center gap-3">
                  <span className="font-medium text-slate-600 dark:text-slate-300">Declared date format</span>
                  <Select value={dateFormat} onChange={(e) => setDateFormat(e.target.value)} aria-label="Declared date format">
                    <option value="DD/MM/YYYY">DD/MM/YYYY (India)</option>
                    <option value="YYYY-MM-DD">YYYY-MM-DD (ISO)</option>
                    <option value="MM/DD/YYYY">MM/DD/YYYY (US)</option>
                  </Select>
                </div>
                {(["date", "sku", "qty", "amount"] as const).map((field) => (
                  <div key={field} className="grid grid-cols-2 items-center gap-3">
                    <span className="font-medium capitalize text-slate-600 dark:text-slate-300">
                      Canonical: <code>{field}</code>
                    </span>
                    <Select
                      aria-label={`Map ${field}`}
                      value={mapping[field]}
                      onChange={(e) => setMapping((prev) => ({ ...prev, [field]: e.target.value }))}
                    >
                      <option value="date">date</option>
                      <option value="sku">sku</option>
                      <option value="qty">qty</option>
                      <option value="amount">amount</option>
                    </Select>
                  </div>
                ))}
                {hasDuplicateMapping ? (
                  <p className="rounded-lg border border-amber-200 bg-amber-50 p-2 text-[11px] text-amber-900 dark:border-amber-900/70 dark:bg-amber-950/40 dark:text-amber-200">
                    Duplicate column mapping detected: two canonical fields currently point to the same source column.
                  </p>
                ) : null}
              </CardContent>
            </Card>
          </div>

          <DataTable
            caption="Messy sample import preview"
            rowKey={(r) => String(r.rowNumber)}
            rows={previewRows}
            columns={[
              { key: "row", header: "Row", render: (r) => r.rowNumber },
              { key: "date", header: "Date (Raw)", render: (r) => <span className="font-mono text-xs">{r.dateRaw}</span> },
              { key: "sku", header: "SKU (Raw)", render: (r) => <span className="font-mono text-xs">{r.skuRaw}</span> },
              { key: "qty", header: "Qty (Raw)", render: (r) => <span className="font-mono text-xs">{r.qtyRaw}</span> },
              { key: "amt", header: "Amount (Raw)", render: (r) => <span className="font-mono text-xs">{r.amountRaw}</span> },
              {
                key: "status",
                header: "Validation",
                render: (r) => (
                  <Badge variant={r.status === "valid" ? "success" : r.status === "error" ? "danger" : "warning"}>
                    {r.issueCode ?? r.status}
                  </Badge>
                ),
              },
              { key: "msg", header: "Data-Quality Note", render: (r) => <span className="text-xs text-slate-500">{r.message}</span> },
            ]}
          />
        </div>
      ) : null}

      {tab === "history" ? (
        <DataTable
          caption="Illustrative import history"
          rowKey={(h) => h.id}
          rows={history}
          columns={[
            { key: "id", header: "Job ID", render: (h) => <span className="font-mono text-xs">{h.id}</span> },
            { key: "file", header: "File Name", render: (h) => <span className="font-medium">{h.fileName}</span> },
            { key: "kind", header: "Kind", render: (h) => <Badge variant="muted">{h.kind}</Badge> },
            { key: "valid", header: "Valid / Total", align: "right", render: (h) => `${h.rowsValid} / ${h.rowsTotal}` },
            { key: "err", header: "Errors", align: "right", render: (h) => h.rowsError },
            {
              key: "status",
              header: "Status",
              render: (h) => (
                <Badge variant={h.status === "demo_reviewed" ? "success" : h.status === "needs_ocr" ? "warning" : "info"}>
                  {h.status}
                </Badge>
              ),
            },
          ]}
        />
      ) : null}

      {tab === "connectors" ? (
        <div className="grid gap-4 sm:grid-cols-2">
          {connectors.map((c) => (
            <Card key={c.id}>
              <CardHeader>
                <div className="flex items-start justify-between gap-2">
                  <CardTitle className="text-sm">{c.name}</CardTitle>
                  <Badge variant={c.status === "Simulated Adapter" ? "simulated" : "muted"}>
                    {c.status}
                  </Badge>
                </div>
                <CardDescription>Category: {c.category}</CardDescription>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">{c.lastSyncNote}</CardContent>
            </Card>
          ))}
        </div>
      ) : null}
    </div>
  );
}
