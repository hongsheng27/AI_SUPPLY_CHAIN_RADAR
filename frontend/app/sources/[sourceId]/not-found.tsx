import Link from "next/link";

import { PageHead } from "@/components/workspace-ui";

export default function SourceNotFound() {
  return (
    <PageHead title="There is no such document">
      <p className="text-lg text-muted">
        The address may be wrong, or the document was removed.
      </p>
      <Link href="/sources" className="btn btn-ink mt-2">
        All documents
      </Link>
    </PageHead>
  );
}
