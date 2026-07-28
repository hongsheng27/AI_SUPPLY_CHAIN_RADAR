import Link from "next/link";
import { notFound } from "next/navigation";

import {
  EmptyState,
  formatEnum,
  TraceableSignalCard,
} from "@/components/workspace-ui";
import { fetchNode } from "@/lib/api/workspace";

export default async function NodeDetailPage(
  props: PageProps<"/nodes/[nodeId]">,
) {
  const { nodeId } = await props.params;
  if (!/^[1-9]\d*$/.test(nodeId)) notFound();
  const node = await fetchNode(Number(nodeId));
  if (!node) notFound();
  const relations = [
    ...node.incoming_relations,
    ...node.outgoing_relations,
  ];

  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <Link href="/nodes" className="eyebrow hover:text-ink">
        ← Back to nodes
      </Link>
      <header className="mt-7 border-b border-line pb-8">
        <span className="semantic-chip semantic-chip--source">
          {node.category ?? `Node #${node.id}`}
        </span>
        <h1 className="mt-5 text-4xl font-semibold tracking-[-0.045em] sm:text-5xl">
          {node.name}
        </h1>
        <p className="mt-4 max-w-3xl text-sm leading-7 text-muted">
          {node.description ?? "No node description is persisted."}
        </p>
      </header>

      <section className="mt-8">
        <p className="eyebrow">Stored directional edges</p>
        <h2 className="mt-2 text-2xl font-semibold">Graph relationships</h2>
        <div className="mt-5 space-y-3">
          {relations.length ? (
            relations.map((relation) => (
              <article
                key={relation.id}
                className="rounded-2xl border border-line bg-panel p-5"
              >
                <div className="flex flex-wrap items-center gap-2 text-sm font-semibold">
                  <Link
                    href={`/nodes/${relation.from_node_id}`}
                    className="text-source hover:underline"
                  >
                    {relation.from_node_name}
                  </Link>
                  <span className="font-mono text-xs text-muted">→</span>
                  <span className="semantic-chip semantic-chip--missing">
                    {formatEnum(relation.relation_type)}
                  </span>
                  <span className="font-mono text-xs text-muted">→</span>
                  <Link
                    href={`/nodes/${relation.to_node_id}`}
                    className="text-source hover:underline"
                  >
                    {relation.to_node_name}
                  </Link>
                </div>
                {relation.schema_warning ? (
                  <p className="mt-3 text-xs leading-5 text-missing">
                    {relation.schema_warning}
                  </p>
                ) : null}
              </article>
            ))
          ) : (
            <EmptyState
              title="No incoming or outgoing edges."
              body="This view does not manufacture a multi-hop relationship."
            />
          )}
        </div>
      </section>

      <section className="mt-10 grid gap-6 border-t border-line pt-8 xl:grid-cols-[0.7fr_1.3fr]">
        <div>
          <p className="eyebrow">Direct exposure</p>
          <h2 className="mt-2 text-2xl font-semibold">Companies</h2>
          <div className="mt-5 space-y-3">
            {node.related_companies.length ? (
              node.related_companies.map((company) => (
                <Link
                  key={company.company_id}
                  href={`/companies/${company.company_id}`}
                  className="block rounded-2xl border border-line bg-panel p-4 transition hover:border-ink/25"
                >
                  <span className="font-semibold">
                    {company.company_name}
                  </span>
                  <span className="ml-2 text-xs text-muted">
                    {company.ticker ?? formatEnum(company.exposure_type)}
                  </span>
                </Link>
              ))
            ) : (
              <p className="text-sm text-muted">No direct company exposure.</p>
            )}
          </div>
        </div>
        <div>
          <p className="eyebrow">Source-grounded evidence</p>
          <h2 className="mt-2 text-2xl font-semibold">Recent signals</h2>
          <div className="mt-5 space-y-4">
            {node.recent_signals.length ? (
              node.recent_signals.map((signal) => (
                <TraceableSignalCard key={signal.id} signal={signal} />
              ))
            ) : (
              <p className="text-sm text-muted">
                No source-grounded signals for this node.
              </p>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
