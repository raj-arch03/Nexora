import type { Metadata } from "next";
import { ShieldView } from "@/features/shield/shield-view";

export const metadata: Metadata = { title: "Nexora Shield" };

export default function ShieldPage() {
  return <ShieldView />;
}
