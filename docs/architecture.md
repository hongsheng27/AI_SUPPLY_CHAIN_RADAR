# AI Supply Chain Radar Architecture

## Product boundary

AI Supply Chain Radar is a closed-corpus engineering MVP and portfolio
integration demo. It surfaces evidence per assumption and evidence gaps. It
does not produce an overall investment-thesis verdict, score, position, target
price, or buy/sell recommendation.

## Runtime architecture

```mermaid
flowchart LR
    UI[Next.js App Router] -->|typed server fetch| API[FastAPI routes]
    UI -->|explicit Server Actions only| API
    API --> Services[Application services]

    Services --> PG[(PostgreSQL)]
    PG --> Vector[(pgvector chunks)]

    Services --> Provider[LLMProvider abstraction]
    Provider --> Mock[MockProvider]
    Provider --> Claude[ClaudeProvider]

    Services --> Embedding[EmbeddingProvider abstraction]
    Embedding --> MockEmbedding[Mock embedding]
    Embedding --> Voyage[Voyage embedding]

    PG --> Source[SourceDocument]
    Source --> Signal[ExtractedSignal]
    Source --> Chunk[DocumentChunk]
    Signal --> Impact[ThesisImpact]
    Impact --> Assumption[ThesisAssumption]

    Chunk --> Ask[Graph-guided Ask]
    Ask --> Citation[Citations + system trace]

    PG --> Evaluation[EvaluationRun + EvaluationResult]
    PG --> Report[Deterministic WeeklyReport]
```

## Request boundaries

Read-only page loads:

```text
Next Server Component
-> typed API client
-> FastAPI GET route
-> read service / SQLAlchemy query
-> Pydantic response
-> rendered evidence UI
```

Provider actions:

```text
user clicks an explicitly labeled provider action
-> Next Server Action
-> FastAPI POST
-> dependency-injected provider
-> extraction, source-indexing, or Ask service
-> Pydantic validation
-> traceable response, persisted ExtractionRun, or stored chunk embedding
```

`GET /capabilities` reports the configured provider modes without constructing
or calling either provider. Ask, extraction, and `Index for search` buttons
display the configured provider and are the explicit user triggers. Provider
routes also require `X-Confirm-Provider-Action: true`; unconfirmed direct POST
requests return HTTP 428 before a provider is constructed. Page loads,
navigation, and refreshes never call an LLM or embedding provider.

## Evidence flow

```text
SourceDocument
├── ExtractionRun
├── ExtractedSignal
│   ├── evidence_text
│   ├── company_id
│   └── node_id
└── DocumentChunk
    └── explicit index action
        └── pgvector embedding

Company + SupplyChainNode SQL graph
└── graph-guided retrieval context

retrieved DocumentChunk
└── AskResponse citation
    └── source_document_id -> local Source detail

ExtractedSignal
└── ThesisImpact
    └── one ThesisAssumption
        └── evidence state derived at read time
```

Missing evidence means that no `ThesisImpact` rows point to an assumption. It
does not mean the assumption is weakened. Thesis workflow status
(`draft/confirmed/archived`) is also not an AI verdict.

## Current API surface

| Area | Read endpoints | Explicit writes |
| --- | --- | --- |
| System | `/health`, `/capabilities` | none |
| Sources | `/sources`, `/sources/{id}` | `POST /sources`, `POST /sources/{id}/extract`, `POST /sources/{id}/index` |
| Graph | `/companies`, `/companies/{id}`, `/nodes`, `/nodes/{id}` | none |
| 3D explorer | `/graph` | none |
| Ask | none on page load | `POST /ask` |
| Evaluation | `/evaluation`, `/evaluation/{run_id}` | none |
| Thesis | `/theses`, `/theses/{id}` | none |
| Dashboard | `/dashboard` | none |
| Reports | `/reports`, `/reports/{id}` | `POST /reports` (deterministic, no AI) |

Source indexing is idempotent at the chunk level. It creates missing
`DocumentChunk` rows, calls the configured embedding provider only for chunks
without vectors, and derives `not_indexed`, `partial`, or `indexed` from stored
rows when Source detail is read.

## Provider completion boundary

Claude extraction uses forced tool selection because the application needs a
validated structured payload rather than prose. A response is accepted only
when `stop_reason == "tool_use"`. `max_tokens` and every other stop reason are
treated as failed runs, even if partial tool input can be parsed.

The runtime default is `ANTHROPIC_MAX_TOKENS=4096`. Provider usage and the stop
error are persisted on the failed `ExtractionRun`, so truncation cannot appear
as a successful extraction. This rule protects completion integrity; Pydantic
validation, evidence grounding, and deduplication still run as separate checks.

## Stored evaluation interpretation

Runs 7 and 8 use five manually labeled cases. Their end-to-end metrics include
exact company and node resolution behavior. They are useful regression
baselines, not statistically meaningful model-quality claims.

## Known schema debt

- The authoritative v0.4 data model uses UUID IDs; the learning implementation
  still uses integer IDs.
- The current `CompanyNodeExposure` and `SupplyChainNodeRelation` ORM tables do
  not yet contain the SSOT `source_document_id`.
- Legacy seed edges include relation strings outside the v0.4 enum. Read models
  return enum value `unknown` and a warning with the stored legacy value rather
  than silently inventing a mapping.
- The current `SourceDocument` ORM is a subset of the SSOT. In particular, it
  lacks `created_at`; deterministic weekly reports therefore describe a
  current-corpus snapshot rather than claiming which sources were ingested
  during the selected date window.
- CompanyAlias-backed entity resolution and bounded multi-hop traversal remain
  post-Week 8 work.
- Ask is closed-corpus. It does not browse the web or silently supplement
  unavailable live facts.
- One Ask submission currently creates one query embedding and one top-k
  retrieval set. The LLM may organize a compound question into subanswers, but
  deterministic per-subquestion retrieval is not implemented.
- Citation source and chunk IDs are filtered against retrieved records.
  Deterministic validation that every model-written citation excerpt is an
  exact substring of the stored chunk remains future hardening.

## Security and deployment scope

Authentication, authorization, payment, crawler operation, and production
hardening are intentionally outside this MVP. Server Actions still validate
input and should be treated as untrusted POST boundaries. A production version
must add authorization before exposing provider or write actions.
