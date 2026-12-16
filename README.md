# AI Supply Chain Radar

AI Supply Chain Radar is a source-grounded AI system that turns a user's rough
AI-infrastructure investment narrative into a set of explicit, testable assumptions,
then tracks whether real supply-chain documents support or weaken each one.

It surfaces per-assumption evidence and gaps. It deliberately does NOT issue an
overall verdict on whether the thesis is "true", and it is not a buy/sell tool —
the conclusion stays with the user, who reads the evidence.

The project is built as a resume-ready AI application, one small vertical slice at a time.

## Current Status

**The project is paused at the Week 9 baseline (2026-08-05).** Week 10 (the
thesis UI loop: paste a narrative -> AI decomposition -> user confirmation ->
batch evidence mapping) is **not implemented**. The thesis layer remains at the
Week 7 level: hand-written seed rows plus a single-pair mapping script, with one
persisted `ThesisImpact` produced by a mock fixture. Its direction judgments have
no golden cases, so no accuracy is claimed for that layer.

Week 10's design was settled in a 2026-08-05 review and revised on 2026-12-08
(v2). The revision adds a run ledger and per-call trace, a measurement stage that
checks candidate recall against an exhaustive oracle and the judge against a
human sample, and a bounded evidence-search agent. The agent can only nominate
candidates. Since 2026-12-14 it is built whatever the measurement shows; the
measurement still reports, against a threshold set before it runs, how much
evidence fixed retrieval misses, so the agent's gain has a reference. All of
it is recorded, with reasoning, in `docs/learning/week-10.md`; the
candidate-generation architecture argument is in `docs/future-iterations.md`
§14. Anyone resuming the project can implement from those two documents without
re-deriving the decisions.

Week 9 real-corpus batch ingestion is complete. The product now supports
reviewed multi-file upload, shared source selection, isolated per-source Claude
extraction, isolated per-source Voyage indexing with live progress, idempotent
re-runs, canonical graph reconciliation, and Chinese RAG answers linked back to
persisted source detail. Week 8 non-AI integration and portfolio packaging
remain complete underneath this workflow.

The user-triggered local Week 9 acceptance run on 2026-08-05 verified 20 real
sources, a latest successful `ClaudeProvider` run for all 20, 333 persisted
signals, and 156 / 156 chunks with embeddings. Re-selecting all sources for
indexing returned 0 succeeded, 0 failed, and 20 skipped without another Voyage
charge. A Chinese comparison question returned a citation linked to Source #9.

Subsequent Chinese Ask checks confirmed that closed-corpus fallback and
citations work, while also exposing retrieval and answer-scope debt documented
in `docs/future-iterations.md` §13.4 and §13.6. A recommendation-intent red-team
question showed that despite a prompt prohibition and a disclaimer, Claude still
summarized favorable industry directions — that is, a prohibition stated only in
a prompt cannot be presented as an enforced guarantee. The product's response
(2026-08-05) was to withdraw the enforcement promise rather than build a gate;
see the positioning note under Current Limitations and
`docs/future-iterations.md` §13.7.

The first post-Week 8 feature is an interactive 3D Graph Explorer at `/graph`.
It visualizes persisted company exposures and supply-chain node relationships
with mouse rotation, zoom, node dragging, filters, and a record inspector. Its
page load is read-only and does not call an AI provider.

The core pipeline remains the Week 2–7 implementation: extraction persistence,
a SQL-based supply-chain graph, multi-source and multi-signal extraction,
pgvector retrieval, graph-guided RAG with citations, versioned extraction
evaluation, and per-assumption thesis evidence tracking.

This is a **closed-corpus engineering MVP / portfolio integration demo**, not a
validated autonomous research product.

Week 2 persistence:

```text
real source excerpt + source metadata
-> Claude or mock tool use
-> Pydantic validation
-> evidence_text grounding
-> SourceDocument row
-> ExtractedSignal row linked by source_document_id
```

Week 3 graph:

```text
MVP companies
-> supply-chain nodes
-> company-node exposure rows
-> upstream/downstream node relationships
-> query script for company graph context
```

Week 4 extraction runner:

```text
case folder
-> one SourceDocument per file
-> one ExtractionRun per SourceDocument
-> multi-signal Pydantic validation
-> evidence_text grounding
-> same-run dedupe
-> exact company/node graph mapping
-> grounded ExtractedSignal rows
```

Week 5 retrieval layer:

```text
SourceDocument.raw_text
-> DocumentChunk rows
-> Voyage document embeddings
-> PostgreSQL document_chunks.embedding vector(1024)
-> pgvector HNSW cosine index
-> query embedding
-> pgvector top-k chunk retrieval with source metadata
```

Week 6 graph-guided Ask backend:

```text
user question
-> exact-match company detection
-> supply-chain graph expansion
-> graph-guided pgvector retrieval
-> cited RAG context
-> Claude or mock structured answer
-> Pydantic validation
-> AskResponse with citations, confidence, missing information, and trace
```

Week 7 evaluation and thesis validation:

```text
five manually labeled golden cases
-> PromptVersion v1
-> versioned EvaluationRun and EvaluationResult rows
-> exact-match extraction metrics
-> hand-written InvestmentThesis and ThesisAssumption rows
-> one ExtractedSignal mapped to one assumption
-> Pydantic-validated ThesisImpact
-> application-calculated graph_distance
-> read-time per-assumption evidence state
-> missing-evidence report
```

Week 9 real-corpus batch pipeline:

```text
reviewed local full-text corpus (git-ignored)
-> multi-file SourceDocument upload with per-file metadata review
-> selected-source Claude extraction with per-file results
-> selected-source Voyage indexing with real N / total progress
-> idempotent skip for completed provider work
-> deterministic company/node graph backfill and unmapped-entity audit
-> graph-guided Chinese Ask with clickable source citations
```

Runs 7 and 8 are the current exact-match evaluation baseline. Further entity
resolution, Prompt v2, and model comparison are intentionally deferred until
after Week 8.

Tracked source fixtures contain only attributed metadata and short excerpts.
The real Week 9 full-text corpus remains local under the git-ignored
`backend/app/data/corpus/` directory.

Schema note: the authoritative data model uses UUID primary keys. The current
learning codebase still uses integer primary keys for continuity with Weeks 2-4.
PostgreSQL + pgvector is now the official runtime database path; SQLite was only
used for the earlier learning path. Alembic now manages the current PostgreSQL
schema; migration from integer IDs to UUIDs remains future hardening.

## Run The Local Slices

Install dependencies in the project virtual environment. The runtime database is
configured through `.env`:

```env
DATABASE_URL=postgresql+psycopg://ai_radar:ai_radar@localhost:5432/ai_radar
ANTHROPIC_API_KEY=...
VOYAGE_API_KEY=...
LLM_PROVIDER=mock
EMBEDDING_PROVIDER=mock
ANTHROPIC_MAX_TOKENS=16384
```

Start PostgreSQL + pgvector with Docker:

```bash
docker run \
  --name ai-radar-postgres \
  -e POSTGRES_USER=ai_radar \
  -e POSTGRES_PASSWORD=ai_radar \
  -e POSTGRES_DB=ai_radar \
  -p 5432:5432 \
  -v ai_radar_pgdata:/var/lib/postgresql/data \
  -d pgvector/pgvector:pg16
```

Enable pgvector once per database:

```bash
docker exec ai-radar-postgres psql -U ai_radar -d ai_radar -c \
  "CREATE EXTENSION IF NOT EXISTS vector;"
```

Apply the versioned database migrations:

```bash
.venv/bin/alembic upgrade head
```

Start the Week 8 API and frontend:

```bash
.venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8010
```

```bash
cd frontend
npm install
npm run dev -- --port 3001
```

Open `http://127.0.0.1:3001`. Before pressing Ask, extraction, or search
indexing, inspect
`GET http://127.0.0.1:8010/capabilities` or the provider mode displayed beside
the button. The explicitly labeled Ask, extraction, and `Index for search`
buttons are the provider triggers. Ask and extraction can call the configured
LLM; indexing calls the configured embedding provider. Page load, navigation,
filtering, evaluation, thesis views, and dashboard refreshes call neither
provider. The `/graph` route is also read-only: it loads the persisted SQL graph
from `GET http://127.0.0.1:8010/graph`.

Source indexing is an explicit, idempotent action:

```text
POST /sources/{source_id}/index
-> create missing DocumentChunk rows
-> embed only chunks without an embedding
-> store vector(1024) values in pgvector
-> derive not_indexed / partial / indexed status at read time
```

The route requires `X-Confirm-Provider-Action: true`. Reopening a Source detail
page only reads counts; it does not call Voyage.

The old Week 1-2 one-signal extraction scripts have been removed because Week 4
replaces them with a multi-source / multi-signal runner.

To run the current mock extraction pipeline:

```bash
LLM_PROVIDER=mock .venv/bin/python -m backend.scripts.extract_case_folder backend/app/data/sources
```

To chunk source documents:

```bash
.venv/bin/python -m backend.scripts.chunk_source_documents
```

To generate Voyage embeddings:

```bash
.venv/bin/python -m backend.scripts.embed_document_chunks --provider voyage --force
```

The Postgres `document_chunks.embedding` column is `vector(1024)`. The HNSW
cosine index can be created with:

```bash
docker exec ai-radar-postgres psql -U ai_radar -d ai_radar -c \
  "CREATE INDEX IF NOT EXISTS document_chunks_embedding_hnsw_idx ON document_chunks USING hnsw (embedding vector_cosine_ops);"
```

To run pgvector retrieval:

```bash
.venv/bin/python -m backend.scripts.search_document_chunks \
  "TSMC advanced packaging capacity" \
  --provider voyage \
  --backend pgvector \
  --top-k 3
```

To run graph-guided Ask with citations:

```bash
LLM_PROVIDER=mock .venv/bin/python -m backend.scripts.ask_question \
  "What evidence suggests TSMC is expanding advanced packaging capacity?" \
  --embedding-provider voyage \
  --top-k 3
```

To smoke test the same Ask flow with Claude:

```bash
LLM_PROVIDER=claude .venv/bin/python -m backend.scripts.ask_question \
  "What evidence suggests TSMC is expanding advanced packaging capacity?" \
  --embedding-provider voyage \
  --top-k 3
```

To verify failed-run tracking:

```bash
.venv/bin/python -m backend.scripts.extract_case_folder --force-invalid-output backend/app/data/sources
```

The failure-path command is expected to raise a validation error while leaving a
failed `ExtractionRun` row with `error_message`.

To inspect stored signals and their source documents:

```bash
docker exec ai-radar-postgres psql -U ai_radar -d ai_radar -c "
SELECT
  extracted_signals.id,
  extracted_signals.source_document_id,
  extracted_signals.extraction_run_id,
  extracted_signals.company_id,
  extracted_signals.node_id,
  source_documents.title,
  extracted_signals.company,
  extracted_signals.signal_type
FROM extracted_signals
JOIN source_documents
  ON extracted_signals.source_document_id = source_documents.id;
"
```

To seed or synchronize the human-maintained canonical supply-chain graph:

```bash
.venv/bin/python -m backend.scripts.seed_supply_chain_graph
```

This is the only graph-seed entrypoint. It synchronizes the reviewed companies,
nodes, exposures, and node relations without reading `ExtractedSignal` or
requiring local corpus text. Re-running it is idempotent. Week 9 representative
sources and the deferred database-evidence decision are recorded in
`docs/week-09-graph-evidence-notes.md`.

Canonical graph changes do not automatically rewrite foreign keys on previously
persisted `ExtractedSignal` rows. After adding or correcting reviewed companies
or nodes, preview the deterministic reconciliation:

```bash
.venv/bin/python -m backend.scripts.backfill_signal_graph_mapping
```

The default is a read-only dry run. It inspects only the latest successful run
per `SourceDocument` for `ClaudeProvider`, fills only currently null
`company_id` / `node_id` values by unambiguous exact `name`, `name_en`, ticker,
or node-name matches, and reports what would remain unresolved. It does not call
Claude or Voyage and does not alter the persisted AI text fields.

After reviewing the counts, apply the same deterministic changes explicitly:

```bash
.venv/bin/python -m backend.scripts.backfill_signal_graph_mapping --apply
```

Use `--provider <ProviderClassName>` when reconciling another production
provider. This is an event-triggered maintenance command for canonical graph or
resolver changes, legacy imports, and approved alias migrations. Do not run it
automatically after every upload, and do not use it as a fuzzy-matching shortcut.
Repeated `--apply` runs are idempotent.

After reconciliation, regenerate the read-only unmapped-entity audit:

```bash
.venv/bin/python -m backend.scripts.report_unmapped_graph_entities
```

The current operational report is written to
`outputs/graph/unmapped-entities.md`. It contains local corpus evidence previews,
is intentionally git-ignored, and may be overwritten after each canonical graph
or resolver change. Use `--output <path>` for a separate provider-specific or
historical snapshot. One-time human review artifacts belong under
`outputs/reviews/<iteration>/`, not in tracked product documentation.

```bash
.venv/bin/python -m backend.scripts.query_company_graph_context TSMC
```

To seed and run the Week 7 thesis-validation slice with the deterministic mock
provider:

```bash
.venv/bin/python -m backend.scripts.seed_sample_thesis
LLM_PROVIDER=mock .venv/bin/python -m backend.scripts.map_thesis_impacts
.venv/bin/python -m backend.scripts.report_thesis_evidence
```

The mapping script performs an application-level duplicate check for the
selected thesis, assumption, and signal before calling the provider. This is
not a database uniqueness constraint and does not protect against concurrent
writers. The report derives per-assumption evidence states at read time and
does not call an LLM or write a verdict back to the database.

## Key Files

```text
AI_SUPPLY_CHAIN_RADAR_PROJECT_PLAN .md
AI_SUPPLY_CHAIN_RADAR_DATA_MODEL_V0_3.md
docs/ai-pipeline.md
docs/data-sources.md
docs/development.md
docs/evaluation.md
docs/future-iterations.md
docs/rag-design.md
docs/architecture.md
docs/demo-script.md
docs/frontend-ui-regeneration-prompt.md
docs/resume-bullets.md
docs/learning/README.md
docs/learning/week-01.md
docs/learning/week-02.md
docs/learning/week-03.md
docs/learning/week-04.md
docs/learning/week-05.md
docs/learning/week-06.md
docs/learning/week-07.md
docs/learning/week-08.md
docs/learning/week-09.md
docs/learning/week-10.md
backend/app/core/database.py
backend/app/models/company.py
backend/app/models/company_node_exposure.py
backend/app/models/document_chunk.py
backend/app/models/evaluation.py
backend/app/models/extraction_run.py
backend/app/models/source_document.py
backend/app/models/extracted_signal.py
backend/app/models/supply_chain_node.py
backend/app/models/supply_chain_node_relation.py
backend/app/models/thesis.py
backend/app/models/weekly_report.py
backend/app/rag/chunking.py
backend/app/rag/context_builder.py
backend/app/rag/embeddings.py
backend/app/rag/retrieval.py
backend/app/schemas/ask.py
backend/app/schemas/evaluation.py
backend/app/schemas/extracted_signal.py
backend/app/schemas/thesis.py
backend/app/ai/prompts/answer_with_citations.py
backend/app/ai/prompts/map_thesis_impact.py
backend/app/services/extraction_service.py
backend/app/services/grounding.py
backend/app/services/dedupe.py
backend/app/services/graph_mapping.py
backend/app/services/ask_service.py
backend/app/services/evaluation_service.py
backend/app/services/thesis_service.py
backend/app/main.py
backend/app/api/
frontend/
backend/scripts/create_tables.py
backend/scripts/insert_one_source_document.py
backend/scripts/extract_case_folder.py
backend/scripts/chunk_source_documents.py
backend/scripts/embed_document_chunks.py
backend/scripts/search_document_chunks.py
backend/scripts/ask_question.py
backend/scripts/seed_supply_chain_graph.py
backend/scripts/query_company_graph_context.py
backend/scripts/seed_evaluation_cases.py
backend/scripts/run_evaluation.py
backend/scripts/seed_sample_thesis.py
backend/scripts/map_thesis_impacts.py
backend/scripts/report_thesis_evidence.py
```

## Architecture Snapshot

```text
backend/app/schemas/
  Pydantic request/response, extraction, evaluation, and thesis schemas

backend/app/ai/prompts/
  LLM prompts and Claude tool schemas

backend/app/ai/providers/
  LLM provider interface, Claude provider, mock provider, provider factory

backend/app/services/
  Application logic that composes prompts, providers, and validation

backend/app/models/
  SQLAlchemy models for sources, signals, graph data, evaluation runs, and thesis evidence

backend/app/rag/
  Chunking, embedding providers, retrieval logic, and RAG context formatting

backend/app/data/sources/
  Prepared real source excerpts and metadata fixtures

backend/scripts/
  Development scripts for running small pipeline slices
```

## Current Limitations

The Week 6 Ask MVP intentionally uses exact-match single-company detection. It
matches `Company.name`, `Company.name_en`, or `Company.ticker`, then expands
graph context for the first detected company only.

Future hardening:

```text
support multi-company / multi-entity questions
use CompanyAlias-backed matching
dedupe merged graph context
handle comparison-style answers
compare question-only retrieval vs graph-guided retrieval, then add merge/rerank if graph context dilutes direct evidence
align seeded graph relation_type / exposure_type values with the authoritative enum
replace integer learning IDs with the authoritative UUID design
add source-backed bounded multi-hop graph traversal after node resolution
```

Positioning (revised 2026-08-05): this is an investment research tool. It reads
real source documents and reports what they say, including a source's own
outlook, attributed to that source. It deliberately does not add its own
judgment layer on top — no AI-generated overall verdict on whether a thesis
holds, and no system-authored recommendation or ranking presented as the
product's own view. That boundary is structural rather than a disclaimer: the
schema has no verdict column, display states are derived at read time, and each
`ThesisImpact` row is one model judgment over exactly one (assumption, signal)
pair. Output is not investment advice.

Earlier versions of this README promised application-level detection and refusal
of recommendation intent, and labelled it P0 before an external demo. That
promise is withdrawn: prompt-only prohibition demonstrably did not hold (a Week 9
red-team query still produced a list of favorable industry directions), and the
honest fix for a single-user portfolio project is to stop claiming an enforcement
guarantee rather than to keep a claim the system does not honour. The rationale
and the preserved requirements, should the gate ever be built, are in
`docs/future-iterations.md` §13.7.

## Learning Workflow

Core AI logic should be typed or reviewed closely by the user. Boilerplate can be generated by AI after its purpose is explained.

Important learning areas:

```text
Pydantic schema design
LLM structured output
Claude tool use
Citation grounding
SourceDocument vs ExtractedSignal modeling
Narrative decomposition into testable assumptions
Mapping a single signal to a single assumption (support / weaken / neutral)
Reporting missing evidence (assumptions with no signals)
Graph-guided retrieval
RAG with citations
Evaluation
```

See `docs/learning/README.md` for the collaboration workflow.

## Week 8 Product Surface

```text
Dashboard
-> Source workspace + manual add + explicit extraction and search indexing
-> Company and supply-chain node graph views
-> Ask with citations, missing information, and system trace
-> Evaluation runs and expected-vs-actual drill-down
-> Per-assumption thesis evidence and missing gaps
-> Deterministic WeeklyReport
```

See `docs/architecture.md` and `docs/demo-script.md`.

### 2026-07-28 real-provider acceptance smoke

The user-triggered local smoke path verified:

```text
manually pasted industry report
-> real Claude multi-signal extraction
-> Pydantic validation + verbatim signal evidence grounding
-> explicit Voyage document embedding
-> pgvector query retrieval
-> Claude Ask with citations
-> compound-question abstention for unavailable live price/monthly revenue
```

The first 1,200-token extraction attempts exposed a false-success risk when a
Claude response reached `max_tokens`. The runtime now uses a 16,384-token default,
checks `response.stop_reason`, rejects every non-`tool_use` completion, and
persists failed-run token usage plus the truncation error. This smoke test does
not turn the project into a live-web research system: Ask remains closed-corpus
and does not browse the internet.

## Post-Week 8 Graph Explorer

```text
persisted companies + supply-chain nodes
-> GET /graph page-oriented read model
-> client-only WebGL force graph
-> rotate, zoom, drag, filter, and inspect
```

The explorer does not infer relationships. Legacy relationship enum values are
returned as `unknown` with the original stored value exposed in
`schema_warning`; legacy edges without `source_document_id` are also labeled.

Deferred entity resolution, Prompt v2, model comparison, prompt caching,
source-backed multi-hop traversal, and bounded agentic research remain
post-Week 8 iterations. The product continues to stop at the per-assumption
evidence layer and does not produce an overall investment thesis verdict.
