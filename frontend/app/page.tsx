import Link from "next/link";

import { AskForm } from "@/components/ask-form";
import { PencilUnderline } from "@/components/pencil-canvas";
import { ThesisOverview } from "@/components/thesis-overview";
import { plural } from "@/components/workspace-ui";
import { fetchSources } from "@/lib/api/sources";
import { fetchTheses } from "@/lib/api/workspace";
import { withoutPeriod } from "@/lib/judgments";
import { formatDate } from "@/lib/timeline";

const LATEST = 5;

export default async function Home() {
  const [theses, sources] = await Promise.all([fetchTheses(), fetchSources()]);
  const confirmed = theses.items.filter(({ status }) => status === "confirmed");
  const drafts = theses.items.filter(({ status }) => status === "draft");
  // Documents without a date come last, not first.
  const latest = [...sources.items]
    .sort((a, b) =>
      (b.published_at ?? "").localeCompare(a.published_at ?? "") || b.id - a.id,
    )
    .slice(0, LATEST);

  return (
    <>
      <section className="sheet wrap flex flex-wrap items-end gap-x-16 gap-y-7 border-b border-ink pb-11 pt-10">
        <h1 className="flex-[1_1_22rem] max-w-[17ch] text-[clamp(2.1rem,4.4vw,3.5rem)] font-extrabold leading-[1.08] tracking-[-0.025em]">
          Which documents <mark>back the story</mark>, and{" "}
          <span className="relative inline-block">
            which don’t?
            <PencilUnderline />
          </span>
        </h1>
        <div className="flex-[1_1_24rem]">
          <AskForm
            label={`Ask the ${plural(sources.total, "document")}`}
            placeholder="What role does Unimicron play in ABF substrates?"
          />
        </div>
      </section>

      <div className="wrap grid gap-x-16 gap-y-12 pb-16 pt-10 lg:grid-cols-[minmax(0,1fr)_19rem]">
        {confirmed.length ? (
          <ThesisOverview theses={confirmed} />
        ) : (
          <div>
            <h2 className="heading">No thesis yet</h2>
            <p className="mt-2 max-w-xl text-muted">
              Write down what you expect to happen in the supply chain. The
              documents are then read for and against each part of it.
            </p>
          </div>
        )}

        <aside className="space-y-10">
          <section>
            {drafts.length ? (
              <>
                <h2 className="heading">Drafts to confirm</h2>
                <ul className="mb-4 mt-3 space-y-2.5">
                  {drafts.map(({ id, title }) => (
                    <li key={id} className="leading-snug">
                      <Link href={`/theses/${id}`} className="link">
                        {withoutPeriod(title)}
                      </Link>
                    </li>
                  ))}
                </ul>
              </>
            ) : null}
            <Link href="/theses/new" className="btn">
              Start a thesis
            </Link>
          </section>

          <section>
            <h2 className="heading">Latest documents</h2>
            <ul className="mb-4 mt-3 border-b border-line">
              {latest.map((source) => (
                <li key={source.id} className="border-t border-line">
                  <Link
                    href={`/sources/${source.id}`}
                    className="block py-3 hover:bg-paper"
                  >
                    <span className="block font-semibold leading-snug">
                      {source.title}
                    </span>
                    <span className="text-sm text-muted">
                      {formatDate(source.published_at)},{" "}
                      {plural(source.signal_count, "signal")}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
            <Link href="/sources/new" className="btn">
              Add a document
            </Link>
          </section>
        </aside>
      </div>
    </>
  );
}
