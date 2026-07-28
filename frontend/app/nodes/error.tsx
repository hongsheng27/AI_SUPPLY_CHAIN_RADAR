"use client";

import { WorkspaceError } from "@/components/workspace-error";

export default function NodesError(props: {
  error: Error & { digest?: string };
  unstable_retry: () => void;
}) {
  return <WorkspaceError {...props} label="Supply-chain nodes" />;
}
