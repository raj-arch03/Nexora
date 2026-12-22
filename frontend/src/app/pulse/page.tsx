import type { Metadata } from "next";
import { PulseView } from "@/features/pulse/pulse-view";

export const metadata: Metadata = { title: "Nexora Pulse" };

export default function PulsePage() {
  return <PulseView />;
}
