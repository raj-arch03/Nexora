import { AlertCircle, Inbox, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface LoadingStateProps {
  message?: string;
  className?: string;
}

export function LoadingState({ message = "Loading data...", className }: LoadingStateProps) {
  return (
    <div
      role="status"
      className={cn(
        "flex items-center gap-2.5 rounded-2xl border border-[#E2E8F0] bg-white p-5 text-xs font-medium text-slate-600 shadow-card dark:border-slate-800/80 dark:bg-[#111A2E] dark:text-slate-300",
        className
      )}
    >
      <Loader2 className="h-4 w-4 animate-spin text-brand-600 dark:text-indigo-400" aria-hidden="true" />
      <span>{message}</span>
    </div>
  );
}

interface EmptyStateProps {
  title: string;
  description: string;
  action?: React.ReactNode;
  className?: string;
}

export function EmptyState({ title, description, action, className }: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#E2E8F0] bg-white/70 px-6 py-10 text-center dark:border-slate-700 dark:bg-[#111A2E]/60",
        className
      )}
    >
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-xl bg-[#F4F6FA] text-slate-400 dark:bg-slate-800 dark:text-slate-500">
        <Inbox className="h-5 w-5" aria-hidden="true" />
      </div>
      <p className="text-sm font-semibold text-[#17243B] dark:text-slate-100">{title}</p>
      <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500 dark:text-slate-400">
        {description}
      </p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

interface ErrorStateProps {
  title?: string;
  message: string;
  hint?: string;
  onRetry?: () => void;
  className?: string;
}

export function ErrorState({
  title = "Something went wrong",
  message,
  hint,
  onRetry,
  className,
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className={cn(
        "rounded-2xl border border-rose-200 bg-rose-50/90 p-5 dark:border-rose-900/70 dark:bg-rose-950/35",
        className
      )}
    >
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="flex items-center gap-2 text-sm font-semibold text-rose-800 dark:text-rose-200">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{title}</span>
          </div>
          <p className="mt-1 text-xs leading-relaxed text-rose-700 dark:text-rose-300">{message}</p>
          {hint ? (
            <p className="mt-1.5 text-[11px] leading-relaxed text-rose-700/85 dark:text-rose-300/85">
              {hint}
            </p>
          ) : null}
        </div>
        {onRetry ? (
          <Button variant="outline" size="sm" onClick={onRetry} className="shrink-0">
            Retry
          </Button>
        ) : null}
      </div>
    </div>
  );
}
