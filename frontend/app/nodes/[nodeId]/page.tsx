import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { SignalRow } from "@/components/signal-entry";
import { BackLink, PageHead, plural } from "@/components/workspace-ui";
import { fetchCompanies, fetchNode } from "@/lib/api/workspace";
import type { NodeRelation } from "@/lib/api/workspace-contract";
import { companyLabel, supplyDirection } from "@/lib/supply-chain";

// The page and its title both need it; one request serves the two.
const readNode = cache(async (nodeId: string) => {
  if (!/^[1-9]\d*$/.test(nodeId)) notFound();
  return (await fetchNode(Number(nodeId))) ?? notFound();
});

export async function generateMetadata(
  props: PageProps<"/nodes/[nodeId]">,
): Promise<Metadata> {
  const { nodeId } = await props.params;
  return { title: (await readNode(nodeId)).name };
}

// The step at the other end of a link, and what it is to this one.
function readRelation(relation: NodeRelation, nodeId: number) {
  const outgoing = relation.from_node_id === nodeId;
  const direction = supplyDirection(relation.relation_type);

  return {
    id: relation.id,
    other: outgoing
      ? { id: relation.to_node_id, name: relation.to_node_name }
      : { id: relation.from_node_id, name: relation.from_node_name },
    role:
      direction === null
        ? "Related to"
        : outgoing === (direction === "forward")
          ? "Supplies"
          : "Supplied by",
  };
}

export default async function NodeDetailPage(
  props: PageProps<"/nodes/[nodeId]">,
) {
  const { nodeId } = await props.params;
  const [node, companies] = await Promise.all([
    readNode(nodeId),
    fetchCompanies(),
  ]);
  const labelOf = new Map(
    companies.items.map(({ id, name, name_en }) => [id, companyLabel(name, name_en)]),
  );
  const relations = [...node.incoming_relations, ...node.outgoing_relations].map(
    (relation) => readRelation(relation, node.id),
  );
  const groups = ["Supplied by", "Supplies", "Related to"]
    .map((role) => ({
      role,
      steps: relations.filter((relation) => relation.role === role),
    }))
    .filter(({ steps }) => steps.length);

  return (
    <>
      <PageHead
        above={<BackLink href={`/graph?step=${node.id}`}>On the graph</BackLink>}
        title={node.name}
      >
        {node.description ? (
          <p className="max-w-2xl text-lg text-muted">{node.description}</p>
        ) : null}
      </PageHead>

      <section className="sheet wrap grid gap-x-16 gap-y-7 border-y border-ink py-7 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)]">
        <div className="space-y-4">
          {groups.map(({ role, steps }) => (
            <div key={role}>
              <h2 className="font-bold">{role}</h2>
              <ul>
                {steps.map(({ id, other }) => (
                  <li key={id}>
                    <Link href={`/nodes/${other.id}`} className="link text-lg">
                      {other.name}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
          {groups.length ? null : <p>No link to another step is stored.</p>}
        </div>
        <div>
          <h2 className="font-bold">
            {node.related_companies.length
              ? "Companies that work here"
              : "No company is placed here"}
          </h2>
          <ul className="mt-1 gap-x-8 sm:columns-2">
            {node.related_companies.map((company) => (
              <li key={company.company_id} className="break-inside-avoid py-0.5">
                <Link href={`/companies/${company.company_id}`} className="link">
                  {labelOf.get(company.company_id) ?? company.company_name}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="wrap pb-14 pt-8">
        <h2 className="heading mb-4">
          {node.recent_signals.length
            ? `What the documents say: the latest ${plural(node.recent_signals.length, "signal")}`
            : "No document says anything about it yet"}
        </h2>
        {node.recent_signals.map((signal) => {
          const company =
            labelOf.get(signal.company_id ?? 0) ?? signal.company_name;
          return (
            <SignalRow
              key={signal.id}
              signal={signal}
              about={
                company
                  ? {
                      what: "Company",
                      path: "/companies",
                      named: { id: signal.company_id, name: company },
                    }
                  : null
              }
            />
          );
        })}
      </section>
    </>
  );
}
