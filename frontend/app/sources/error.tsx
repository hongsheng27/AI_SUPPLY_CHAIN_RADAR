"use client";

import { WorkspaceError } from "@/components/workspace-error";

export default function SourcesError(props: {
  error: Error & { digest?: string };
  unstable_retry: () => void;
}) {
  return <WorkspaceError {...props} label="Documents" />;
}
