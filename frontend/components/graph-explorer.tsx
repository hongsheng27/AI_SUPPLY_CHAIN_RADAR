"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useMemo, useState } from "react";

import { formatEnum } from "@/components/workspace-ui";
import type {
  GraphVisualizationEdge,
  GraphVisualizationNode,
  GraphVisualizationResponse,
} from "@/lib/api/workspace-contract";

const GraphCanvas = dynamic(() => import("@/components/graph-canvas"), {
  ssr: false,
  loading: () => (
    <div
      role="status"
      className="grid h-[70vh] min-h-[520px] place-items-center rounded-[24px] bg-[#101914] text-sm text-white/55"
    >
      Building the 3D scene…
    </div>
  ),
});

type Selection =
  | { kind: "node"; value: GraphVisualizationNode }
  | { kind: "edge"; value: GraphVisualizationEdge }
  | null;

function relationLabel(edge: GraphVisualizationEdge) {
  return formatEnum(edge.relation_type);
}

export function GraphExplorer({
  graph,
}: {
  graph: GraphVisualizationResponse;
}) {
  const [showCompanies, setShowCompanies] = useState(true);
  const [showRelations, setShowRelations] = useState(true);
  const [selection, setSelection] = useState<Selection>(null);
  const [resetSignal, setResetSignal] = useState(0);

  const visibleNodes = useMemo(
    () =>
      graph.nodes.filter(
        (node) =>
          showCompanies || node.entity_type !== "company",
      ),
    [graph.nodes, showCompanies],
  );
  const visibleNodeIds = useMemo(
    () => new Set(visibleNodes.map((node) => node.id)),
    [visibleNodes],
  );
  const visibleEdges = useMemo(
    () =>
      graph.edges.filter(
        (edge) =>
          visibleNodeIds.has(edge.source) &&
          visibleNodeIds.has(edge.target) &&
          (showRelations || edge.edge_type !== "node_relation"),
      ),
    [graph.edges, showRelations, visibleNodeIds],
  );
  const nodeById = useMemo(
    () => new Map(graph.nodes.map((node) => [node.id, node])),
    [graph.nodes],
  );

  const selectNode = (node: GraphVisualizationNode) => {
    setSelection({ kind: "node", value: node });
  };
  const selectEdge = (edge: GraphVisualizationEdge) => {
    setSelection({ kind: "edge", value: edge });
  };

  return (
    <section className="mt-8 grid gap-5 xl:grid-cols-[minmax(0,1fr)_320px]">
      <div className="relative overflow-hidden rounded-[30px] border border-ink/10 bg-[#101914] p-2 shadow-[0_28px_90px_rgba(18,28,23,0.18)]">
        <div className="absolute left-5 right-5 top-5 z-10 flex flex-wrap items-center justify-between gap-3">
          <div className="rounded-full border border-white/10 bg-[#101914]/80 px-4 py-2 font-mono text-[10px] uppercase tracking-[0.14em] text-white/60 backdrop-blur">
            Drag canvas to rotate · scroll to zoom · drag a node
          </div>
          <button
            type="button"
            onClick={() => setResetSignal((value) => value + 1)}
            className="rounded-full border border-white/12 bg-[#101914]/80 px-4 py-2 text-xs font-semibold text-white/75 backdrop-blur transition hover:border-accent/50 hover:text-white"
          >
            Fit graph
          </button>
        </div>

        <GraphCanvas
          nodes={visibleNodes}
          edges={visibleEdges}
          resetSignal={resetSignal}
          onNodeSelect={selectNode}
          onEdgeSelect={selectEdge}
        />

        <div className="absolute bottom-5 left-5 z-10 flex flex-wrap gap-2">
          <button
            type="button"
            aria-pressed={showCompanies}
            onClick={() => setShowCompanies((value) => !value)}
            className={`rounded-full border px-3 py-2 text-xs font-semibold backdrop-blur transition ${
              showCompanies
                ? "border-[#5aa7d8]/45 bg-[#5aa7d8]/15 text-[#8bc8ed]"
                : "border-white/10 bg-[#101914]/80 text-white/40"
            }`}
          >
            <span className="mr-2 inline-block size-2 rounded-full bg-[#5aa7d8]" />
            Companies
          </button>
          <button
            type="button"
            aria-pressed={showRelations}
            onClick={() => setShowRelations((value) => !value)}
            className={`rounded-full border px-3 py-2 text-xs font-semibold backdrop-blur transition ${
              showRelations
                ? "border-[#e3ad58]/45 bg-[#e3ad58]/15 text-[#f2c77e]"
                : "border-white/10 bg-[#101914]/80 text-white/40"
            }`}
          >
            <span className="mr-2 inline-block h-0.5 w-3 bg-[#e3ad58]" />
            Node relations
          </button>
        </div>
      </div>

      <aside className="space-y-4">
        <div className="rounded-3xl border border-line bg-panel p-5">
          <p className="eyebrow">Visible structure</p>
          <dl className="mt-4 grid grid-cols-2 gap-2">
            {[
              ["Nodes", visibleNodes.length],
              ["Edges", visibleEdges.length],
              ["Companies", graph.stats.company_count],
              ["SQL nodes", graph.stats.supply_chain_node_count],
            ].map(([label, value]) => (
              <div
                key={label}
                className="rounded-2xl bg-canvas/70 p-3"
              >
                <dt className="text-[11px] text-muted">{label}</dt>
                <dd className="mt-1 text-xl font-semibold">{value}</dd>
              </div>
            ))}
          </dl>
        </div>

        <div className="min-h-64 rounded-3xl border border-line bg-panel p-5">
          <p className="eyebrow">Inspector</p>
          {selection?.kind === "node" ? (
            <NodeInspector node={selection.value} />
          ) : selection?.kind === "edge" ? (
            <EdgeInspector
              edge={selection.value}
              source={nodeById.get(selection.value.source)}
              target={nodeById.get(selection.value.target)}
            />
          ) : (
            <div className="mt-5">
              <h2 className="text-lg font-semibold">
                Select a node or edge
              </h2>
              <p className="mt-3 text-sm leading-6 text-muted">
                Click a sphere to focus it, or click a line to inspect
                the stored relationship.
              </p>
              <div className="mt-5 space-y-3 border-t border-line pt-5 text-xs text-muted">
                <p>
                  <span className="mr-2 inline-block size-2 rounded-full bg-accent" />
                  Supply-chain node
                </p>
                <p>
                  <span className="mr-2 inline-block size-2 rounded-full bg-[#5aa7d8]" />
                  Company
                </p>
              </div>
            </div>
          )}
        </div>

        {graph.stats.unsourced_edge_count ? (
          <div className="rounded-3xl border border-missing/20 bg-missing/7 p-5">
            <p className="eyebrow">Where the links come from</p>
            <p className="mt-3 text-sm font-semibold">
              {graph.stats.unsourced_edge_count} of {graph.edges.length} links
              have no source document
            </p>
            <p className="mt-2 text-xs leading-5 text-muted">
              They were entered by hand. A link that has a source opens it when
              you select the link.
            </p>
          </div>
        ) : null}
      </aside>
    </section>
  );
}

function NodeInspector({
  node,
}: {
  node: GraphVisualizationNode;
}) {
  const href =
    node.entity_type === "company"
      ? `/companies/${node.entity_id}`
      : `/nodes/${node.entity_id}`;

  return (
    <div className="mt-5">
      <span
        className={
          node.entity_type === "company"
            ? "semantic-chip semantic-chip--source"
            : "semantic-chip semantic-chip--support"
        }
      >
        {formatEnum(node.entity_type)}
      </span>
      <h2 className="mt-4 text-xl font-semibold">{node.label}</h2>
      {node.subtitle ? (
        <p className="mt-1 text-xs text-muted">{node.subtitle}</p>
      ) : null}
      <dl className="mt-5 grid grid-cols-2 gap-2 text-xs">
        <div className="rounded-xl bg-canvas/70 p-3">
          <dt className="text-muted">Connections</dt>
          <dd className="mt-1 font-semibold">{node.connection_count}</dd>
        </div>
        <div className="rounded-xl bg-canvas/70 p-3">
          <dt className="text-muted">Signals</dt>
          <dd className="mt-1 font-semibold">{node.signal_count}</dd>
        </div>
      </dl>
      <Link
        href={href}
        className="mt-5 inline-flex text-xs font-semibold text-source"
      >
        Open record →
      </Link>
    </div>
  );
}

function EdgeInspector({
  edge,
  source,
  target,
}: {
  edge: GraphVisualizationEdge;
  source?: GraphVisualizationNode;
  target?: GraphVisualizationNode;
}) {
  return (
    <div className="mt-5">
      <span className="semantic-chip semantic-chip--missing">
        {relationLabel(edge)}
      </span>
      <h2 className="mt-4 text-lg font-semibold leading-6">
        {source?.label ?? edge.source}
        <span className="mx-2 text-muted">→</span>
        {target?.label ?? edge.target}
      </h2>
      <p className="mt-2 font-mono text-[10px] uppercase tracking-[0.12em] text-muted">
        {formatEnum(edge.edge_type)}
      </p>
      {edge.description ? (
        <p className="mt-4 text-sm leading-6 text-muted">
          {edge.description}
        </p>
      ) : null}
      {edge.schema_warning ? (
        <div className="mt-5 rounded-xl border border-missing/20 bg-missing/7 p-3 text-xs leading-5 text-muted">
          {edge.schema_warning}
        </div>
      ) : null}
      {edge.source_document_id ? (
        <Link
          href={`/sources/${edge.source_document_id}`}
          className="mt-5 inline-flex text-xs font-semibold text-source"
        >
          Open source document →
        </Link>
      ) : null}
    </div>
  );
}
