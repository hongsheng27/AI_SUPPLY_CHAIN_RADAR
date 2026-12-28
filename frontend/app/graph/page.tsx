import type { Metadata } from "next";

import { SupplySheet, type SheetCompany } from "@/components/supply-sheet";
import { EmptyState, PageHead } from "@/components/workspace-ui";
import { fetchCompanies, fetchGraph } from "@/lib/api/workspace";
import {
  companyLabel,
  supplyDirection,
  type StepLink,
} from "@/lib/supply-chain";

export const metadata: Metadata = { title: "Graph" };

export default async function GraphPage() {
  const [graph, companies] = await Promise.all([fetchGraph(), fetchCompanies()]);
  const nodeByKey = new Map(graph.nodes.map((node) => [node.id, node]));
  const labelOf = new Map(
    companies.items.map(({ id, name, name_en }) => [id, companyLabel(name, name_en)]),
  );
  const steps = graph.nodes
    .filter(({ entity_type }) => entity_type === "supply_chain_node")
    .map(({ entity_id, label, signal_count }) => ({
      id: entity_id,
      name: label,
      signals: signal_count,
    }));

  const links: StepLink[] = [];
  const companiesOf: Record<number, SheetCompany[]> = {};
  for (const edge of graph.edges) {
    const source = nodeByKey.get(edge.source);
    const target = nodeByKey.get(edge.target);
    if (!source || !target) continue;

    if (edge.edge_type === "node_relation") {
      const direction = supplyDirection(edge.relation_type);
      const [from, to] =
        direction === "backward" ? [target, source] : [source, target];
      links.push({
        from: from.entity_id,
        to: to.entity_id,
        directed: direction !== null,
        documentId: edge.source_document_id,
      });
    } else {
      const [company, step] =
        source.entity_type === "company" ? [source, target] : [target, source];
      (companiesOf[step.entity_id] ??= []).push({
        id: company.entity_id,
        name: labelOf.get(company.entity_id) ?? company.label,
        signals: company.signal_count,
      });
    }
  }
  for (const list of Object.values(companiesOf)) {
    list.sort((a, b) => b.signals - a.signals);
  }

  return (
    <>
      <PageHead title="Who supplies whom">
        <p className="text-lg text-muted">
          Suppliers on the left, customers on the right. Choose a step to see its
          links. A broken line only says that two steps are related.
        </p>
      </PageHead>
      {steps.length ? (
        <SupplySheet steps={steps} links={links} companies={companiesOf} />
      ) : (
        <div className="wrap">
          <EmptyState
            title="The graph is empty"
            body="No supply-chain steps are stored yet."
          />
        </div>
      )}
      <p className="wrap pb-8 text-sm text-muted">
        {graph.stats.unsourced_edge_count} of {graph.edges.length} links,
        including the ones between companies and steps, were entered by hand.
        Their sources are not shown here.
      </p>
    </>
  );
}
