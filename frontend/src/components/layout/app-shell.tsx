"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ChevronDown,
  ChevronRight,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Sparkles,
  X,
} from "lucide-react";
import { useHealth } from "@/components/health/health-provider";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ModuleIcon } from "@/components/layout/module-icon";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Badge } from "@/components/ui/badge";
import { GROUP_ORDER, NEXORA_MODULES } from "@/lib/modules";
import { cn } from "@/lib/utils";
import type { ModuleItem } from "@/types/api";

function navPill(item: ModuleItem) {
  if (
    item.prototypeMode === "overview" ||
    item.prototypeMode === "integrated-target" ||
    item.prototypeMode === "ai-assistant"
  ) {
    return null;
  }
  if (item.prototypeMode === "future-concept") {
    return (
      <span className="shrink-0 rounded-full bg-white/10 px-2 py-0.5 text-[10px] font-medium text-slate-300">
        Concept
      </span>
    );
  }
  return (
    <span className="shrink-0 rounded-full bg-indigo-500/20 px-2 py-0.5 text-[10px] font-medium text-indigo-200">
      Demo
    </span>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname() || "/";
  const { health } = useHealth();
  const [mobileMenuOpen, setMobileMenuOpen] = React.useState(false);
  const [collapsed, setCollapsed] = React.useState(false);

  const normalizedPath = pathname.length > 1 ? pathname.replace(/\/+$/, "") : "/";
  const isInMoreModules = NEXORA_MODULES.some(
    (item) => item.group === "More Modules" && item.href === normalizedPath
  );
  const [moreOpen, setMoreOpen] = React.useState(isInMoreModules);

  React.useEffect(() => {
    setMobileMenuOpen(false);
    if (isInMoreModules) setMoreOpen(true);
  }, [pathname, isInMoreModules]);

  return (
    <div className="flex min-h-screen bg-[#F4F6FA] text-[#17243B] dark:bg-[#0B1120] dark:text-slate-100">
      {mobileMenuOpen ? (
        <button
          type="button"
          aria-label="Close navigation menu"
          onClick={() => setMobileMenuOpen(false)}
          className="fixed inset-0 z-30 bg-[#0B1120]/55 backdrop-blur-[2px] lg:hidden"
        />
      ) : null}

      {/* Deep navy enterprise sidebar */}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex flex-col border-r border-slate-800/80 bg-[#0F172A] text-slate-200 transition-all duration-200 lg:sticky lg:top-0 lg:h-screen lg:translate-x-0",
          collapsed ? "lg:w-[72px]" : "w-[252px]",
          mobileMenuOpen ? "w-[252px] translate-x-0 shadow-2xl" : "-translate-x-full"
        )}
      >
        {/* Brand header */}
        <div className="flex h-14 shrink-0 items-center justify-between border-b border-white/[0.08] px-4">
          <Link href="/" className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-brand-600 text-white shadow-sm ring-1 ring-inset ring-white/20">
              <Sparkles className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className={cn("min-w-0", collapsed && "lg:hidden")}>
              <p className="truncate text-[15px] font-semibold tracking-tight leading-none text-white">
                Nexora
              </p>
              <p className="mt-1 truncate text-[10px] font-medium tracking-wide text-slate-400">
                Enterprise Analytics
              </p>
            </div>
          </Link>

          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            aria-label="Close sidebar"
            className="rounded-lg p-1 text-slate-400 hover:bg-white/10 hover:text-white lg:hidden"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {/* Grouped navigation */}
        <nav className="flex-1 overflow-y-auto px-3 py-4" aria-label="Nexora navigation">
          {GROUP_ORDER.map((group) => {
            const items = NEXORA_MODULES.filter((item) => item.group === group);
            const isCollapsible = group === "More Modules";

            return (
              <div key={group} className="mb-5 last:mb-0">
                {isCollapsible ? (
                  <button
                    type="button"
                    onClick={() => setMoreOpen((prev) => !prev)}
                    aria-expanded={moreOpen}
                    className={cn(
                      "mb-1.5 flex w-full items-center justify-between rounded-lg px-2.5 py-1 text-[10.5px] font-semibold uppercase tracking-[0.08em] text-slate-400 transition hover:bg-white/[0.06] hover:text-slate-200",
                      collapsed && "lg:hidden"
                    )}
                  >
                    <span>{group}</span>
                    {moreOpen ? (
                      <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : (
                      <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                  </button>
                ) : (
                  <p
                    className={cn(
                      "mb-1.5 px-2.5 text-[10.5px] font-semibold uppercase tracking-[0.08em] text-slate-400",
                      collapsed && "lg:hidden"
                    )}
                  >
                    {group}
                  </p>
                )}

                {(!isCollapsible || moreOpen || collapsed) && (
                  <ul className="space-y-0.5">
                    {items.map((item) => {
                      const isActive = normalizedPath === item.href;
                      return (
                        <li key={item.id}>
                          <Link
                            href={item.href}
                            title={collapsed ? item.label : undefined}
                            aria-current={isActive ? "page" : undefined}
                            className={cn(
                              "group flex items-center rounded-xl px-2.5 py-2 text-[13.5px] transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500",
                              collapsed ? "lg:justify-center lg:px-2" : "justify-between gap-2",
                              isActive
                                ? "bg-brand-600/20 font-medium text-white ring-1 ring-inset ring-indigo-500/35"
                                : "text-slate-300 hover:bg-white/[0.07] hover:text-white"
                            )}
                          >
                            <span className="flex min-w-0 items-center gap-2.5">
                              <ModuleIcon
                                name={item.icon}
                                className={cn(
                                  "h-4 w-4 shrink-0 transition-colors",
                                  isActive
                                    ? "text-indigo-300"
                                    : "text-slate-400 group-hover:text-slate-200"
                                )}
                              />
                              <span className={cn("truncate", collapsed && "lg:hidden")}>
                                {item.label}
                              </span>
                            </span>
                            <span className={cn(collapsed && "lg:hidden")}>{navPill(item)}</span>
                          </Link>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            );
          })}
        </nav>

        {/* Sidebar footer */}
        <div className="shrink-0 border-t border-white/[0.08] p-3">
          <div
            className={cn(
              "mb-2 flex items-center gap-2.5 rounded-xl bg-white/[0.05] px-3 py-2 ring-1 ring-inset ring-white/[0.06]",
              collapsed && "lg:hidden"
            )}
          >
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-accent-600/20 text-xs font-semibold text-teal-300 ring-1 ring-inset ring-teal-500/30">
              BS
            </span>
            <div className="min-w-0">
              <p className="truncate text-xs font-semibold text-white">Bluebird Stationers</p>
              <p className="truncate text-[10px] text-slate-400">Demo Workspace</p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => setCollapsed((prev) => !prev)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className={cn(
              "hidden w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-400 transition hover:bg-white/[0.07] hover:text-white lg:flex",
              collapsed ? "justify-center" : "justify-start"
            )}
          >
            {collapsed ? (
              <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
            ) : (
              <>
                <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
                <span>Collapse</span>
              </>
            )}
          </button>
        </div>
      </aside>

      {/* Main content shell */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-3 border-b border-[#E2E8F0] bg-white/85 px-4 backdrop-blur-md dark:border-slate-800/80 dark:bg-[#0F172A]/85 sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
              className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800 lg:hidden"
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </button>
            <Breadcrumbs pathname={normalizedPath} />
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <span className="hidden items-center gap-1.5 rounded-full border border-[#E2E8F0] bg-[#F4F6FA] px-2.5 py-1 text-[11px] font-medium text-slate-600 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-300 md:inline-flex">
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  health.status === "online" && health.data.database.status === "connected"
                    ? "bg-accent-600"
                    : health.status === "error"
                      ? "bg-rose-500"
                      : "bg-amber-500"
                )}
                aria-hidden="true"
              />
              {health.status === "loading" && "Connecting"}
              {health.status === "error" && "API Offline"}
              {health.status === "online" &&
                (health.data.database.status === "connected"
                  ? "Workspace Live"
                  : "DB Unavailable")}
            </span>
            <Badge variant="muted" className="hidden sm:inline-flex">
              INR · Synthetic
            </Badge>
            <ThemeToggle />
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1360px] flex-1 p-4 sm:p-6 lg:p-8">{children}</main>

        <footer className="border-t border-[#E2E8F0] px-4 py-3 text-[11px] text-slate-500 dark:border-slate-800/80 dark:text-slate-400 sm:px-6 lg:px-8">
          <div className="mx-auto flex max-w-[1360px] flex-wrap items-center justify-between gap-2">
            <span>Nexora · Bluebird Stationers (Synthetic Demo Data)</span>
            <span>INR · Asia/Kolkata</span>
          </div>
        </footer>
      </div>
    </div>
  );
}
