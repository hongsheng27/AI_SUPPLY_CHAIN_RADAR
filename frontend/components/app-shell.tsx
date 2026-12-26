import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";

import { MainNavigation } from "@/components/main-navigation";
import { plural } from "@/components/workspace-ui";
import { fetchDashboard } from "@/lib/api/workspace";

// How much there is to read. Every page has its own error message for an API
// that is down, so here the line is simply left out.
async function CorpusSize() {
  await connection();
  const size = await fetchDashboard().catch(() => null);
  if (!size) return null;

  return (
    <p className="ml-auto hidden text-sm text-muted md:block">
      {plural(size.source_count, "document")},{" "}
      {plural(size.signal_count, "signal")}
    </p>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <>
      <header className="wrap flex flex-wrap items-center gap-x-10 border-b border-line py-2.5">
        <Link
          href="/"
          className="flex min-h-11 items-center text-[1.0625rem] font-extrabold tracking-[-0.015em]"
        >
          AI Supply Chain Radar
        </Link>
        <MainNavigation />
        <Suspense fallback={null}>
          <CorpusSize />
        </Suspense>
      </header>
      <main>{children}</main>
    </>
  );
}
