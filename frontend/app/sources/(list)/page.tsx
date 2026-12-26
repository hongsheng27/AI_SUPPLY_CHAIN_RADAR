import type { Metadata } from "next";
import Link from "next/link";

import { SourceCorpusWorkspace } from "@/components/source-corpus-workspace";
import { PageHead, plural } from "@/components/workspace-ui";
import { fetchSources } from "@/lib/api/sources";
import { fetchProviderCapabilities } from "@/lib/api/workspace";

export const metadata: Metadata = { title: "Documents" };

function parseRequestedSourceIds(value: string | string[] | undefined) {
  return new Set([value ?? []].flat().map(Number));
}

export default async function SourcesPage(props: PageProps<"/sources">) {
  const [sources, capabilities, searchParams] = await Promise.all([
    fetchSources(),
    fetchProviderCapabilities(),
    props.searchParams,
  ]);
  // Documents that were just uploaded arrive selected.
  const requested = parseRequestedSourceIds(searchParams.source_id);
  const selected = sources.items
    .filter((source) => requested.has(source.id))
    .map((source) => source.id);
  // Newest first; documents without a date come last.
  const newestFirst = [...sources.items].sort(
    (a, b) =>
      (b.published_at ?? "").localeCompare(a.published_at ?? "") || b.id - a.id,
  );

  return (
    <>
      <PageHead
        title="Documents"
        action={
          <Link href="/sources/new" className="btn btn-ink">
            Add a document
          </Link>
        }
      >
        <p className="text-lg text-muted">
          Everything the site says comes from these.
        </p>
      </PageHead>
      {searchParams.upload === "success" && selected.length ? (
        <div className="wrap pb-6">
          <p role="status" className="notice">
            {plural(selected.length, "document")} added and selected below.
          </p>
        </div>
      ) : null}
      <SourceCorpusWorkspace
        sources={newestFirst}
        capabilities={capabilities}
        initialSelectedSourceIds={selected}
      />
    </>
  );
}
