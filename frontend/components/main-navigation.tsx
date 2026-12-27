"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { navigationItems, type NavigationItem } from "@/lib/navigation";

function isActive(pathname: string, { href, also }: NavigationItem) {
  if (pathname === href) return true;
  // The home page's address starts every other one.
  const roots = href === "/" ? also : [href, ...also];
  return roots.some((root) => pathname.startsWith(`${root}/`));
}

export function MainNavigation() {
  const pathname = usePathname();

  return (
    <nav
      aria-label="Main"
      className="-mb-2.5 flex max-w-full md:-mt-2.5 gap-x-[clamp(0.9rem,2.2vw,1.75rem)] overflow-x-auto"
    >
      {navigationItems.map((item) => {
        const active = isActive(pathname, item);

        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={`flex min-h-12 items-center border-b-3 pt-[3px] text-[0.9375rem] outline-offset-[-3px] md:min-h-16 ${
              active
                ? "border-ink font-bold"
                : "border-transparent font-medium text-muted hover:text-ink"
            }`}
          >
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
