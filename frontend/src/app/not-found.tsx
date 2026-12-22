import Link from "next/link";
import { EmptyState } from "@/components/ui/states";

export default function NotFound() {
  return (
    <div className="py-10">
      <EmptyState
        title="Page not found"
        description="That route is not part of the revised Nexora prototype scope. Note that Nexora AI is excluded from this prototype phase."
        action={
          <Link
            href="/"
            className="inline-flex h-8 items-center rounded-lg bg-brand-600 px-3 text-xs font-medium text-white transition hover:bg-brand-700"
          >
            Back to Workspace Overview
          </Link>
        }
      />
    </div>
  );
}
