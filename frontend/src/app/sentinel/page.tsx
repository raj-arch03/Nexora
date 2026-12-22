import type { Metadata } from "next";
import { SentinelView } from "@/features/sentinel/sentinel-view";

export const metadata: Metadata = { title: "Nexora Sentinel" };

export default function SentinelPage() {
  return <SentinelView />;
}
