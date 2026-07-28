# Resume Bullets

Use only bullets that match the demonstrated repository state.

- Built an evidence-first supply-chain research workbench with Next.js,
  FastAPI, PostgreSQL/pgvector, structured LLM tool output, SQL graph context,
  source-linked citations, and per-assumption evidence tracking.
- Designed provider abstractions for Claude/mock LLMs and Voyage/mock
  embeddings, with explicit user-triggered actions, visible provider modes, and
  Pydantic-validated contracts, idempotent source indexing, and stop-reason
  checks that persist truncated extraction attempts as failed runs.
- Implemented graph-guided RAG that expands exact-matched company context
  through stored supply-chain relationships, retrieves vector chunks, and
  returns citations, missing information, and an inspectable system trace.
- Created versioned extraction evaluation with immutable golden cases,
  per-run actual results, field-level expected-vs-actual drill-down, and honest
  five-case baseline limitations.
- Modeled thesis validation at the evidence layer by mapping traceable signals
  to individual assumptions and deriving support/challenge/mixed/missing states
  at read time without generating an overall investment verdict.
- Shipped typed product workspaces for sources, companies, supply-chain nodes,
  Ask, evaluation, thesis evidence, dashboard summaries, and deterministic
  weekly evidence reports.

## Interview qualification

Describe this as a:

```text
closed-corpus engineering MVP
portfolio integration demo
```

Do not describe it as a validated autonomous investment-research product. The
current corpus is manually selected, Runs 7/8 contain five cases, and the
persisted sample ThesisImpact is a fixture. External source acquisition,
counterevidence search, human review, and prospective real-world validation are
post-Week 8 milestones.
