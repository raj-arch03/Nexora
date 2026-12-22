import type { Metadata } from "next";
import { ConnectView } from "@/features/connect/connect-view";

export const metadata: Metadata = { title: "Nexora Connect" };

export default function ConnectPage() {
  return <ConnectView />;
}
