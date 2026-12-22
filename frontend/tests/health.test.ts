import { describe, expect, it } from "vitest";
import { getApiBaseUrl } from "@/lib/api";
import {
  AI_MODULES,
  DEMO_MODULES,
  INTEGRATED_MODULES,
  NEXORA_MODULES,
  getBreadcrumbs,
  getModuleByPath,
} from "@/lib/modules";

describe("frontend configuration and navigation", () => {
  it("strips trailing slashes from API base URL", () => {
    const previous = process.env.NEXT_PUBLIC_API_BASE_URL;
    process.env.NEXT_PUBLIC_API_BASE_URL = "http://localhost:8000/api/v1///";
    expect(getApiBaseUrl()).toBe("http://localhost:8000/api/v1");
    process.env.NEXT_PUBLIC_API_BASE_URL = previous;
  });

  it("includes Overview, 4 analytics modules, Nexora AI, Settings, and 8 more modules (15 total)", () => {
    expect(NEXORA_MODULES).toHaveLength(15);
    const hrefs = NEXORA_MODULES.map((item) => item.href);
    expect(new Set(hrefs).size).toBe(15);
  });

  it("targets exactly the four integrated analytics capabilities", () => {
    expect(INTEGRATED_MODULES.map((item) => item.id)).toEqual([
      "neurobiz",
      "profitpilot",
      "supplyiq",
      "pulse",
    ]);
  });

  it("lists Settings and all 8 demonstration/concept modules honestly", () => {
    expect(DEMO_MODULES.map((item) => item.id)).toEqual([
      "settings",
      "sentinel",
      "customeriq",
      "decisionos",
      "orgmind",
      "connect",
      "automate",
      "shield",
      "digital-twin",
    ]);
  });

  it("registers Nexora AI under the Intelligence group", () => {
    expect(AI_MODULES.map((item) => item.id)).toEqual(["nexora-ai"]);
    const aiMod = getModuleByPath("/nexora-ai");
    expect(aiMod?.group).toBe("Intelligence");
    expect(aiMod?.badgeLabel).toBe("Live");
  });

  it("labels Business Digital Twin as FUTURE concept", () => {
    const twin = getModuleByPath("/digital-twin");
    expect(twin?.targetClass).toBe("FUTURE");
    expect(twin?.prototypeMode).toBe("future-concept");
  });

  it("resolves breadcrumbs and handles trailing slashes", () => {
    expect(getBreadcrumbs("/")).toEqual([
      { label: "Nexora", href: "/" },
      { label: "Overview" },
    ]);
    expect(getBreadcrumbs("/profitpilot/")).toEqual([
      { label: "Nexora", href: "/" },
      { label: "Analytics" },
      { label: "ProfitPilot" },
    ]);
    expect(getBreadcrumbs("/digital-twin")).toEqual([
      { label: "Nexora", href: "/" },
      { label: "More Modules" },
      { label: "Business Digital Twin" },
    ]);
  });
});
