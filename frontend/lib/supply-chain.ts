import type { RelationType } from "@/lib/api/workspace-contract";

// Which end of a stored link supplies the other: "forward" is from supplies to.
// The same reading as neighbour_kind in the API's company_context.py; every
// other type only says that the two are related.
export function supplyDirection(
  relation: RelationType,
): "forward" | "backward" | null {
  switch (relation) {
    case "supplier_to":
    case "upstream_of":
      return "forward";
    case "customer_of":
    case "downstream_of":
    case "depends_on":
      return "backward";
    default:
      return null;
  }
}

// A company is stored under the name people use for it. Where that name is
// Chinese, the English one goes in front.
export function companyLabel(name: string, nameEn: string | null) {
  return nameEn && /\p{Script=Han}/u.test(name) ? `${nameEn} ${name}` : name;
}

export type Step = { id: number; name: string; signals: number };

// A link between two steps, supplier first when the link says who that is.
export type StepLink = {
  from: number;
  to: number;
  directed: boolean;
  documentId: number | null;
};

export type StepPlace = { column: number; row: number };

// Puts linked steps on a sheet that reads from suppliers on the left to
// customers on the right. Steps that hang together share a block of rows, the
// largest block on top. A step without links has no place.
export function layoutSteps(steps: Step[], links: StepLink[]) {
  const linked = steps
    .map(({ id }) => id)
    .filter((id) => links.some(({ from, to }) => from === id || to === id));
  const supplies = links.filter(({ directed }) => directed);
  const column = new Map(linked.map((id) => [id, 0]));

  // Every customer stands to the right of its suppliers. One round per step is
  // enough, and stops the count if the links ever go in a circle.
  for (let round = 0; round < linked.length; round += 1) {
    for (const { from, to } of supplies) {
      column.set(to, Math.max(column.get(to)!, column.get(from)! + 1));
    }
  }
  for (const id of linked) {
    const customers = supplies.filter(({ from }) => from === id);
    const hasSupplier = supplies.some(({ to }) => to === id);
    if (customers.length && !hasSupplier) {
      // Next to what it supplies, not at the far left.
      column.set(id, Math.min(...customers.map(({ to }) => column.get(to)!)) - 1);
    } else if (!customers.length && !hasSupplier) {
      // Only related to others: beside the first of them.
      const link = links.find(({ from, to }) => from === id || to === id)!;
      column.set(id, column.get(link.from === id ? link.to : link.from)! + 1);
    }
  }

  const blocks: number[][] = [];
  for (const id of linked) {
    if (blocks.some((block) => block.includes(id))) continue;
    const block = [id];
    for (const member of block) {
      for (const { from, to } of links) {
        const other = from === member ? to : to === member ? from : null;
        if (other !== null && !block.includes(other)) block.push(other);
      }
    }
    blocks.push(block);
  }
  blocks.sort((a, b) => b.length - a.length);

  const places = new Map<number, StepPlace>();
  let top = 0;
  for (const block of blocks) {
    const columns = new Map<number, number[]>();
    for (const id of block) {
      const at = column.get(id)!;
      columns.set(at, [...(columns.get(at) ?? []), id]);
    }
    const height = Math.max(...[...columns.values()].map((ids) => ids.length));
    for (const [at, ids] of columns) {
      ids.forEach((id, index) =>
        places.set(id, {
          column: at,
          // Whole rows, so the space between two rows is free in every column.
          row: top + Math.floor((height - ids.length) / 2) + index,
        }),
      );
    }
    top += height;
  }

  return {
    places,
    columns: Math.max(0, ...linked.map((id) => column.get(id)!)) + 1,
    rows: top,
  };
}
