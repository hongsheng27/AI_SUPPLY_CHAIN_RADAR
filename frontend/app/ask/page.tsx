import { AskWorkspace } from "@/components/ask-workspace";
import { WorkspaceHeader } from "@/components/workspace-ui";
import { fetchProviderCapabilities } from "@/lib/api/workspace";

export default async function AskPage() {
  const capabilities = await fetchProviderCapabilities();
  return (
    <div className="mx-auto w-full max-w-[1400px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
      <WorkspaceHeader
        code="ASK"
        eyebrow="Research / Graph-guided RAG"
        title="Ask with evidence"
        description="Retrieve stored chunks through graph context, then return citations, missing information, and a system trace. No page-load provider call."
        meta={
          <span className="semantic-chip semantic-chip--missing">
            Explicit AI action
          </span>
        }
      />
      <AskWorkspace capabilities={capabilities} />
    </div>
  );
}
