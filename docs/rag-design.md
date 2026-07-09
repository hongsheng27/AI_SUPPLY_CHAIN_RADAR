# RAG Design

## Current Scope

Week 5 builds the retrieval layer that Week 6 graph-guided RAG will use. It does
not generate final answers yet.

```text
SourceDocument.raw_text
-> DocumentChunk rows
-> Voyage embeddings
-> PostgreSQL + pgvector storage
-> top-k chunk retrieval with source metadata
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

## Week 6 Handoff

Week 6 should build on this layer:

```text
user question
-> company/entity detection
-> supply-chain graph expansion
-> metadata-aware pgvector retrieval
-> cited answer generation
-> confidence, missing information, and why-this-answer trace
```

The AI must not generate an overall investment thesis verdict. Answers should
stay at the source-grounded evidence and per-assumption evidence layer.

## Hardening TODO

The current PostgreSQL schema was established during the Week 5 learning flow.
Before deployment or broader collaboration, add Alembic migrations for:

```text
CREATE EXTENSION vector
document_chunks.embedding vector(1024)
document_chunks_embedding_hnsw_idx
```

Also revisit UUID primary key alignment with the authoritative data model.
