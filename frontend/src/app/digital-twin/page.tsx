import type { Metadata } from "next";
import { DigitalTwinView } from "@/features/digital-twin/digital-twin-view";

export const metadata: Metadata = { title: "Business Digital Twin" };

export default function DigitalTwinPage() {
  return <DigitalTwinView />;
}
