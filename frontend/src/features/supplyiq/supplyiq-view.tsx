"use client";

import * as React from "react";
import { AlertTriangle } from "lucide-react";
import { SimpleBarMetricChart } from "@/components/charts/recharts-widgets";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ChartContainer } from "@/components/ui/chart-container";
import { DataTable } from "@/components/ui/data-table";
import { Drawer } from "@/components/ui/drawer";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input, Select } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { StatCard } from "@/components/ui/stat-card";
import { ErrorState, LoadingState } from "@/components/ui/states";
import { Tabs } from "@/components/ui/tabs";
import { TechnicalDetails } from "@/components/ui/technical-details";
import { formatINR, formatQty, formatShortDate } from "@/lib/format";
import {
  SYNTHETIC_INVENTORY_REFERENCE_DATE,
  fetchInventoryAging,
  fetchInventoryAlerts,
  fetchInventoryProducts,
  fetchInventorySummary,
  fetchInventoryValuation,
  fetchProductDetail,
  fetchPurchaseOrders,
  fetchStockMovements,
  parseInvDecimal,
} from "@/services/inventory-api";
import type {
  InventoryAgingResponse,
  InventoryAlertsResponse,
  InventorySummaryResponse,
  InventoryValuationResponse,
  PrimaryStockStatus,
  ProductCatalogItem,
  ProductDetailResponse,
  ProductListResponse,
  PurchaseOrderListResponse,
  StockMovementListResponse,
} from "@/types/inventory";

function statusBadge(status: PrimaryStockStatus) {
  switch (status) {
    case "stockout":
      return <Badge variant="danger">Stock-out</Badge>;
    case "low_stock":
      return <Badge variant="warning">Low stock</Badge>;
    case "dead_stock":
      return <Badge variant="muted">Dead stock</Badge>;
    case "new_item":
      return <Badge variant="info">New (grace)</Badge>;
    case "incomplete_cost":
      return <Badge variant="warning">Incomplete cost</Badge>;
    case "no_reorder":
      return <Badge variant="muted">No reorder level</Badge>;
    default:
      return <Badge variant="success">Healthy</Badge>;
  }
}

export function SupplyIQView() {
  const [asOfDate, setAsOfDate] = React.useState(SYNTHETIC_INVENTORY_REFERENCE_DATE);
  const [tab, setTab] = React.useState<"catalogue" | "alerts" | "movements" | "purchases">(
    "catalogue"
  );
  const [search, setSearch] = React.useState("");
  const [category, setCategory] = React.useState("all");
  const [statusFilter, setStatusFilter] = React.useState("all");
  const [movementType, setMovementType] = React.useState("all");
  const [movementSearch, setMovementSearch] = React.useState("");
  const [poStatus, setPoStatus] = React.useState("all");
  const [retryToken, setRetryToken] = React.useState(0);

  const [summary, setSummary] = React.useState<InventorySummaryResponse | null>(null);
  const [products, setProducts] = React.useState<ProductListResponse | null>(null);
  const [valuation, setValuation] = React.useState<InventoryValuationResponse | null>(null);
  const [alerts, setAlerts] = React.useState<InventoryAlertsResponse | null>(null);
  const [aging, setAging] = React.useState<InventoryAgingResponse | null>(null);
  const [movements, setMovements] = React.useState<StockMovementListResponse | null>(null);
  const [purchases, setPurchases] = React.useState<PurchaseOrderListResponse | null>(null);

  const [loading, setLoading] = React.useState(true);
  const [mvLoading, setMvLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [selectedSku, setSelectedSku] = React.useState<string | null>(null);
  const [productDetail, setProductDetail] = React.useState<ProductDetailResponse | null>(null);
  const [detailLoading, setDetailLoading] = React.useState(false);
  const [detailError, setDetailError] = React.useState<string | null>(null);

  // Main snapshot fetch (summary, valuation, alerts, ageing, purchases)
  React.useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setSelectedSku(null);

    Promise.all([
      fetchInventorySummary(asOfDate, controller.signal),
      fetchInventoryValuation(asOfDate, controller.signal),
      fetchInventoryAlerts(asOfDate, controller.signal),
      fetchInventoryAging(asOfDate, controller.signal),
      fetchPurchaseOrders({ asOf: asOfDate, status: poStatus, page: 1, pageSize: 200 }, controller.signal),
    ])
      .then(([sumRes, valRes, alRes, agRes, poRes]) => {
        setSummary(sumRes);
        setValuation(valRes);
        setAlerts(alRes);
        setAging(agRes);
        setPurchases(poRes);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setError(
          err instanceof Error ? err.message : "Failed to load live SupplyIQ data from FastAPI."
        );
        setLoading(false);
      });

    return () => controller.abort();
  }, [asOfDate, poStatus, retryToken]);

  // Catalogue search / category / status filter fetch (debounced)
  React.useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(
      () => {
        fetchInventoryProducts(
          { asOf: asOfDate, search, category, status: statusFilter, page: 1, pageSize: 100 },
          controller.signal
        )
          .then((res) => setProducts(res))
          .catch((err: unknown) => {
            if (controller.signal.aborted) return;
            setError(err instanceof Error ? err.message : "Failed to load product catalogue.");
          });
      },
      search.trim() ? 200 : 0
    );

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [asOfDate, search, category, statusFilter, retryToken]);

  // Movements ledger fetch (debounced search)
  React.useEffect(() => {
    const controller = new AbortController();
    setMvLoading(true);
    const timer = window.setTimeout(
      () => {
        fetchStockMovements(
          {
            asOf: asOfDate,
            movementType,
            search: movementSearch,
            page: 1,
            pageSize: 200,
          },
          controller.signal
        )
          .then((res) => {
            setMovements(res);
            setMvLoading(false);
          })
          .catch((err: unknown) => {
            if (controller.signal.aborted) return;
            setError(err instanceof Error ? err.message : "Failed to load stock movements.");
            setMvLoading(false);
          });
      },
      movementSearch.trim() ? 200 : 0
    );

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [asOfDate, movementType, movementSearch, retryToken]);

  const openProduct = React.useCallback(
    (sku: string) => {
      setSelectedSku(sku);
      setProductDetail(null);
      setDetailError(null);
      setDetailLoading(true);
      fetchProductDetail(sku, asOfDate)
        .then((res) => {
          setProductDetail(res);
          setDetailLoading(false);
        })
        .catch((err: unknown) => {
          setDetailError(err instanceof Error ? err.message : "Could not load product detail.");
          setDetailLoading(false);
        });
    },
    [asOfDate]
  );

  const valuationChartData = React.useMemo(
    () =>
      (valuation?.items ?? [])
        .filter((item) => item.inventory_value !== null)
        .map((item) => ({
          name: item.sku,
          value: parseInvDecimal(item.inventory_value) ?? 0,
        })),
    [valuation]
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="SupplyIQ"
        description="Inventory health, product catalogue, reorder alerts, purchase orders, and weighted-average valuation."
        badges={
          <>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-teal-50 px-2.5 py-0.5 text-[11px] font-medium text-teal-700 dark:border-teal-900 dark:bg-teal-950/60 dark:text-teal-300">
              <span className="h-1.5 w-1.5 rounded-full bg-teal-500" aria-hidden="true" />
              Inventory · Live
            </span>
            <Badge variant="muted">Demo Workspace · INR</Badge>
          </>
        }
      />

      <TechnicalDetails
        summaryLabel="Data Information · Bluebird Stationers (synthetic)"
        badges={
          summary ? (
            <>
              <Badge variant="muted">As-of {formatShortDate(summary.as_of)}</Badge>
              {summary.cache_in_sync !== null ? (
                <Badge variant={summary.cache_in_sync ? "success" : "danger"}>
                  {summary.cache_in_sync ? "Ledger in sync" : "Cache drift"}
                </Badge>
              ) : null}
            </>
          ) : null
        }
      >
        Derived deterministically via FastAPI + PostgreSQL using <code className="font-mono">inv-defs-v1</code>{" "}
        (weighted-average costing).
        {summary
          ? ` Synthetic reference date: ${formatShortDate(summary.reference_date)} · System today: ${formatShortDate(summary.system_current_date)}.`
          : ""}
      </TechnicalDetails>

      {error ? (
        <ErrorState
          title="Unable to load live inventory data"
          message={error}
          hint="No hardcoded fallback values are shown. Ensure the backend API (localhost:8000) and PostgreSQL database are running, then click Retry."
          onRetry={() => setRetryToken((t) => t + 1)}
        />
      ) : null}

      {loading && !summary ? (
        <LoadingState message="Replaying append-only stock movement ledger from PostgreSQL..." />
      ) : null}

      {!error && summary && summary.status === "incomplete" ? (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900 dark:border-amber-900/70 dark:bg-amber-950/30 dark:text-amber-200"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <div>
            <p className="font-semibold">Incomplete inventory valuation</p>
            <p className="mt-0.5">
              {valuation?.explanation ?? summary.incomplete_reason} Complete total value is{" "}
              <strong>Incomplete (null)</strong> — never replaced with zero.
            </p>
          </div>
        </div>
      ) : null}

      {!error && summary ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            label="Active SKUs"
            value={String(summary.total_skus)}
            subtitle={`${formatQty(parseInvDecimal(summary.total_units_on_hand) ?? 0)} on hand · ${formatQty(parseInvDecimal(summary.total_units_available) ?? 0)} available`}
          />
          <StatCard
            label="Known Inventory Value"
            value={formatINR(parseInvDecimal(summary.known_valuation))}
            subtitle={`${summary.incomplete_valuation_count} SKU(s) incomplete · Complete: ${summary.complete_valuation === null ? "Incomplete" : formatINR(parseInvDecimal(summary.complete_valuation))}`}
          />
          <StatCard
            label="Reorder & Stock Alerts"
            value={String(summary.low_stock_count + summary.stockout_count)}
            subtitle={`${summary.stockout_count} stock-out · ${summary.low_stock_count} low · ${summary.dead_stock_count} dead`}
          />
          <StatCard
            label="On Order (Incoming)"
            value={formatQty(parseInvDecimal(summary.total_units_on_order) ?? 0)}
            subtitle={`Open PO value: ${formatINR(parseInvDecimal(summary.open_purchase_order_value))}`}
          />
        </div>
      ) : null}

      <FilterBar>
        <Tabs
          value={tab}
          onChange={setTab}
          options={[
            { value: "catalogue", label: "Product Catalogue", count: products?.total },
            { value: "alerts", label: "Alerts & Ageing", count: alerts?.items.length },
            { value: "movements", label: "Stock Movements", count: movements?.total },
            { value: "purchases", label: "Purchase History", count: purchases?.total },
          ]}
        />
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <label className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
            <span>Snapshot as-of:</span>
            <Input
              type="date"
              aria-label="Stock snapshot date"
              value={asOfDate}
              onChange={(e) => setAsOfDate(e.target.value || SYNTHETIC_INVENTORY_REFERENCE_DATE)}
              className="h-9 w-36 text-xs"
            />
          </label>
          <Badge variant="muted">{summary?.definition_version ?? "inv-defs-v1"}</Badge>
        </div>
      </FilterBar>

      {!error && tab === "catalogue" ? (
        <div className="space-y-6">
          <FilterBar>
            <div className="flex flex-wrap items-center gap-2">
              <Input
                placeholder="Search SKU, name, supplier..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                aria-label="Search products"
                className="w-60"
              />
              <Select
                aria-label="Filter by category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
              >
                <option value="all">All categories</option>
                {(products?.categories ?? []).map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </Select>
              <Select
                aria-label="Filter by stock status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="all">All statuses</option>
                <option value="stockout">Stock-out</option>
                <option value="low_stock">Low stock</option>
                <option value="dead_stock">Dead stock</option>
                <option value="new_item">New (90d grace)</option>
                <option value="no_reorder">No reorder level</option>
                <option value="incomplete_cost">Incomplete cost</option>
                <option value="healthy">Healthy</option>
              </Select>
            </div>
            <span className="text-xs text-slate-500">Click any SKU for ledger &amp; PO detail</span>
          </FilterBar>

          <DataTable
            loading={loading && !products}
            caption="Product catalogue and balances"
            rowKey={(r: ProductCatalogItem) => r.product_id}
            rows={products?.items ?? []}
            onRowClick={(r) => openProduct(r.sku)}
            columns={[
              {
                key: "sku",
                header: "SKU",
                sortValue: (r) => r.sku,
                render: (r) => <span className="font-mono text-xs font-medium">{r.sku}</span>,
              },
              { key: "name", header: "Product", sortValue: (r) => r.name, render: (r) => r.name },
              {
                key: "cat",
                header: "Category",
                sortValue: (r) => r.category,
                render: (r) => r.category,
              },
              {
                key: "sup",
                header: "Supplier",
                sortValue: (r) => r.supplier_name ?? "",
                render: (r) => r.supplier_name ?? "—",
              },
              {
                key: "qty",
                header: "On Hand",
                align: "right",
                sortValue: (r) => parseInvDecimal(r.on_hand) ?? 0,
                render: (r) => formatQty(parseInvDecimal(r.on_hand) ?? 0),
              },
              {
                key: "ord",
                header: "On Order",
                align: "right",
                sortValue: (r) => parseInvDecimal(r.on_order) ?? 0,
                render: (r) => formatQty(parseInvDecimal(r.on_order) ?? 0),
              },
              {
                key: "cost",
                header: "Avg Cost",
                align: "right",
                sortValue: (r) => parseInvDecimal(r.avg_cost) ?? -1,
                render: (r) => (r.avg_cost === null ? "Incomplete" : `₹${r.avg_cost}`),
              },
              {
                key: "val",
                header: "Valuation",
                align: "right",
                sortValue: (r) => parseInvDecimal(r.inventory_value) ?? -1,
                render: (r) => formatINR(parseInvDecimal(r.inventory_value)),
              },
              {
                key: "status",
                header: "Status",
                render: (r) => statusBadge(r.primary_status),
              },
            ]}
          />

          <ChartContainer
            title="Inventory Value by SKU (Known Cost Only)"
            description="Items with missing unit cost (e.g. BB-SPC-021) are excluded rather than shown as zero."
          >
            <SimpleBarMetricChart
              data={valuationChartData}
              dataKey="value"
              label="Inventory Value"
              unit="INR"
              color="#10b981"
            />
          </ChartContainer>
        </div>
      ) : null}

      {!error && tab === "alerts" ? (
        <div className="space-y-6">
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {(aging?.buckets ?? []).map((b) => (
              <Card key={b.bucket}>
                <CardHeader>
                  <CardTitle className="text-sm">{b.label}</CardTitle>
                  <CardDescription>
                    {b.sku_count} SKU(s) · {formatQty(parseInvDecimal(b.units_on_hand) ?? 0)} units
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-1.5 text-xs">
                  <div className="flex justify-between">
                    <span className="text-slate-500">Known value</span>
                    <span className="font-semibold tabular-nums">
                      {formatINR(parseInvDecimal(b.known_value))}
                    </span>
                  </div>
                  {b.skus.length > 0 ? (
                    <p className="font-mono text-[11px] text-slate-500">{b.skus.join(", ")}</p>
                  ) : null}
                </CardContent>
              </Card>
            ))}
          </div>

          {alerts && alerts.new_item_grace_skus.length > 0 ? (
            <div className="rounded-lg border border-sky-200 bg-sky-50/70 px-4 py-2.5 text-xs text-sky-900 dark:border-sky-900/70 dark:bg-sky-950/30 dark:text-sky-200">
              <strong>New-product grace period ({alerts.dead_stock_days} days):</strong>{" "}
              <span className="font-mono">{alerts.new_item_grace_skus.join(", ")}</span> excluded
              from dead-stock alerts under rule <code className="font-mono">O-9</code>.
            </div>
          ) : null}

          <DataTable
            caption="Inventory reorder, dead-stock, and data-completeness alerts"
            rowKey={(a) => `${a.sku}:${a.alert_type}`}
            rows={alerts?.items ?? []}
            onRowClick={(a) => openProduct(a.sku)}
            columns={[
              {
                key: "sku",
                header: "SKU",
                sortValue: (a) => a.sku,
                render: (a) => <span className="font-mono text-xs font-medium">{a.sku}</span>,
              },
              { key: "name", header: "Product", render: (a) => a.name },
              {
                key: "type",
                header: "Alert",
                sortValue: (a) => a.alert_type,
                render: (a) => (
                  <Badge
                    variant={
                      a.severity === "critical"
                        ? "danger"
                        : a.severity === "warning"
                          ? "warning"
                          : "muted"
                    }
                  >
                    {a.alert_type}
                  </Badge>
                ),
              },
              {
                key: "qty",
                header: "On Hand",
                align: "right",
                render: (a) => formatQty(parseInvDecimal(a.on_hand) ?? 0),
              },
              {
                key: "msg",
                header: "Detail",
                render: (a) => <span className="text-xs text-slate-600 dark:text-slate-300">{a.message}</span>,
              },
            ]}
          />
        </div>
      ) : null}

      {!error && tab === "movements" ? (
        <div className="space-y-3">
          <FilterBar>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Input
                placeholder="Search SKU, movement ref, reason..."
                value={movementSearch}
                onChange={(e) => setMovementSearch(e.target.value)}
                aria-label="Search stock movements"
                className="w-60"
              />
              <Select
                aria-label="Filter movement type"
                value={movementType}
                onChange={(e) => setMovementType(e.target.value)}
              >
                <option value="all">All movement types</option>
                <option value="opening">opening</option>
                <option value="purchase_receipt">purchase_receipt</option>
                <option value="sale">sale</option>
                <option value="customer_return">customer_return</option>
                <option value="supplier_return">supplier_return</option>
                <option value="adjustment">adjustment</option>
                <option value="write_off">write_off</option>
              </Select>
            </div>
            <Badge variant="muted">
              Append-only ledger · Showing up to {movements?.items.length ?? 0} of{" "}
              {movements?.total ?? 0}
            </Badge>
          </FilterBar>
          <DataTable
            loading={mvLoading}
            caption="Append-only stock movement ledger"
            pageSize={12}
            rowKey={(m) => m.id}
            rows={movements?.items ?? []}
            columns={[
              {
                key: "date",
                header: "Date",
                sortValue: (m) => m.movement_date,
                render: (m) => formatShortDate(m.movement_date),
              },
              {
                key: "sku",
                header: "SKU",
                sortValue: (m) => m.sku,
                render: (m) => <span className="font-mono text-xs">{m.sku}</span>,
              },
              {
                key: "type",
                header: "Movement",
                sortValue: (m) => m.movement_type,
                render: (m) => <Badge variant="muted">{m.movement_type}</Badge>,
              },
              {
                key: "qty",
                header: "Qty Signed",
                align: "right",
                sortValue: (m) => parseInvDecimal(m.quantity_signed) ?? 0,
                render: (m) => {
                  const val = parseInvDecimal(m.quantity_signed) ?? 0;
                  return (
                    <span
                      className={
                        val < 0
                          ? "text-rose-600 dark:text-rose-400"
                          : "text-emerald-700 dark:text-emerald-400"
                      }
                    >
                      {val > 0 ? `+${m.quantity_signed}` : m.quantity_signed}
                    </span>
                  );
                },
              },
              {
                key: "cost",
                header: "Unit Cost",
                align: "right",
                render: (m) => (m.unit_cost === null ? "Missing" : `₹${m.unit_cost}`),
              },
              {
                key: "ref",
                header: "Reference",
                render: (m) => (
                  <span className="font-mono text-xs">{m.reference_id ?? m.movement_ref}</span>
                ),
              },
            ]}
          />
        </div>
      ) : null}

      {!error && tab === "purchases" ? (
        <div className="space-y-3">
          <FilterBar>
            <Select
              aria-label="Filter purchase order status"
              value={poStatus}
              onChange={(e) => setPoStatus(e.target.value)}
            >
              <option value="all">All PO statuses</option>
              <option value="ordered">ordered</option>
              <option value="partially_received">partially_received</option>
              <option value="received">received</option>
              <option value="cancelled">cancelled</option>
            </Select>
            <span className="text-xs text-slate-500">
              Open PO value: {formatINR(parseInvDecimal(purchases?.open_po_value))} · Showing up to{" "}
              {purchases?.items.length ?? 0} of {purchases?.total ?? 0}
            </span>
          </FilterBar>
          <DataTable
            loading={loading && !purchases}
            caption="Purchase order history"
            pageSize={12}
            rowKey={(p) => p.id}
            rows={purchases?.items ?? []}
            onRowClick={(p) => openProduct(p.sku)}
            columns={[
              {
                key: "po",
                header: "PO #",
                sortValue: (p) => p.po_number,
                render: (p) => <span className="font-mono text-xs">{p.po_number}</span>,
              },
              {
                key: "date",
                header: "Order Date",
                sortValue: (p) => p.order_date,
                render: (p) => formatShortDate(p.order_date),
              },
              { key: "sup", header: "Supplier", render: (p) => p.supplier_name },
              {
                key: "sku",
                header: "SKU",
                render: (p) => <span className="font-mono text-xs">{p.sku}</span>,
              },
              {
                key: "ord",
                header: "Ordered",
                align: "right",
                render: (p) => formatQty(parseInvDecimal(p.quantity_ordered) ?? 0),
              },
              {
                key: "rec",
                header: "Received",
                align: "right",
                render: (p) => formatQty(parseInvDecimal(p.quantity_received) ?? 0),
              },
              {
                key: "tot",
                header: "Amount",
                align: "right",
                sortValue: (p) => parseInvDecimal(p.total_amount) ?? 0,
                render: (p) => formatINR(parseInvDecimal(p.total_amount)),
              },
              {
                key: "status",
                header: "Status",
                render: (p) => (
                  <Badge
                    variant={
                      p.status === "received"
                        ? "success"
                        : p.status === "partially_received"
                          ? "warning"
                          : "info"
                    }
                  >
                    {p.status}
                  </Badge>
                ),
              },
            ]}
          />
        </div>
      ) : null}

      <Drawer
        open={selectedSku !== null}
        onClose={() => setSelectedSku(null)}
        title={productDetail?.product.name ?? selectedSku ?? "Product detail"}
        subtitle={
          productDetail
            ? `${productDetail.product.sku} · ${productDetail.product.supplier_name ?? "No supplier"} · as of ${formatShortDate(productDetail.as_of)}`
            : undefined
        }
      >
        {detailLoading ? (
          <LoadingState message="Loading product ledger & purchase history..." />
        ) : null}
        {detailError ? (
          <ErrorState
            title="Could not load product detail"
            message={detailError}
            onRetry={selectedSku ? () => openProduct(selectedSku) : undefined}
          />
        ) : null}
        {productDetail ? (
          <div className="space-y-5 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              {statusBadge(productDetail.product.primary_status)}
              <Badge variant="muted">{productDetail.product.category}</Badge>
              {productDetail.product.inventory_aging_bucket ? (
                <Badge variant="muted">
                  Ageing: {productDetail.product.inventory_aging_bucket}
                </Badge>
              ) : null}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950">
                <p className="text-xs text-slate-500">On hand / Available</p>
                <p className="mt-0.5 text-lg font-semibold">
                  {formatQty(parseInvDecimal(productDetail.product.on_hand) ?? 0)}
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950">
                <p className="text-xs text-slate-500">Reorder level</p>
                <p className="mt-0.5 text-lg font-semibold">
                  {productDetail.product.reorder_level === null
                    ? "Not set"
                    : formatQty(parseInvDecimal(productDetail.product.reorder_level) ?? 0)}
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950">
                <p className="text-xs text-slate-500">Weighted avg cost</p>
                <p className="mt-0.5 font-semibold">
                  {productDetail.product.avg_cost === null
                    ? "Incomplete"
                    : `₹${productDetail.product.avg_cost}`}
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950">
                <p className="text-xs text-slate-500">Valuation</p>
                <p className="mt-0.5 font-semibold">
                  {formatINR(parseInvDecimal(productDetail.product.inventory_value), true)}
                </p>
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
              <p className="font-semibold text-slate-700 dark:text-slate-200">
                Movement Breakdown (≤ {formatShortDate(productDetail.as_of)})
              </p>
              <div className="mt-2 grid grid-cols-3 gap-2 tabular-nums">
                <div>Opening: {productDetail.movement_breakdown.opening_qty}</div>
                <div>Receipts: {productDetail.movement_breakdown.receipts_qty}</div>
                <div>Returns: {productDetail.movement_breakdown.returns_qty}</div>
                <div>Issues: {productDetail.movement_breakdown.issues_qty}</div>
                <div>Adjustments: {productDetail.movement_breakdown.adjustments_qty}</div>
                <div className="font-semibold">
                  Closing: {productDetail.movement_breakdown.closing_qty}
                </div>
              </div>
              <p className="mt-2 text-slate-400">
                Source: {productDetail.product.source_type} (
                {productDetail.product.source_ref ?? "synthetic"}) · {productDetail.definition_version}
              </p>
            </div>

            <div>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Purchase History ({productDetail.purchase_orders.length})
              </h3>
              {productDetail.purchase_orders.length === 0 ? (
                <p className="text-xs text-slate-500">No purchase orders recorded for this SKU.</p>
              ) : (
                <ul className="space-y-1.5">
                  {productDetail.purchase_orders.slice(0, 6).map((po) => (
                    <li
                      key={po.id}
                      className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
                    >
                      <div>
                        <p className="font-mono font-medium">{po.po_number}</p>
                        <p className="text-slate-500">
                          {formatShortDate(po.order_date)} · {po.supplier_name} · {po.status}
                        </p>
                      </div>
                      <span className="tabular-nums">
                        {formatQty(parseInvDecimal(po.quantity_received) ?? 0)}/
                        {formatQty(parseInvDecimal(po.quantity_ordered) ?? 0)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Ledger History ({productDetail.movements.length})
              </h3>
              <ul className="space-y-1.5">
                {productDetail.movements.slice(0, 15).map((m) => (
                  <li
                    key={m.id}
                    className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
                  >
                    <div>
                      <p className="font-medium">{m.movement_type}</p>
                      <p className="text-slate-500">
                        {formatShortDate(m.movement_date)} · {m.reference_id ?? m.movement_ref}
                        {m.reason ? ` · ${m.reason}` : ""}
                      </p>
                    </div>
                    <span className="font-semibold tabular-nums">
                      {(parseInvDecimal(m.quantity_signed) ?? 0) > 0
                        ? `+${m.quantity_signed}`
                        : m.quantity_signed}
                    </span>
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
