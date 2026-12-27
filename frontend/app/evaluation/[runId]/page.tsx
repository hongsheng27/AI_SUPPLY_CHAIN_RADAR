import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import {
  BackLink,
  formatEnum,
  PageHead,
  sentenceCase,
} from "@/components/workspace-ui";
import { fetchEvaluationRun } from "@/lib/api/workspace";
import type { EvaluationResultStatus } from "@/lib/api/workspace-contract";

export const metadata: Metadata = { title: "Extraction check" };

const RESULT: Record<EvaluationResultStatus, { word: string; tone: string }> = {
  pass: { word: "Right", tone: "text-for" },
  partial: { word: "Partly right", tone: "" },
  fail: { word: "Wrong", tone: "text-against" },
  not_evaluated: { word: "Not checked", tone: "text-muted" },
};

export default async function EvaluationRunPage(
  props: PageProps<"/evaluation/[runId]">,
) {
  const { runId } = await props.params;
  if (!/^[1-9]\d*$/.test(runId)) notFound();
  const run = await fetchEvaluationRun(Number(runId));
  if (!run) notFound();
  const metrics = Object.entries(run.metrics ?? {}).filter(
    (entry): entry is [string, number] => typeof entry[1] === "number",
  );

  return (
    <>
      <PageHead
        above={<BackLink href="/evaluation">Extraction checks</BackLink>}
        title={`${run.passed_cases} of ${run.total_cases} right`}
      >
        <p className="text-lg text-muted">
          {run.model_name} from {run.model_provider}, prompt{" "}
          {run.prompt_version ?? "not recorded"}. {run.partial_cases} partly
          right, {run.failed_cases} wrong.
        </p>
        <p className="notice">{run.limitation_note}</p>
      </PageHead>

      {metrics.length ? (
        <section className="sheet wrap border-y border-ink py-7">
          <h2 className="heading">Field by field</h2>
          <dl className="mt-3 grid gap-x-12 gap-y-3 sm:grid-cols-2 lg:grid-cols-4">
            {metrics.map(([key, value]) => (
              <div key={key}>
                <dt>{sentenceCase(key)}</dt>
                <dd className="text-2xl font-extrabold">
                  {value <= 1 ? `${Math.round(value * 100)}%` : value}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      ) : null}

      <section className="wrap pb-14 pt-8">
        <h2 className="heading mb-4">Example by example</h2>
        {run.results.map((result) => (
          <article
            key={result.id}
            className="grid gap-x-14 gap-y-3 border-t border-line py-5 md:grid-cols-2"
          >
            <div>
              <h3 className={`font-bold ${RESULT[result.result].tone}`}>
                {RESULT[result.result].word}
              </h3>
              <p className="mt-1 line-clamp-4 font-serif text-[1.0625rem]">
                {result.input_text}
              </p>
              {result.source_document_id ? (
                <Link
                  href={`/sources/${result.source_document_id}`}
                  className="link text-[0.9375rem] font-semibold"
                >
                  {result.source_title ?? "The document"}
                </Link>
              ) : null}
            </div>
            <table className="self-start text-left text-[0.9375rem]">
              <thead>
                <tr className="text-muted">
                  <th className="pr-4 font-normal" />
                  <th className="pr-4 font-normal">Label</th>
                  <th className="font-normal">Model</th>
                </tr>
              </thead>
              <tbody>
                {[
                  [
                    "Company",
                    result.expected_company_name,
                    result.actual_company_name,
                  ],
                  ["Step", result.expected_node_name, result.actual_node_name],
                  [
                    "Type",
                    result.expected_signal_type,
                    result.actual_signal_type,
                  ],
                ].map(([label, expected, actual]) => (
                  <tr key={label} className="align-top">
                    <th className="pr-4 font-semibold">{label}</th>
                    <td className="pr-4">{formatEnum(expected ?? "none")}</td>
                    <td>{formatEnum(actual ?? "none")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </article>
        ))}
      </section>
    </>
  );
}
