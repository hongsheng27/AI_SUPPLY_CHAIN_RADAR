"use client";

import { WorkspaceError } from "@/components/workspace-error";

export default function DashboardError(props: {
  error: Error & { digest?: string };
  unstable_retry: () => void;
}) {
  return <WorkspaceError {...props} label="Dashboard" />;
}
