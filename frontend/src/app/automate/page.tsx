import type { Metadata } from "next";
import { AutomateView } from "@/features/automate/automate-view";

export const metadata: Metadata = { title: "Nexora Automate" };

export default function AutomatePage() {
  return <AutomateView />;
}
