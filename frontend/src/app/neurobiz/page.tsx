import type { Metadata } from "next";
import { NeuroBizView } from "@/features/neurobiz/neurobiz-view";

export const metadata: Metadata = { title: "NeuroBiz" };

export default function NeuroBizPage() {
  return <NeuroBizView />;
}
