"use client";

import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  Pie,
  PieChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatINR, formatINRCompact, formatQty } from "@/lib/format";

const CHART_COLORS = {
  indigo: "#4F46E5",
  teal: "#0D9488",
  amber: "#D97706",
  rose: "#E11D48",
  slate: "#64748B",
  sky: "#0284C7",
  navy: "#17243B",
};

const TOOLTIP_STYLE = {
  backgroundColor: "rgba(23, 36, 59, 0.96)",
  border: "1px solid rgba(148, 163, 184, 0.2)",
  borderRadius: "12px",
  boxShadow: "0 12px 28px -6px rgba(15, 23, 42, 0.35)",
  color: "#F8FAFC",
  fontSize: "12px",
  padding: "9px 12px",
};

interface MonthlyDatum {
  label: string;
  revenue: number;
  operatingExpenses: number;
  netProfit: number;
  cashIn: number;
  cashOut: number;
  netCashFlow: number;
}

export function RevenueExpenseChart({ data }: { data: MonthlyDatum[] }) {
  return (
    <div className="h-[268px] w-full text-slate-500 dark:text-slate-400">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barGap={4}>
          <CartesianGrid vertical={false} strokeDasharray="3 3" stroke="rgba(148,163,184,0.22)" />
          <XAxis
            dataKey="label"
            axisLine={false}
            tickLine={false}
            tick={{ fontSize: 11, fill: "currentColor" }}
          />
          <YAxis
            axisLine={false}
            tickLine={false}
            tickFormatter={formatINRCompact}
            tick={{ fontSize: 11, fill: "currentColor" }}
            width={58}
          />
          <Tooltip
            cursor={{ fill: "rgba(79,70,229,0.05)" }}
            contentStyle={TOOLTIP_STYLE}
            formatter={(val) => formatINR(Number(val ?? 0))}
          />
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: "12px", paddingTop: "8px" }} />
          <Bar dataKey="revenue" name="Revenue" fill={CHART_COLORS.indigo} radius={[6, 6, 0, 0]} maxBarSize={32} />
          <Bar
            dataKey="operatingExpenses"
            name="Operating Expenses"
            fill={CHART_COLORS.teal}
            radius={[6, 6, 0, 0]}
            maxBarSize={32}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SalesTrendAreaChart({ data }: { data: MonthlyDatum[] }) {
  return (
    <div className="h-[268px] w-full text-slate-500 dark:text-slate-400">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="nexoraRevGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={CHART_COLORS.indigo} stopOpacity={0.22} />
              <stop offset="95%" stopColor={CHART_COLORS.indigo} stopOpacity={0.01} />
            </linearGradient>
            <linearGradient id="nexoraNetGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={CHART_COLORS.teal} stopOpacity={0.22} />
              <stop offset="95%" stopColor={CHART_COLORS.teal} stopOpacity={0.01} />
            </linearGradient>
          </defs>
          <CartesianGrid vertical={false} strokeDasharray="3 3" stroke="rgba(148,163,184,0.22)" />
          <XAxis
            dataKey="label"
            axisLine={false}
            tickLine={false}
            tick={{ fontSize: 11, fill: "currentColor" }}
          />
          <YAxis
            axisLine={false}
            tickLine={false}
            tickFormatter={formatINRCompact}
            tick={{ fontSize: 11, fill: "currentColor" }}
            width={58}
          />
          <Tooltip contentStyle={TOOLTIP_STYLE} formatter={(val) => formatINR(Number(val ?? 0))} />
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: "12px", paddingTop: "8px" }} />
          <Area
            type="monotone"
            dataKey="revenue"
            name="Revenue"
            stroke={CHART_COLORS.indigo}
            strokeWidth={2.2}
            fill="url(#nexoraRevGrad)"
          />
          <Area
            type="monotone"
            dataKey="netProfit"
            name="Net Profit (pre-tax)"
            stroke={CHART_COLORS.teal}
            strokeWidth={2.2}
            fill="url(#nexoraNetGrad)"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function CashFlowChart({ data }: { data: MonthlyDatum[] }) {
  return (
    <div className="h-[268px] w-full text-slate-500 dark:text-slate-400">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barGap={4}>
          <CartesianGrid vertical={false} strokeDasharray="3 3" stroke="rgba(148,163,184,0.22)" />
          <XAxis
            dataKey="label"
            axisLine={false}
            tickLine={false}
            tick={{ fontSize: 11, fill: "currentColor" }}
          />
          <YAxis
            axisLine={false}
            tickLine={false}
            tickFormatter={formatINRCompact}
            tick={{ fontSize: 11, fill: "currentColor" }}
            width={58}
          />
          <Tooltip contentStyle={TOOLTIP_STYLE} formatter={(val) => formatINR(Number(val ?? 0))} />
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: "12px", paddingTop: "8px" }} />
          <Bar dataKey="cashIn" name="Cash In" fill={CHART_COLORS.teal} radius={[6, 6, 0, 0]} maxBarSize={28} />
          <Bar dataKey="cashOut" name="Cash Out" fill={CHART_COLORS.rose} radius={[6, 6, 0, 0]} maxBarSize={28} />
          <Line
            type="monotone"
            dataKey="netCashFlow"
            name="Net Cash Flow"
            stroke={CHART_COLORS.indigo}
            strokeWidth={2.2}
            dot={{ r: 3, fill: CHART_COLORS.indigo }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

interface ForecastBandPoint {
  period: string;
  actual?: number;
  seasonalNaive?: number;
  statisticalExample?: number;
  bandBase?: number;
  bandRange?: number;
  lower?: number;
  upper?: number;
}

export function ForecastBandChart({
  data,
  unit,
  isLiveModel = false,
}: {
  data: ForecastBandPoint[];
  unit: "INR" | "units";
  isLiveModel?: boolean;
}) {
  const fmt = (v: number) => (unit === "INR" ? formatINR(v) : `${formatQty(v)} units`);
  const fmtAxis = (v: number) => (unit === "INR" ? formatINRCompact(v) : `${Math.round(v)}`);

  const prepared = data.map((p) => ({
    ...p,
    bandBase: p.lower ?? undefined,
    bandRange: p.lower !== undefined && p.upper !== undefined ? p.upper - p.lower : undefined,
  }));

  // Find the boundary between last historical actual and first forecast point
  const boundaryPeriod = [...data].reverse().find((p) => p.actual !== undefined)?.period;

  return (
    <div className="h-[300px] w-full text-slate-500 dark:text-slate-400">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={prepared} margin={{ top: 14, right: 12, left: 0, bottom: 0 }}>
          <CartesianGrid vertical={false} strokeDasharray="3 3" stroke="rgba(148,163,184,0.22)" />
          <XAxis
            dataKey="period"
            axisLine={false}
            tickLine={false}
            tick={{ fontSize: 11, fill: "currentColor" }}
          />
          <YAxis
            axisLine={false}
            tickLine={false}
            tickFormatter={fmtAxis}
            tick={{ fontSize: 11, fill: "currentColor" }}
            width={62}
          />
          <Tooltip
            contentStyle={TOOLTIP_STYLE}
            formatter={(val, name) => {
              if (name === "bandBase" || name === "bandRange") return null;
              return [fmt(Number(val ?? 0)), String(name)];
            }}
          />
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: "12px", paddingTop: "8px" }} />
          {boundaryPeriod ? (
            <ReferenceLine
              x={boundaryPeriod}
              stroke="#94A3B8"
              strokeDasharray="4 4"
              label={{
                value: "Forecast start",
                position: "insideTopRight",
                fill: "#64748B",
                fontSize: 10,
              }}
            />
          ) : null}
          <Area
            type="monotone"
            dataKey="bandBase"
            stackId="interval"
            stroke="none"
            fill="transparent"
            legendType="none"
            name="bandBase"
          />
          <Area
            type="monotone"
            dataKey="bandRange"
            stackId="interval"
            stroke="none"
            fill={CHART_COLORS.teal}
            fillOpacity={0.16}
            name={isLiveModel ? "80% Prediction Interval (ETS)" : "Illustrative Interval"}
          />
          <Line
            type="monotone"
            dataKey="actual"
            name={isLiveModel ? "Historical Actual" : "Historical Synthetic"}
            stroke={CHART_COLORS.navy}
            strokeWidth={2.5}
            dot={{ r: 2.5, fill: CHART_COLORS.navy }}
            connectNulls={false}
          />
          <Line
            type="monotone"
            dataKey="seasonalNaive"
            name={isLiveModel ? "Seasonal Naive Baseline" : "Seasonal Naive (Example)"}
            stroke={CHART_COLORS.amber}
            strokeWidth={2}
            strokeDasharray="5 4"
            dot={{ r: 2.5 }}
            connectNulls={false}
          />
          <Line
            type="monotone"
            dataKey="statisticalExample"
            name={isLiveModel ? "Statsmodels ETS Forecast" : "Statistical Forecast (Example)"}
            stroke={CHART_COLORS.indigo}
            strokeWidth={2.4}
            dot={{ r: 3, fill: CHART_COLORS.indigo }}
            connectNulls={false}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SimpleBarMetricChart({
  data,
  dataKey,
  label,
  unit = "INR",
  color = CHART_COLORS.indigo,
}: {
  data: Array<Record<string, string | number>>;
  dataKey: string;
  label: string;
  unit?: "INR" | "units" | "pct";
  color?: string;
}) {
  const fmt = (v: number) =>
    unit === "INR" ? formatINR(v) : unit === "pct" ? `${v}%` : formatQty(v);
  const fmtAxis = (v: number) =>
    unit === "INR" ? formatINRCompact(v) : unit === "pct" ? `${v}%` : `${Math.round(v)}`;

  return (
    <div className="h-[248px] w-full text-slate-500 dark:text-slate-400">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid vertical={false} strokeDasharray="3 3" stroke="rgba(148,163,184,0.22)" />
          <XAxis
            dataKey="name"
            axisLine={false}
            tickLine={false}
            tick={{ fontSize: 11, fill: "currentColor" }}
          />
          <YAxis
            axisLine={false}
            tickLine={false}
            tickFormatter={fmtAxis}
            tick={{ fontSize: 11, fill: "currentColor" }}
            width={58}
          />
          <Tooltip
            cursor={{ fill: "rgba(79,70,229,0.05)" }}
            contentStyle={TOOLTIP_STYLE}
            formatter={(val) => fmt(Number(val ?? 0))}
          />
          <Bar dataKey={dataKey} name={label} fill={color} radius={[6, 6, 0, 0]} maxBarSize={38} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function ComparisonBarChart({
  data,
  leftKey,
  leftName,
  rightKey,
  rightName,
}: {
  data: Array<Record<string, string | number>>;
  leftKey: string;
  leftName: string;
  rightKey: string;
  rightName: string;
}) {
  return (
    <div className="h-[268px] w-full text-slate-500 dark:text-slate-400">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barGap={4}>
          <CartesianGrid vertical={false} strokeDasharray="3 3" stroke="rgba(148,163,184,0.22)" />
          <XAxis
            dataKey="name"
            axisLine={false}
            tickLine={false}
            tick={{ fontSize: 11, fill: "currentColor" }}
          />
          <YAxis
            axisLine={false}
            tickLine={false}
            tickFormatter={formatINRCompact}
            tick={{ fontSize: 11, fill: "currentColor" }}
            width={58}
          />
          <Tooltip
            cursor={{ fill: "rgba(79,70,229,0.05)" }}
            contentStyle={TOOLTIP_STYLE}
            formatter={(val) => formatINR(Number(val ?? 0))}
          />
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: "12px", paddingTop: "8px" }} />
          <Bar dataKey={leftKey} name={leftName} fill={CHART_COLORS.slate} radius={[6, 6, 0, 0]} maxBarSize={32} />
          <Bar dataKey={rightKey} name={rightName} fill={CHART_COLORS.indigo} radius={[6, 6, 0, 0]} maxBarSize={32} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

const PIE_PALETTE = [
  CHART_COLORS.indigo,
  CHART_COLORS.teal,
  CHART_COLORS.amber,
  CHART_COLORS.sky,
  CHART_COLORS.rose,
];

export function SegmentDonutChart({
  data,
}: {
  data: Array<{ name: string; value: number }>;
}) {
  return (
    <div className="h-[248px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={data}
            dataKey="value"
            nameKey="name"
            cx="50%"
            cy="50%"
            innerRadius={56}
            outerRadius={84}
            paddingAngle={2.5}
          >
            {data.map((entry, idx) => (
              <Cell key={entry.name} fill={PIE_PALETTE[idx % PIE_PALETTE.length]} />
            ))}
          </Pie>
          <Tooltip contentStyle={TOOLTIP_STYLE} />
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: "12px" }} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}

/**
 * Compact sparkline rendered strictly from real backend series data.
 * Renders nothing if fewer than 2 real points are available.
 */
export function MiniSparkline({
  values,
  color = CHART_COLORS.indigo,
  id = "spark",
}: {
  values: number[];
  color?: string;
  id?: string;
}) {
  if (values.length < 2) return null;
  const data = values.map((v, idx) => ({ idx, v }));
  const gradId = `nexoraSpark-${id}`;
  return (
    <div className="h-10 w-full" aria-hidden="true">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 2, right: 2, left: 2, bottom: 2 }}>
          <defs>
            <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={color} stopOpacity={0.22} />
              <stop offset="95%" stopColor={color} stopOpacity={0.0} />
            </linearGradient>
          </defs>
          <Area
            type="monotone"
            dataKey="v"
            stroke={color}
            strokeWidth={1.75}
            fill={`url(#${gradId})`}
            dot={false}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
