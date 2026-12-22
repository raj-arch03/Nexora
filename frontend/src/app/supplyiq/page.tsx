import type { Metadata } from "next";
import { SupplyIQView } from "@/features/supplyiq/supplyiq-view";

export const metadata: Metadata = { title: "SupplyIQ" };

export default function SupplyIQPage() {
  return <SupplyIQView />;
}
