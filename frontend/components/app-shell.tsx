"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { navigationGroups, navigationItems } from "@/lib/navigation";

function isActiveRoute(pathname: string, href: string) {
  if (href === "/") {
    return pathname === "/";
  }

  return pathname === href || pathname.startsWith(`${href}/`);
}

function RadarMark() {
  return (
    <span
      aria-hidden
      className="relative grid size-10 shrink-0 place-items-center overflow-hidden rounded-full border border-accent/35 bg-accent/10"
    >
      <span className="absolute size-7 rounded-full border border-accent/25" />
      <span className="absolute size-3.5 rounded-full border border-accent/45" />
      <span className="size-1.5 rounded-full bg-accent shadow-[0_0_14px_rgba(166,238,89,0.8)]" />
      <span className="absolute left-1/2 top-1/2 h-px w-5 origin-left -rotate-45 bg-accent/70" />
    </span>
  );
}

function Sidebar({
  pathname,
  onNavigate,
}: {
  pathname: string;
  onNavigate: () => void;
}) {
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 px-5 py-6">
        <RadarMark />
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold tracking-[-0.01em] text-white">
            AI Supply Chain Radar
          </p>
          <p className="mt-0.5 font-mono text-[10px] uppercase tracking-[0.16em] text-white/42">
            Evidence workbench
          </p>
        </div>
      </div>

      <nav
        aria-label="Primary navigation"
        className="flex-1 overflow-y-auto px-3 py-3"
      >
        <div className="space-y-6">
          {navigationGroups.map((group) => (
            <div key={group.label}>
              <p className="px-3 font-mono text-[9px] font-semibold uppercase tracking-[0.2em] text-white/30">
                {group.label}
              </p>
              <ul className="mt-2 space-y-1">
                {group.items.map((item) => {
                  const active = isActiveRoute(pathname, item.href);

                  return (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        onClick={onNavigate}
                        aria-current={active ? "page" : undefined}
                        className={`group flex min-h-10 items-center gap-3 rounded-xl px-3 text-sm transition ${
                          active
                            ? "bg-white/10 text-white"
                            : "text-white/58 hover:bg-white/6 hover:text-white"
                        }`}
                      >
                        <span
                          className={`grid size-7 place-items-center rounded-lg border font-mono text-[9px] font-semibold tracking-[0.08em] transition ${
                            active
                              ? "border-accent/35 bg-accent/10 text-accent"
                              : "border-white/10 bg-white/[0.025] text-white/38 group-hover:border-white/18 group-hover:text-white/65"
                          }`}
                        >
                          {item.code}
                        </span>
                        <span>{item.label}</span>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </div>
      </nav>

      <div className="p-4">
        <div className="rounded-2xl border border-white/9 bg-white/[0.035] p-4">
          <div className="flex items-center gap-2">
            <span className="size-1.5 rounded-full bg-accent" />
            <span className="font-mono text-[9px] uppercase tracking-[0.16em] text-white/45">
              Portfolio boundary
            </span>
          </div>
          <p className="mt-3 text-xs font-medium text-white/82">
            Closed-corpus engineering MVP
          </p>
          <p className="mt-1 text-[11px] leading-5 text-white/38">
            Per-assumption evidence only. No overall investment verdict.
          </p>
        </div>
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const currentItem =
    navigationItems.find((item) => isActiveRoute(pathname, item.href)) ??
    navigationItems[0];

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <button
        type="button"
        aria-label="Close navigation"
        onClick={() => setMobileOpen(false)}
        className={`fixed inset-0 z-30 bg-ink/55 backdrop-blur-sm transition lg:hidden ${
          mobileOpen ? "visible opacity-100" : "invisible opacity-0"
        }`}
      />

      <aside
        className={`fixed inset-y-0 left-0 z-40 w-[280px] border-r border-white/7 bg-ink transition-transform duration-300 lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <Sidebar pathname={pathname} onNavigate={() => setMobileOpen(false)} />
      </aside>

      <div className="min-h-screen lg:pl-[280px]">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-line/80 bg-canvas/88 px-5 backdrop-blur-xl sm:px-8 lg:px-10">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              aria-label="Open navigation"
              aria-expanded={mobileOpen}
              onClick={() => setMobileOpen(true)}
              className="grid size-9 shrink-0 place-items-center rounded-xl border border-line bg-panel text-lg lg:hidden"
            >
              <span aria-hidden>≡</span>
            </button>
            <div className="min-w-0">
              <p className="font-mono text-[9px] uppercase tracking-[0.18em] text-muted">
                Workspace
              </p>
              <p className="truncate text-sm font-semibold">
                {currentItem.label}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <div className="hidden items-center gap-2 rounded-full border border-line bg-panel px-3 py-1.5 sm:flex">
              <span className="size-1.5 rounded-full bg-source" />
              <span className="font-mono text-[10px] font-medium uppercase tracking-[0.08em] text-muted">
                API surface · connected
              </span>
            </div>
            <div className="flex items-center gap-2 rounded-full border border-line bg-panel px-3 py-1.5">
              <span className="size-1.5 rounded-full bg-accent-strong" />
              <span className="font-mono text-[10px] font-medium uppercase tracking-[0.08em] text-muted">
                AI · explicit only
              </span>
            </div>
          </div>
        </header>

        <main>{children}</main>
      </div>
    </div>
  );
}
