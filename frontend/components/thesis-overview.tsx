import Link from "next/link";

import { LastJudged } from "@/components/mapping-run-list";
import { PencilBalance } from "@/components/pencil-canvas";
import { plural } from "@/components/workspace-ui";
import { fetchThesis, fetchThesisRuns } from "@/lib/api/workspace";
import type {
  MappingRunSummary,
  ThesisDetailResponse,
  ThesisListItem,
} from "@/lib/api/workspace-contract";
import {
  countSides,
  judgmentQuery,
  sideOf,
  withoutPeriod,
} from "@/lib/judgments";

function Thesis({
  thesis,
  runs,
}: {
  thesis: ThesisDetailResponse;
  runs: MappingRunSummary[];
}) {
  const rows = thesis.assumptions.map((assumption) => ({
    id: assumption.id,
    text: withoutPeriod(assumption.description),
    count: countSides(
      assumption.impacts.map(({ impact }) => ({ side: sideOf(impact) })),
    ),
  }));
  const most = {
    supports: Math.max(0, ...rows.map(({ count }) => count.for)),
    weakens: Math.max(0, ...rows.map(({ count }) => count.against)),
  };
  const judged = thesis.assumptions.some(({ impacts }) => impacts.length);

  return (
    <article>
      <h2 className="max-w-[36ch] text-[1.625rem] font-extrabold leading-tight tracking-[-0.015em]">
        <Link href={`/theses/${thesis.id}`} className="link">
          {withoutPeriod(thesis.title)}
        </Link>
      </h2>
      {judged ? (
        <ul className="mt-4 border-b border-line">
          {rows.map(({ id, text, count }) => (
            <li key={id} className="border-t border-line">
              <Link
                href={`/theses/${thesis.id}${judgmentQuery(id)}`}
                className="block py-3.5 hover:bg-paper"
              >
                <span className="flex flex-wrap items-baseline justify-between gap-x-6">
                  <span className="text-[1.0625rem] font-semibold leading-snug">
                    {text}
                  </span>
                  <span className="text-[0.9375rem] text-muted">
                    <b className="text-against">{count.against} against</b>,{" "}
                    <b className="text-for">{count.for} for</b>
                  </span>
                </span>
                <PencilBalance
                  supports={count.for}
                  weakens={count.against}
                  most={most}
                  seed={id * 10}
                />
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-3 text-[1.0625rem]">
          {plural(rows.length, "assumption")}, none judged yet.
        </p>
      )}
      {judged ? (
        <div className="mt-3 text-[0.9375rem]">
          <LastJudged runs={runs} />
        </div>
      ) : null}
    </article>
  );
}

// Every confirmed thesis with what the documents say for and against each of
// its assumptions. It reads the same records as the thesis page, so the counts
// match that page.
export async function ThesisOverview({ theses }: { theses: ThesisListItem[] }) {
  const loaded = await Promise.all(
    theses.map(async ({ id }) => {
      const [thesis, runs] = await Promise.all([
        fetchThesis(id),
        fetchThesisRuns(id),
      ]);
      return thesis ? [{ thesis, runs: runs.items }] : [];
    }),
  );

  // Those with evidence to show first.
  const judged = ({ thesis }: { thesis: ThesisDetailResponse }) =>
    Number(thesis.assumptions.some(({ impacts }) => impacts.length));

  return (
    <div className="space-y-12">
      {loaded.flat().sort((a, b) => judged(b) - judged(a)).map(({ thesis, runs }) => (
        <Thesis key={thesis.id} thesis={thesis} runs={runs} />
      ))}
    </div>
  );
}
