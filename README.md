# AI Supply Chain Radar

AI Supply Chain Radar is a source-grounded AI system that turns a user's rough
AI-infrastructure investment narrative into a set of explicit, testable assumptions,
then tracks whether real supply-chain documents support or weaken each one.

It surfaces per-assumption evidence and gaps. It deliberately does NOT issue an
overall verdict on whether the thesis is "true", and it is not a buy/sell tool —
the conclusion stays with the user, who reads the evidence.

The project is built as a resume-ready AI application, one small vertical slice at a time.

## Current Status

Week 5 is complete. The project now has the Week 2 extraction persistence
slice, the Week 3 SQL-based supply-chain graph layer, the Week 4
multi-source / multi-signal extraction runner, and the Week 5 retrieval layer
backed by PostgreSQL, pgvector, and Voyage embeddings.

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

The current sample data includes a Yang Po / PCB equipment source excerpt and
two TSMC advanced packaging excerpts.

Schema note: the authoritative data model uses UUID primary keys. The current
learning codebase still uses integer primary keys for continuity with Weeks 2-4.
PostgreSQL + pgvector is now the official runtime database path; SQLite was only
used for the earlier learning path. Alembic migrations are the next schema
hardening step.

## Run The Local Slices

Install dependencies in the project virtual environment. The runtime database is
configured through `.env`:

```env
DATABASE_URL=postgresql+psycopg://ai_radar:ai_radar@localhost:5432/ai_radar
VOYAGE_API_KEY=...
LLM_PROVIDER=mock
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

Create tables:

```bash
.venv/bin/python -m backend.scripts.create_tables
```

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

To seed and inspect the Week 3 supply-chain graph:

```bash
.venv/bin/python -m backend.scripts.seed_supply_chain_graph
```

```bash
.venv/bin/python -m backend.scripts.query_company_graph_context TSMC
```

## Key Files

```text
AI_SUPPLY_CHAIN_RADAR_PROJECT_PLAN .md
AI_SUPPLY_CHAIN_RADAR_DATA_MODEL_V0_3.md
docs/ai-pipeline.md
docs/data-sources.md
docs/development.md
docs/rag-design.md
docs/learning/README.md
docs/learning/week-01.md
docs/learning/week-02.md
docs/learning/week-03.md
docs/learning/week-04.md
docs/learning/week-05.md
backend/app/core/database.py
backend/app/models/company.py
backend/app/models/company_node_exposure.py
backend/app/models/document_chunk.py
backend/app/models/extraction_run.py
backend/app/models/source_document.py
backend/app/models/extracted_signal.py
backend/app/models/supply_chain_node.py
backend/app/models/supply_chain_node_relation.py
backend/app/rag/chunking.py
backend/app/rag/embeddings.py
backend/app/rag/retrieval.py
backend/app/schemas/extracted_signal.py
backend/app/services/extraction_service.py
backend/app/services/grounding.py
backend/app/services/dedupe.py
backend/app/services/graph_mapping.py
backend/scripts/create_tables.py
backend/scripts/insert_one_source_document.py
backend/scripts/extract_case_folder.py
backend/scripts/chunk_source_documents.py
backend/scripts/embed_document_chunks.py
backend/scripts/search_document_chunks.py
backend/scripts/seed_supply_chain_graph.py
backend/scripts/query_company_graph_context.py
```

## Architecture Snapshot

```text
backend/app/schemas/
  Pydantic request/response and extraction schemas

backend/app/ai/prompts/
  LLM prompts and Claude tool schemas

backend/app/ai/providers/
  LLM provider interface, Claude provider, mock provider, provider factory

backend/app/services/
  Application logic that composes prompts, providers, and validation

backend/app/models/
  SQLAlchemy database models for source documents, extracted signals, companies, nodes, graph relationships, and document chunks

backend/app/rag/
  Chunking, embedding providers, and retrieval logic

backend/app/data/sources/
  Prepared real source excerpts and metadata fixtures

backend/scripts/
  Development scripts for running small pipeline slices
```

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

## Next Milestone

The next milestone is Week 6 graph-guided RAG:

```text
company/entity detection
-> supply-chain graph expansion
-> pgvector retrieval over related chunks
-> cited answer generation
-> confidence, missing information, and why-this-answer trace
```

Before or during Week 6, introduce Alembic migrations to formalize the current
PostgreSQL schema, including `CREATE EXTENSION vector`,
`document_chunks.embedding vector(1024)`, and the HNSW index.
