"use client";

import { Activity, CheckCircle2, Database, RefreshCw } from "lucide-react";
import { useHealth } from "@/components/health/health-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState, LoadingState } from "@/components/ui/states";
import { getApiBaseUrl } from "@/lib/api";

export function BackendHealthCard() {
  const { health, refresh } = useHealth();
  const apiUrl = `${getApiBaseUrl()}/health`;

  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between gap-4">
        <div className="min-w-0">
          <CardTitle className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-brand-600 dark:text-blue-400" aria-hidden="true" />
            Live Backend Connection
          </CardTitle>
          <CardDescription>
            Calls{" "}
            <code className="break-all rounded bg-slate-100 px-1 py-0.5 text-xs dark:bg-slate-800">
              {apiUrl}
            </code>{" "}
            to verify FastAPI and PostgreSQL status.
          </CardDescription>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={refresh}
          disabled={health.status === "loading"}
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${health.status === "loading" ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
          Recheck
        </Button>
      </CardHeader>

      <CardContent>
        {health.status === "loading" && (
          <LoadingState message="Checking FastAPI backend and PostgreSQL connectivity..." />
        )}

        {health.status === "error" && (
          <ErrorState
            title="Backend not reachable"
            message={health.message}
            hint="Ensure Docker Compose services are running (or start uvicorn on port 8000), then click Recheck."
            onRetry={refresh}
          />
        )}

        {health.status === "online" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="success">
                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                API: {health.data.status.toUpperCase()}
              </Badge>
              <Badge variant={health.data.database.status === "connected" ? "success" : "warning"}>
                <Database className="h-3.5 w-3.5" aria-hidden="true" />
                PostgreSQL: {health.data.database.status}
              </Badge>
            </div>

            <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950/60">
                <dt className="text-xs text-slate-500 dark:text-slate-400">Service</dt>
                <dd className="mt-0.5 font-medium">{health.data.service}</dd>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950/60">
                <dt className="text-xs text-slate-500 dark:text-slate-400">Version</dt>
                <dd className="mt-0.5 font-medium">{health.data.version}</dd>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950/60">
                <dt className="text-xs text-slate-500 dark:text-slate-400">Currency</dt>
                <dd className="mt-0.5 font-medium">{health.data.currency}</dd>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950/60">
                <dt className="text-xs text-slate-500 dark:text-slate-400">Timezone</dt>
                <dd className="mt-0.5 font-medium">{health.data.timezone}</dd>
              </div>
            </dl>

            <p className="text-xs text-slate-500 dark:text-slate-400">
              {health.data.database.detail} Environment: <strong>{health.data.environment}</strong>.
              Checked at <time dateTime={health.data.timestamp}>{health.data.timestamp}</time>.
            </p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
