import type { Metadata } from "next";
import { CustomerIQView } from "@/features/customeriq/customeriq-view";

export const metadata: Metadata = { title: "CustomerIQ" };

export default function CustomerIQPage() {
  return <CustomerIQView />;
}
