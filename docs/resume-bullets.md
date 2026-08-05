# Resume Bullets

Use only bullets that match the demonstrated repository state.

## Governing rule (decided 2026-07-28)

Every number on the resume must be true at the moment the resume is sent.
Down-scope numbers to current reality now; upgrade wording only AFTER the
corresponding milestone is verified in the repo. Never write aspirational
numbers to backfill later.

## Current resume project bullets (down-scoped, true today)

These are the three bullets used on the actual resume PDF:

- Built an LLM extraction pipeline (Claude tool use, Pydantic validation)
  converting real industry documents into structured supply-chain signals,
  auto-rejecting any signal whose cited evidence is not a verbatim substring
  of the source.
- Designed a SQL supply-chain knowledge graph that expands single-company
  queries into upstream/downstream context, driving pgvector retrieval and
  cited answers with confidence and missing-evidence reporting.
- Created a versioned evaluation harness (golden cases, versioned prompts and
  runs) scoring extraction outputs against fixed expected answers, enabling
  prompt and model comparison without overwriting past results.

## Upgrade path

| Milestone verified in repo | Resume upgrade |
| --- | --- |
| Week 9 complete (corpus at 30+ real 定錨/財報 docs) | Bullet 1: add "30+ real industry documents"; optionally add the measured grounding rejection rate |
| Week 10 complete (narrative -> assumptions -> evidence UI) | Optional new bullet: narrative decomposition + per-assumption evidence mapping over the real corpus |
| Week 11 / evaluation track (20 cases, citation coverage, Prompt v1 -> v2) | Bullet 3: add "20 golden cases", "citation coverage", and the real accuracy XX% -> YY% numbers |

Do not add "20 golden cases", "citation coverage", or any accuracy-improvement
percentage before the Week 11 evaluation track actually produces them.

## Additional accurate bullets (longer resume variants)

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
- Designed the evidence layer to stop at per-assumption mapping — one model
  judgment per (assumption, signal) pair, display states derived at read time
  with no stored verdict column — deliberately keeping multi-evidence synthesis
  outside the model's scope.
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

The evidence-mapping layer has an additional limit worth stating plainly: its
direction judgments (support / weaken / neutral / unclear) have **no golden
cases** — the evaluation harness covers extraction only. Describe the mechanism
and the design reasoning, never its accuracy. A usable answer when asked:

> I implemented the evidence-mapping layer and ran it end to end, but only at
> small scale, and my evaluation harness currently covers extraction rather than
> the mapping judgments. So I don't claim accuracy for that layer — the next step
> is golden cases for it.
