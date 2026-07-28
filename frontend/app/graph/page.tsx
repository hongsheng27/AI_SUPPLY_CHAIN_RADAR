import type { Metadata } from "next";

import { GraphExplorer } from "@/components/graph-explorer";
import { EmptyState, WorkspaceHeader } from "@/components/workspace-ui";
import { fetchGraph } from "@/lib/api/workspace";

export const metadata: Metadata = {
  title: "Graph Explorer",
};

export default async function GraphPage() {
  const graph = await fetchGraph();

  return (
    <div className="mx-auto w-full max-w-[1600px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <WorkspaceHeader
        code="3D"
        eyebrow="Research / Interactive SQL graph"
        title="Graph Explorer"
        description="Explore persisted company exposure and supply-chain relationships in three dimensions. Rotate, zoom, drag, and inspect without triggering an AI provider."
        meta={
          <span className="rounded-full border border-support/20 bg-support/7 px-4 py-2 font-mono text-[10px] font-semibold uppercase tracking-[0.13em] text-support">
            Read-only · no LLM
          </span>
        }
      />

      {graph.nodes.length ? (
        <>
          <GraphExplorer graph={graph} />
          <p className="mt-5 max-w-3xl text-xs leading-5 text-muted">
            {graph.boundary_note}
          </p>
        </>
      ) : (
        <div className="mt-8">
          <EmptyState
            title="No graph records."
            body="Add persisted companies, supply-chain nodes, and their relationships before opening the 3D explorer."
          />
        </div>
      )}
    </div>
  );
}
