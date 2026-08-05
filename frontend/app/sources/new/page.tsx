import Link from "next/link";

import { BatchSourceUploadForm } from "@/components/batch-source-upload-form";
import { ManualSourceForm } from "@/components/manual-source-form";
import type { SourceListItem } from "@/lib/api/source-contract";
import { fetchSources } from "@/lib/api/sources";

export default async function NewSourcePage() {
  let existingSources: SourceListItem[] = [];
  let existingSourceCheckAvailable = true;

  try {
    existingSources = (await fetchSources()).items;
  } catch {
    existingSourceCheckAvailable = false;
  }

  return (
    <div className="mx-auto w-full max-w-5xl px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <Link
        href="/sources"
        className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-muted underline-offset-4 transition hover:text-source hover:underline"
      >
        ← Back to source workspace
      </Link>

      <header className="mt-7 border-b border-line pb-8">
        <div className="flex items-center gap-3">
          <span className="grid size-9 place-items-center rounded-xl border border-line bg-panel font-mono text-[10px] font-semibold tracking-[0.1em] text-muted">
            ADD
          </span>
          <p className="eyebrow">Research / Manual ingestion</p>
        </div>

        <h1 className="mt-5 text-4xl font-semibold tracking-[-0.045em] sm:text-5xl">
          Add sources
        </h1>

        <p className="mt-4 max-w-2xl text-base leading-7 text-muted">
          Upload a reviewed batch or paste one source manually before any
          AI-assisted extraction. Each saved record becomes the traceability
          anchor for future signals.
        </p>
      </header>

      <section className="mt-8 rounded-3xl border border-line bg-panel p-5 sm:p-7 lg:p-9">
        <div className="mb-7 border-b border-line pb-6">
          <p className="eyebrow">Batch ingestion</p>
          <h2 className="mt-3 text-2xl font-semibold tracking-[-0.03em]">
            Upload reviewed files
          </h2>
        </div>
        <BatchSourceUploadForm
          existingSources={existingSources}
          existingSourceCheckAvailable={existingSourceCheckAvailable}
        />
      </section>

      <section className="mt-8 rounded-3xl border border-line bg-panel p-5 sm:p-7 lg:p-9">
        <div className="mb-7 border-b border-line pb-6">
          <p className="eyebrow">Manual ingestion</p>
          <h2 className="mt-3 text-2xl font-semibold tracking-[-0.03em]">
            Paste one source
          </h2>
        </div>
        <ManualSourceForm />
      </section>
    </div>
  );
}
