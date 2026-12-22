"use client";

import * as React from "react";
import { fetchBackendHealth } from "@/lib/api";
import type { HealthResponse } from "@/types/api";

export type HealthState =
  | { status: "loading" }
  | { status: "online"; data: HealthResponse }
  | { status: "error"; message: string };

interface HealthContextValue {
  health: HealthState;
  refresh: () => void;
}

const HealthContext = React.createContext<HealthContextValue | null>(null);

/** Fetch backend health once and share status across the header pill and Overview card. */
export function HealthProvider({ children }: { children: React.ReactNode }) {
  const [health, setHealth] = React.useState<HealthState>({ status: "loading" });

  const load = React.useCallback(async (signal?: AbortSignal) => {
    setHealth({ status: "loading" });
    try {
      const data = await fetchBackendHealth(signal);
      setHealth({ status: "online", data });
    } catch (error) {
      if (signal?.aborted) return;
      const message =
        error instanceof Error ? error.message : "Could not connect to the FastAPI backend.";
      setHealth({ status: "error", message });
    }
  }, []);

  React.useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  const refresh = React.useCallback(() => {
    void load();
  }, [load]);

  return (
    <HealthContext.Provider value={{ health, refresh }}>{children}</HealthContext.Provider>
  );
}

export function useHealth(): HealthContextValue {
  const context = React.useContext(HealthContext);
  if (!context) {
    throw new Error("useHealth must be used inside HealthProvider.");
  }
  return context;
}
