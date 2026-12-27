import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { LastJudged, MappingRunList } from "@/components/mapping-run-list";
import { ThesisBoard } from "@/components/thesis-board";
import { ThesisConfirmPanel } from "@/components/thesis-confirm-panel";
import { ThesisEvidenceMapping } from "@/components/thesis-evidence-mapping";
import { EmptyState, PageHead, plural } from "@/components/workspace-ui";
import { fetchSource, fetchSources } from "@/lib/api/sources";
import {
  fetchProviderCapabilities,
  fetchThesis,
  fetchThesisRuns,
} from "@/lib/api/workspace";
import type { ThesisDetailResponse } from "@/lib/api/workspace-contract";
import { readAssumption, sideOf, withoutPeriod } from "@/lib/judgments";
import { buildTimeline } from "@/lib/timeline";

// The page and its title both need it; one request serves the two.
const readThesis = cache(async (thesisId: string) => {
  if (!/^[1-9]\d*$/.test(thesisId)) notFound();
  return (await fetchThesis(Number(thesisId))) ?? notFound();
});

export async function generateMetadata(
  props: PageProps<"/theses/[thesisId]">,
): Promise<Metadata> {
  const { thesisId } = await props.params;
  return { title: withoutPeriod((await readThesis(thesisId)).title) };
}

// From the redirect after a decomposition (the API does not store them). Only
// shown as text, and anyone can edit a URL, so it is capped.
function readUnmatched(value: string | string[] | undefined) {
  const names = typeof value === "string" ? [value] : (value ?? []);

  return names
    .map((name) => name.trim().slice(0, 120))
    .filter(Boolean)
    .slice(0, 10);
}

function NodeLink({ thesis }: { thesis: ThesisDetailResponse }) {
  if (thesis.related_node_id === null) return null;
  return (
    <Link
      href={`/nodes/${thesis.related_node_id}`}
      className="link text-[0.9375rem] font-semibold"
    >
      {thesis.related_node_name ?? "Its step in the chain"}
    </Link>
  );
}

function Narrative({ thesis }: { thesis: ThesisDetailResponse }) {
  const narrative = thesis.raw_narrative ?? thesis.description;
  if (!narrative) return null;

  return (
    <details>
      <summary className="link text-[0.9375rem] font-semibold">
        The thesis in full
      </summary>
      <p className="mt-3 max-w-3xl whitespace-pre-line">{narrative}</p>
    </details>
  );
}

// Screen 2 of week-10.md §2.4: the draft's assumptions, read-only, with the
// title and the two buttons below them.
async function DraftReview({
  thesis,
  unmatchedNodeNames,
}: {
  thesis: ThesisDetailResponse;
  unmatchedNodeNames: string[];
}) {
  const capabilities = await fetchProviderCapabilities();
  const count = thesis.assumptions.length;

  return (
    <>
      <PageHead above={<NodeLink thesis={thesis} />} title={withoutPeriod(thesis.title)}>
        <p className="max-w-2xl text-lg text-muted">
          A draft. The model split your text into{" "}
          {count ? plural(count, "assumption") : "assumptions"} that documents
          can speak for or against. Nothing is judged until you confirm.
        </p>
        <Narrative thesis={thesis} />
      </PageHead>

      <section className="wrap grid gap-x-16 gap-y-10 pb-14 lg:grid-cols-[minmax(0,1.4fr)_minmax(20rem,1fr)]">
        <div>
          {unmatchedNodeNames.length ? (
            <p className="notice mb-6">
              The model also named steps that are not in the graph:{" "}
              {unmatchedNodeNames.join(", ")}. Those assumptions were saved
              without one.
            </p>
          ) : null}
          {count ? (
            <ol className="border-b border-line">
              {thesis.assumptions.map((assumption, index) => (
                <li
                  key={assumption.id}
                  className="grid grid-cols-[2rem_minmax(0,1fr)] border-t border-line py-4"
                >
                  <span className="text-lg font-extrabold">{index + 1}</span>
                  <div>
                    <p className="text-lg font-semibold leading-snug">
                      {withoutPeriod(assumption.description)}
                    </p>
                    <p className="mt-1 text-[0.9375rem] text-muted">
                      {assumption.related_node_id ? (
                        <Link
                          href={`/nodes/${assumption.related_node_id}`}
                          className="link"
                        >
                          {assumption.related_node_name ?? "Its step"}
                        </Link>
                      ) : (
                        "No step in the graph"
                      )}
                      , {assumption.importance} importance
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          ) : (
            <EmptyState
              title="No assumptions yet"
              body="The model has not split this draft successfully. Try again with the button beside it."
            />
          )}
        </div>

        {/* Keyed on the assumptions, so a new decomposition remounts the panel
            and its title field shows the title that was just saved. */}
        <ThesisConfirmPanel
          key={thesis.assumptions.map((assumption) => assumption.id).join("-")}
          thesisId={thesis.id}
          title={thesis.title}
          provider={capabilities.llm_provider}
          hasAssumptions={count > 0}
        />
      </section>
    </>
  );
}

// The drawing needs every document's date, and the text of those that have a
// signal for or against the thesis, to show each quote where it stands.
async function readBoard(thesis: ThesisDetailResponse) {
  const quoted = new Set(
    thesis.assumptions.flatMap((assumption) =>
      assumption.impacts
        .filter(({ impact }) => sideOf(impact) !== "neither")
        .map(({ signal }) => signal.source_document_id),
    ),
  );
  const [sources, texts] = await Promise.all([
    fetchSources(),
    Promise.all([...quoted].map(fetchSource)),
  ]);
  const textOf = new Map(
    texts.flatMap((source) => (source ? [[source.id, source.raw_text]] : [])),
  );
  const documents = new Map(
    sources.items.map(({ id, published_at }) => [
      id,
      { published_at, raw_text: textOf.get(id) ?? null },
    ]),
  );

  return {
    assumptions: thesis.assumptions.map((assumption) =>
      readAssumption(assumption, documents),
    ),
    timeline: buildTimeline(sources.items),
  };
}

// A confirmed thesis (week-10.md §2.5, §2.6). The open run, if there is one, is
// read here, so a reloaded page continues it rather than asking the API to open
// a second one.
async function ConfirmedView({ thesis }: { thesis: ThesisDetailResponse }) {
  const [capabilities, runs, board] = await Promise.all([
    fetchProviderCapabilities(),
    fetchThesisRuns(thesis.id),
    readBoard(thesis),
  ]);
  const open = runs.items.find((run) => run.status === "running");

  return (
    <>
      <ThesisEvidenceMapping
        thesisId={thesis.id}
        title={withoutPeriod(thesis.title)}
        above={<NodeLink thesis={thesis} />}
        capabilities={capabilities}
        openRun={
          open
            ? {
                runId: open.id,
                done: open.totals.judged + open.totals.failed,
                total: open.totals.planned,
                failed: open.totals.failed,
              }
            : null
        }
      >
        <LastJudged runs={runs.items} />
        <Narrative thesis={thesis} />
      </ThesisEvidenceMapping>
      <Board thesis={thesis} {...board} />
      <MappingRunList runs={runs.items} />
    </>
  );
}

function Board({
  thesis,
  assumptions,
  timeline,
}: { thesis: ThesisDetailResponse } & Awaited<ReturnType<typeof readBoard>>) {
  return (
    <>
      {assumptions.length ? (
        <ThesisBoard assumptions={assumptions} timeline={timeline} />
      ) : (
        <EmptyState
          title="This thesis has no assumptions"
          body="There is nothing for the documents to speak for or against."
        />
      )}
      <p className="wrap pb-6 pt-1.5 text-sm text-muted">{thesis.boundary_note}</p>
    </>
  );
}

export default async function ThesisDetailPage(
  props: PageProps<"/theses/[thesisId]">,
) {
  const { thesisId } = await props.params;
  const thesis = await readThesis(thesisId);

  if (thesis.status === "draft") {
    const { unmatched } = await props.searchParams;
    return (
      <DraftReview
        thesis={thesis}
        unmatchedNodeNames={readUnmatched(unmatched)}
      />
    );
  }
  if (thesis.status === "confirmed") return <ConfirmedView thesis={thesis} />;

  return (
    <>
      <PageHead above={<NodeLink thesis={thesis} />} title={withoutPeriod(thesis.title)}>
        <p className="text-muted">Archived: no new signals are judged.</p>
        <Narrative thesis={thesis} />
      </PageHead>
      <Board thesis={thesis} {...await readBoard(thesis)} />
    </>
  );
}
