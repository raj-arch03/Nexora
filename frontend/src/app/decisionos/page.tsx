import type { Metadata } from "next";
import { DecisionOSView } from "@/features/decisionos/decisionos-view";

export const metadata: Metadata = { title: "DecisionOS" };

export default function DecisionOSPage() {
  return <DecisionOSView />;
}
