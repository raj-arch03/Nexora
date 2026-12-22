import type { Metadata } from "next";
import { ProfitPilotView } from "@/features/profitpilot/profitpilot-view";

export const metadata: Metadata = { title: "ProfitPilot" };

export default function ProfitPilotPage() {
  return <ProfitPilotView />;
}
