"use client";

import { WorkspaceError } from "@/components/workspace-error";

export default function CompaniesError(props: {
  error: Error & { digest?: string };
  unstable_retry: () => void;
}) {
  return <WorkspaceError {...props} label="Companies" />;
}
