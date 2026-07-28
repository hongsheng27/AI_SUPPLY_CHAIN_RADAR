import Link from "next/link";

import {
  EmptyState,
  WorkspaceHeader,
} from "@/components/workspace-ui";
import { fetchNodes } from "@/lib/api/workspace";

export default async function NodesPage() {
  const nodes = await fetchNodes();
  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <WorkspaceHeader
        code="NOD"
        eyebrow="Research / SQL graph"
        title="Supply-chain nodes"
        description="Directional, stored relationships and direct company exposure. This view does not run multi-hop inference."
        meta={
          <span className="font-mono text-xs text-muted">
            {nodes.total} persisted nodes
          </span>
        }
      />
      <section className="mt-8">
        {nodes.items.length ? (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {nodes.items.map((node) => (
              <Link
                key={node.id}
                href={`/nodes/${node.id}`}
                className="group rounded-3xl border border-line bg-panel p-6 transition hover:-translate-y-0.5 hover:border-ink/25"
              >
                <div className="flex justify-between gap-4">
                  <div>
                    <p className="eyebrow">
                      {node.category ?? `Node #${node.id}`}
                    </p>
                    <h2 className="mt-3 text-lg font-semibold">
                      {node.name}
                    </h2>
                  </div>
                  <span className="text-muted group-hover:text-ink">→</span>
                </div>
                <dl className="mt-6 grid grid-cols-2 gap-2 text-xs">
                  <div className="rounded-xl bg-canvas/70 p-3">
                    <dt className="text-muted">Companies</dt>
                    <dd className="mt-1 font-semibold">{node.company_count}</dd>
                  </div>
                  <div className="rounded-xl bg-canvas/70 p-3">
                    <dt className="text-muted">Signals</dt>
                    <dd className="mt-1 font-semibold">{node.signal_count}</dd>
                  </div>
                  <div className="rounded-xl bg-canvas/70 p-3">
                    <dt className="text-muted">Incoming</dt>
                    <dd className="mt-1 font-semibold">
                      {node.incoming_relation_count}
                    </dd>
                  </div>
                  <div className="rounded-xl bg-canvas/70 p-3">
                    <dt className="text-muted">Outgoing</dt>
                    <dd className="mt-1 font-semibold">
                      {node.outgoing_relation_count}
                    </dd>
                  </div>
                </dl>
              </Link>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No supply-chain nodes."
            body="The SQL graph is empty; no relationships are inferred for display."
          />
        )}
      </section>
    </div>
  );
}
