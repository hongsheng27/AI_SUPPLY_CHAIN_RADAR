import type { Metadata } from "next";

import { BatchSourceUploadForm } from "@/components/batch-source-upload-form";
import { ManualSourceForm } from "@/components/manual-source-form";
import { BackLink, PageHead } from "@/components/workspace-ui";
import type { SourceListItem } from "@/lib/api/source-contract";
import { fetchSources } from "@/lib/api/sources";

export const metadata: Metadata = { title: "Add a document" };

export default async function NewSourcePage() {
  let existingSources: SourceListItem[] = [];
  let existingSourceCheckAvailable = true;

  try {
    existingSources = (await fetchSources()).items;
  } catch {
    existingSourceCheckAvailable = false;
  }

  return (
    <>
      <PageHead
        above={<BackLink href="/sources">Documents</BackLink>}
        title="Add a document"
      >
        <p className="text-lg text-muted">
          Saving calls no model. Reading a document for signals is a step of its
          own, on the document&apos;s page.
        </p>
      </PageHead>

      <section className="wrap">
        <div className="border-t border-ink pb-10 pt-6">
          <h2 className="heading">Paste one</h2>
          <ManualSourceForm />
        </div>
      </section>
      <section className="wrap pb-14">
        <div className="border-t border-ink pt-6">
          <h2 className="heading">Or upload files</h2>
          <BatchSourceUploadForm
            existingSources={existingSources}
            existingSourceCheckAvailable={existingSourceCheckAvailable}
          />
        </div>
      </section>
    </>
  );
}
