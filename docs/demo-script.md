# AI Supply Chain Radar — 3–5 Minute Demo

## Before recording

```bash
.venv/bin/alembic upgrade head
.venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8010
cd frontend
npm run dev -- --port 3001
```

For a no-cost demo, set both providers to mock before starting FastAPI:

```env
LLM_PROVIDER=mock
EMBEDDING_PROVIDER=mock
```

Mock query embeddings are not semantically compatible with chunks previously
indexed by Voyage. If Ask is part of the no-cost demo, prepare chunks with the
same mock embedding provider; otherwise use the real provider path below.

For the verified real-provider path, also set:

```env
LLM_PROVIDER=claude
EMBEDDING_PROVIDER=voyage
ANTHROPIC_MAX_TOKENS=4096
```

Verify `/capabilities` and the badges in Ask/Source detail before pressing a
provider button. Never show API keys on screen.

## 0:00–0:30 — Problem and boundary

Open the dashboard.

Say:

> Supply-chain research often loses the connection between an assertion and its
> original evidence. This workbench connects persisted sources, structured
> signals, SQL graph context, cited answers, evaluation, and per-assumption
> evidence. It deliberately does not make an overall investment verdict.

Point to the tracked-theses block: one square per assumption, coloured by its
evidence state, and what each thesis's latest mapping run changed. Then the row
counts and the evidence-gap count.

## 0:30–1:10 — Source truth and extraction boundary

Open Sources, then `TSMC 2025 Annual Report`.

Show:

- persisted source text;
- linked signals and `evidence_text`;
- ExtractionRun history;
- provider mode beside `Run extraction`;
- search-index status and stored embedding count;
- the confirmation required for a real provider.

Say:

> Page load is read-only. Extraction happens only after an explicit click and
> creates an ExtractionRun. Every persisted signal keeps
> `source_document_id`. Search indexing is a separate explicit action: it
> creates missing chunks and embeds only chunks that do not already have a
> vector.

Do not press extraction or indexing unless the intended provider mode and cost
are verified. Repeating `Index for search` on a fully indexed source should not
call the embedding provider again.

## 1:10–1:45 — Company and SQL graph

Open Companies → TSMC, then CoWoS / Advanced Packaging.

Show:

- direct company-node exposure;
- incoming and outgoing `from_node -> relation_type -> to_node` edges;
- recent signals that link back to Source detail;
- visible warnings for legacy edge enum/source-document debt.

Say:

> This page only renders stored SQL relationships. It does not infer a hidden
> multi-hop path. The warnings make older seed-data limitations visible instead
> of silently normalizing them.

If time allows, open Graph Explorer and rotate, zoom, or drag the persisted
company/node graph. Explain that names and record details come from the same
read-only SQL graph endpoint; 3D positioning does not create new relationships.

## 1:45–2:35 — Ask with citations and trace

Open Ask.

Question:

```text
What evidence suggests TSMC is expanding advanced packaging capacity?
```

Confirm that the displayed provider modes are intended, tick the real-provider
confirmation only if appropriate, and submit.

Show:

- Markdown-rendered answer and confidence;
- citations linked to local Source details;
- missing information;
- detected companies, graph relationships, retrieved sources, and chunk IDs.

Say:

> Why This Answer is a system trace, not chain-of-thought. It shows observable
> retrieval inputs and source links without exposing hidden model reasoning.

Optional real-provider acceptance question, if the manually added 揚博 source
is available:

```text
根據目前資料，揚博訂單能見度到何時？另外今天股價與最新月營收？
```

Expected behavior:

- answer the order-visibility part from retrieved local evidence;
- cite the corresponding SourceDocument / DocumentChunk;
- state that live price and latest monthly revenue are unavailable;
- do not browse the web or invent current facts.

Say:

> This is a closed-corpus RAG boundary. One submission uses one query embedding
> and one retrieval set. Claude can organize a compound answer, but it cannot
> silently add live-web knowledge.

## 2:35–3:20 — Evaluation limitations

Open Evaluation → Run 8.

Show:

- total/pass/partial/fail;
- field-level metrics;
- expected vs actual company, node, and signal type;
- the five-case limitation note.

Say:

> These are five-case end-to-end regression metrics. They include exact entity
> and node resolution limitations, so I do not market them as pure LLM accuracy
> or a statistical benchmark.

## 3:20–4:10 — Per-assumption evidence

Open Thesis evidence → the sample thesis.

Show:

- workflow status `draft`;
- one currently supported assumption;
- assumptions with `missing_evidence`;
- ThesisImpact reason, weight, graph distance, and linked source signal.

Say:

> Evidence state is derived at read time from ThesisImpact rows. Missing evidence
> is not weakening evidence, and draft is workflow state—not an AI judgment.

## 4:10–4:40 — Deterministic report and architecture

Open Weekly reports.

Generate a report only if a persisted demo row is desired. This action uses SQL
and a deterministic template; it does not call an LLM.

Finish on `docs/architecture.md`.

Say:

> The current product is a closed-corpus engineering MVP. The next validation
> milestone is a bounded real-world case with external primary sources,
> counterevidence, source snapshots, run provenance, and human review.

If discussing failure handling, add:

> A Claude extraction is successful only when the provider finishes with
> `stop_reason=tool_use`. Truncated `max_tokens` responses are stored as failed
> runs with usage and error details rather than accepted as partial success.
