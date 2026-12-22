import { FlaskConical, Info, Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";

type DemoBannerTone = "demo" | "illustrative" | "future";

interface DemoBannerProps {
  tone?: DemoBannerTone;
  title: string;
  description: string;
  className?: string;
}

const toneStyles: Record<DemoBannerTone, string> = {
  demo: "border-indigo-200/70 bg-indigo-50/60 text-[#17243B] dark:border-indigo-900/60 dark:bg-indigo-950/30 dark:text-indigo-200",
  illustrative:
    "border-teal-200/70 bg-teal-50/60 text-[#17243B] dark:border-teal-900/60 dark:bg-teal-950/30 dark:text-teal-200",
  future:
    "border-[#E2E8F0] bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900/70 dark:text-slate-300",
};

const iconStyles: Record<DemoBannerTone, string> = {
  demo: "text-brand-600 dark:text-indigo-400",
  illustrative: "text-accent-600 dark:text-teal-400",
  future: "text-slate-500 dark:text-slate-400",
};

/** Compact disclosure strip rendered on demonstration and future-concept modules. */
export function DemoBanner({ tone = "demo", title, description, className }: DemoBannerProps) {
  const Icon = tone === "future" ? Info : tone === "illustrative" ? Sparkles : FlaskConical;
  return (
    <div
      role="note"
      className={cn(
        "flex items-center gap-2.5 rounded-xl border px-3.5 py-2.5 text-xs",
        toneStyles[tone],
        className
      )}
    >
      <Icon className={cn("h-3.5 w-3.5 shrink-0", iconStyles[tone])} aria-hidden="true" />
      <p className="min-w-0 leading-snug">
        <span className="font-semibold">{title}</span>
        <span className="mx-1.5 opacity-40">·</span>
        <span className="text-slate-600 dark:text-slate-300">{description}</span>
      </p>
    </div>
  );
}
