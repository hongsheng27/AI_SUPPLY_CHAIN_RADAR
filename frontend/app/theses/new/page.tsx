import type { Metadata } from "next";

import { ThesisNarrativeForm } from "@/components/thesis-narrative-form";
import { PageHead } from "@/components/workspace-ui";
import { fetchProviderCapabilities } from "@/lib/api/workspace";

export const metadata: Metadata = { title: "Start a thesis" };

export default async function NewThesisPage() {
  const capabilities = await fetchProviderCapabilities();

  return (
    <>
      <PageHead title="Start a thesis">
        <p className="text-lg text-muted">
          The model splits it into assumptions that documents can speak for or
          against. It does not say whether the thesis is right.
        </p>
      </PageHead>
      <div className="wrap pb-14">
        <div className="max-w-3xl">
          <ThesisNarrativeForm capabilities={capabilities} />
        </div>
      </div>
    </>
  );
}
