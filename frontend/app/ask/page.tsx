import type { Metadata } from "next";

import { AskWorkspace } from "@/components/ask-workspace";
import { fetchProviderCapabilities } from "@/lib/api/workspace";

export const metadata: Metadata = { title: "Ask" };

export default async function AskPage(props: PageProps<"/ask">) {
  const [capabilities, { question }] = await Promise.all([
    fetchProviderCapabilities(),
    props.searchParams,
  ]);

  return (
    <AskWorkspace
      capabilities={capabilities}
      initialQuestion={typeof question === "string" ? question : ""}
    />
  );
}
