// An answer as the Ask page shows it: the model's marks turned into numbers,
// and each number with the words it stands for, looked up in the document.

import type { ConfidenceLevel } from "@/lib/api/source-contract";
import type {
  AskActionResponse,
  CompanyListItem,
  GraphContextItem,
  RelationType,
} from "@/lib/api/workspace-contract";
import { findQuote, type QuoteContext } from "@/lib/quotes";
import { companyLabel, supplyDirection } from "@/lib/supply-chain";

export type AnswerSource = {
  number: number;
  documentId: number;
  title: string;
  published_at: string | null;
  // Context is null when the document does not have the words as quoted.
  passages: { text: string; context: QuoteContext | null }[];
  // The first of these numbers in the text, or null when it has none.
  firstMark: number | null;
};

export type ChainPlace = { name: string; href: string | null };
export type ChainRow = {
  company: ChainPlace;
  step: ChainPlace;
  supplies: ChainPlace | null;
};

export type AskAnswer = {
  question: string;
  // Markdown. A citation is a link to "#source-<number>-<its place in the text>".
  text: string;
  sources: AnswerSource[];
  missing: string[];
  confidence: ConfidenceLevel;
  seconds: number;
  chain: ChainRow[];
  facts: {
    models: string;
    companies: string[];
    links: string[];
    passages: string[];
  };
};

// "[S1]", "[S1, S3]", and "[S3-1]" when the model numbered its excerpts.
const MARK = /\s*\[(S\d+(?:-[\w-]+)?(?:\s*[,;]\s*S\d+(?:-[\w-]+)?)*)\]/g;

export type SourceText = {
  published_at: string | null;
  raw_text: string | null;
};

export function readAnswer(
  { provider_mode, result }: AskActionResponse,
  documents: Map<number, SourceText>,
  places: { companies: CompanyListItem[]; steps: { id: number; name: string }[] },
  seconds: number,
): AskAnswer {
  // Sources are numbered in the order the text first names them, then those the
  // model quoted without naming.
  const sources = new Map<number, AnswerSource>();
  const chunkById = new Map(
    result.retrieved_chunks.map((chunk) => [chunk.chunk_id, chunk]),
  );

  const numberOf = (chunkId: number, mark: number | null) => {
    const known = sources.get(chunkId);
    if (known) return known.number;

    const quoted = result.citations.filter(({ chunk_id }) => chunk_id === chunkId);
    const documentId =
      chunkById.get(chunkId)?.source_document_id ?? quoted[0].source_document_id;
    const document = documents.get(documentId);
    const excerpts = [...new Set(quoted.map(({ excerpt }) => excerpt))];

    sources.set(chunkId, {
      number: sources.size + 1,
      documentId,
      title: chunkById.get(chunkId)?.title ?? quoted[0].title,
      published_at: document?.published_at ?? null,
      passages: excerpts.map((text) => ({
        text,
        context: findQuote(document?.raw_text ?? null, text),
      })),
      firstMark: mark,
    });
    return sources.size;
  };

  let marks = 0;
  const text = result.answer.replace(MARK, (whole, list: string) => {
    const chunks = list
      .split(/[,;]/)
      .map((id) => Number(/\d+/.exec(id)?.[0]))
      .map((place) => result.retrieved_chunks[place - 1]?.chunk_id);
    // A mark that names no passage stays as the model wrote it.
    if (chunks.some((id) => id === undefined)) return whole;

    return [...new Set(chunks)]
      .map((id) => {
        const mark = marks;
        marks += 1;
        const number = numberOf(id, mark);
        return `[${number}](#source-${number}-${mark})`;
      })
      .join("");
  });
  for (const { chunk_id } of result.citations) numberOf(chunk_id, null);

  return {
    question: result.question,
    text,
    sources: [...sources.values()],
    missing: result.missing_information,
    confidence: result.confidence,
    seconds,
    chain: readChain(result.graph_context_used, places),
    facts: {
      models: provider_mode,
      companies: result.why_this_answer.detected_companies,
      links: result.graph_context_used
        .map(({ relationship }) => relationship)
        .filter((line) => LINK.test(line)),
      passages: result.retrieved_chunks.map(({ title }) => title),
    },
  };
}

// How the API writes a stored link: "ABF Substrate -> CoWoS [supplier_to]".
const LINK = /^(.+) -> (.+) \[(\w+)\]$/;

// Where each recognised company works, and what that step supplies.
function readChain(
  context: GraphContextItem[],
  places: { companies: CompanyListItem[]; steps: { id: number; name: string }[] },
): ChainRow[] {
  const step = (name: string): ChainPlace => {
    const id = places.steps.find((item) => item.name === name)?.id;
    return { name, href: id ? `/nodes/${id}` : null };
  };
  const company = (name: string): ChainPlace => {
    const found = places.companies.find(
      (item) => item.name_en === name || item.name === name,
    );
    return found
      ? {
          name: companyLabel(found.name, found.name_en),
          href: `/companies/${found.id}`,
        }
      : { name, href: null };
  };

  const links = context.flatMap(({ kind, relationship }) => {
    const [, from, to, type] = LINK.exec(relationship) ?? [];
    return from ? [{ kind, from, to, type: type as RelationType }] : [];
  });
  const customersOf = (name: string) =>
    links.flatMap(({ kind, from, to, type }) => {
      if (kind === "exposed_node") return [];
      const direction = supplyDirection(type);
      if (direction === "forward" && from === name) return [to];
      if (direction === "backward" && to === name) return [from];
      return [];
    });

  const rows = links
    .filter(({ kind }) => kind === "exposed_node")
    .map(({ from, to }): ChainRow => {
      const [customer] = customersOf(to);
      return {
        company: company(from),
        step: step(to),
        supplies: customer ? step(customer) : null,
      };
    });
  // A step that leads on says more than one that does not.
  return rows
    .sort((a, b) => Number(b.supplies !== null) - Number(a.supplies !== null))
    .slice(0, 2);
}
