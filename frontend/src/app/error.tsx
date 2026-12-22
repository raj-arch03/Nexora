"use client";

import { ErrorState } from "@/components/ui/states";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="py-6">
      <ErrorState
        title="Unable to render this page"
        message={error.message || "An unexpected client error occurred."}
        onRetry={reset}
      />
    </div>
  );
}
