import type { Metadata } from "next";
import { NexoraAIView } from "@/features/nexora-ai/nexora-ai-view";

export const metadata: Metadata = { title: "Nexora AI" };

export default function NexoraAIPage() {
  return <NexoraAIView />;
}
