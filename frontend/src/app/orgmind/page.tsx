import type { Metadata } from "next";
import { OrgMindView } from "@/features/orgmind/orgmind-view";

export const metadata: Metadata = { title: "OrgMind" };

export default function OrgMindPage() {
  return <OrgMindView />;
}
