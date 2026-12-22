import { LoadingState } from "@/components/ui/states";

export default function GlobalLoading() {
  return (
    <div className="py-6">
      <LoadingState message="Loading workspace view..." />
    </div>
  );
}
