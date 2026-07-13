# RAG Design

## Current Scope

Week 5 built the retrieval layer. Week 6 adds the graph-guided Ask backend that
uses this retrieval layer to generate source-grounded answers with citations.

```text
SourceDocument.raw_text
-> DocumentChunk rows
-> Voyage embeddings
-> PostgreSQL + pgvector storage
-> top-k chunk retrieval with source metadata
-> cited RAG context
-> structured answer with citations, confidence, missing information, and trace
```

The retrieval output is intentionally source-aware. Every returned chunk includes
`source_document_id`, source title, URL when present, publication date when
present, `chunk_index`, content, and score. This preserves the citation chain
needed for Week 6 answer grounding.

## Chunking

The current chunking function is character-based:

```text
chunk_size = 800
overlap = 100
```

This is a baseline strategy. It is simple, deterministic, and easy to debug. The
overlap reduces the chance that important context is lost at chunk boundaries,
but it does not understand sentence or paragraph boundaries.

Future improvements can replace this with paragraph-aware or token-based
chunking if retrieval failures show boundary problems.

## Embedding Providers

The project uses an embedding provider abstraction:

```python
provider.embed_text(text, input_type="query" | "document")
```

Implemented providers:

```text
MockEmbeddingProvider
VoyageEmbeddingProvider
```

`MockEmbeddingProvider` exists only for local plumbing tests. It produces
deterministic fake vectors and should not be used to judge retrieval quality.

`VoyageEmbeddingProvider` is the real retrieval provider. Document chunks are
embedded with:

```text
input_type = document
```

Queries are embedded with:

```text
input_type = query
```

This matches Voyage's retrieval-oriented embedding API behavior.

## Storage

PostgreSQL + pgvector is the official runtime path from Week 5B onward.

```text
document_chunks.embedding vector(1024)
```

SQLite JSON embeddings were used only for the Week 5A learning path and are no
longer the runtime target.

The current pgvector index is:

```sql
CREATE INDEX IF NOT EXISTS document_chunks_embedding_hnsw_idx
ON document_chunks
USING hnsw (embedding vector_cosine_ops);
```

The index supports cosine-distance nearest-neighbor search.

## Retrieval

The production retrieval path uses pgvector SQL:

```sql
ORDER BY embedding <=> query_embedding
LIMIT top_k
```

`<=>` is cosine distance, so lower values are closer. The application reports:

```text
score = 1 - distance
```

so higher scores remain easier to read in terminal output.

The script interface is:

```bash
.venv/bin/python -m backend.scripts.search_document_chunks \
  "TSMC advanced packaging capacity" \
  --provider voyage \
  --backend pgvector \
  --top-k 3
```

The local Python similarity path remains as a baseline:

```bash
.venv/bin/python -m backend.scripts.search_document_chunks \
  "TSMC advanced packaging capacity" \
  --provider voyage \
  --backend local \
  --top-k 3
```

The local backend is not the production retrieval path.

## Graph-Guided Ask

The Week 6 Ask flow is:

```text
user question
-> exact-match company/entity detection
-> supply-chain graph expansion
-> graph-guided retrieval query
-> pgvector retrieval
-> cited RAG context
-> Claude or mock structured answer
-> Pydantic validation
-> AskResponse
```

Company detection currently matches:

```text
Company.name
Company.name_en
Company.ticker
```

Graph expansion currently includes:

```text
detected company
company exposed nodes
upstream nodes
downstream nodes
peer companies sharing exposed nodes
```

The graph context is appended to the retrieval query. This widens retrieval
beyond literal company mentions while still preserving the original user
question.

## Citation Grounding

Retrieved chunks are converted into cited context before being sent to the LLM:

```text
[Source S1]
source_document_id: ...
chunk_id: ...
title: ...
score: ...
content:
...
```

The answer prompt requires the model to cite only source ids present in the
provided context. The backend then maps `S1`, `S2`, etc. back to
`SourceDocument` and `DocumentChunk` metadata for the final `AskResponse`.

Important distinction:

```text
retrieved chunk != direct evidence
```

Retrieval may include both direct evidence and related supply-chain context. For
company-specific questions, a source should only be treated as direct evidence
for that company if it explicitly mentions the company. Otherwise it should be
labeled as related context or omitted from the answer.

The AI must not generate buy/sell recommendations, target prices, personalized
investment advice, or an overall investment thesis verdict.

## Ask Script

Run the graph-guided Ask flow with mock LLM output:

```bash
LLM_PROVIDER=mock .venv/bin/python -m backend.scripts.ask_question \
  "What evidence suggests TSMC is expanding advanced packaging capacity?" \
  --embedding-provider voyage \
  --top-k 3
```

Run a Claude smoke test:

```bash
LLM_PROVIDER=claude .venv/bin/python -m backend.scripts.ask_question \
  "What evidence suggests TSMC is expanding advanced packaging capacity?" \
  --embedding-provider voyage \
  --top-k 3
```

The expected response includes:

```text
answer
citations
confidence
missing_information
graph_context_used
retrieved_chunks
why_this_answer
```

`why_this_answer` is a system trace, not chain-of-thought. It records the
detected entity, graph context used, retrieved sources, and chunk ids used.

## Hardening TODO

The current PostgreSQL schema was established during the Week 5 learning flow.
Before deployment or broader collaboration, add Alembic migrations for:

```text
CREATE EXTENSION vector
document_chunks.embedding vector(1024)
document_chunks_embedding_hnsw_idx
```

Also revisit UUID primary key alignment with the authoritative data model.

Additional Ask hardening:

```text
support multi-company / multi-entity questions
use CompanyAlias-backed matching
dedupe merged graph context
handle comparison-style answers
add score thresholds or source-type filters when retrieval returns weak context
align seeded graph relation_type / exposure_type values with the authoritative enum
```
