import Link from "next/link";

import { ThesisNarrativeForm } from "@/components/thesis-narrative-form";
import { WorkspaceHeader } from "@/components/workspace-ui";
import { fetchProviderCapabilities } from "@/lib/api/workspace";

export default async function NewThesisPage() {
  const capabilities = await fetchProviderCapabilities();

  return (
    <div className="mx-auto w-full max-w-5xl px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <Link href="/theses" className="eyebrow hover:text-ink">
        ← Back to theses
      </Link>
      <div className="mt-7">
        <WorkspaceHeader
          code="NEW"
          eyebrow="Validation / New thesis"
          title="Start a thesis"
          description="Paste your own narrative. The model splits it into testable assumptions for you to review; it does not judge whether the thesis is right."
        />
      </div>
      <section className="mt-8 rounded-3xl border border-line bg-panel p-5 sm:p-7 lg:p-9">
        <ThesisNarrativeForm capabilities={capabilities} />
      </section>
    </div>
  );
}
