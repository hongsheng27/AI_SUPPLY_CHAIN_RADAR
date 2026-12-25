# AI Supply Chain Radar — Project Plan

> Purpose: This document is the source-of-truth plan for building **AI Supply Chain Radar** as a resume-ready AI application side project.  
> Future agents must read this document before making plans or writing code.  
> The project should be built **one small unit at a time**, following a learn-by-building process.

---

## 0. Background & User Context

> Read this before deciding how much to explain or auto-generate. It calibrates the working style, not the scope.

### Who is building this

```text
- MSIS student in the US, building this project for a resume to land an SDE / AI application intern role.
- ~3 years of frontend experience (React/TypeScript is familiar territory).
- Practices Python through LeetCode; comfortable with the language, light on backend frameworks.
- FastAPI: only surface-level so far. Treat backend-framework concepts as new.
- Learn-by-building: ship one small unit at a time (see §9 and §11 Rule 4).
```

### Where to spend the user's attention (and where not to)

```text
FOCUS — the user wants to personally understand and own the AI core:
- LLM structured extraction + Pydantic schema design
- The evidence model (evidence_level / evidence_directness / salience; impact_weight & graph_distance on ThesisImpact)
- Graph-guided retrieval, RAG with citations, uncertainty/missing-info handling
- Evaluation (cases, runs, prompt versioning, failure analysis)

DELEGATE — keep lean, agent may largely generate, do not over-teach:
- CRUD endpoints and boilerplate
- Frontend (Next.js/React) — the user already knows frontend; AI output is fine here
- Migrations, seed scripts, plumbing

WHEN INTRODUCING FastAPI / SQLAlchemy / pgvector for the first time:
- Explain the framework concept briefly, ideally by contrast to a plain Python script,
  because these are the genuinely new parts for the user.
```

### Project provenance

```text
This project evolved from an earlier learn-by-building extraction prototype in a different domain
(a footwear supply-chain toy case). That domain and its data are intentionally gone and not needed.
What carried over is the method and discipline: structured extraction, the evidence/relevance model,
and the learn-by-building cadence. The schema rationale lives in DATA_MODEL_V0_3.md §0 Changelog.
```

---

## 1. Project Summary

### Project Name

**AI Supply Chain Radar**

### Target Resume Direction

This project is designed for:

- US SDE Intern
- AI Application Intern
- Full-stack AI Engineer Intern

This is **not** primarily a stock-picking app.  
It should be presented as:

> A supply-chain-aware AI research system that transforms real industry documents into structured supply-chain intelligence using LLM extraction, graph-guided retrieval, RAG with citations, and evaluation.

### One-sentence Product Description

AI Supply Chain Radar turns a user's rough AI-infrastructure investment narrative
into a set of explicit, testable assumptions, then tracks whether real supply-chain
documents support or weaken each one. It surfaces per-assumption evidence and gaps;
the overall judgment of whether the thesis holds is left to the user, not produced by the AI.

### Core User Problem

AI infrastructure supply-chain information is scattered across:

- Company financial reports
- Investor presentations
- Monthly revenue data
- Industry news
- Downstream US company filings
- Supply-chain relationships
- User research notes

A user may care about one company, such as King Slide, Unimicron, Gold Circuit, Quanta, Delta, or TSMC, but the correct research context often comes from the larger supply chain.

The product should help users answer:

- What part of the AI supply chain does this company belong to?
- What upstream and downstream factors affect this company?
- Are new signals supporting or weakening my investment thesis?
- What sources support the answer?
- What information is missing?

---

## 2. Product Philosophy
### Treat Every Narrative as a Hypothesis

A user enters a rough narrative in natural language (e.g. "PCB makers are raising
capex, so downstream equipment/inspection suppliers may benefit"). The system does
NOT agree with it. It decomposes the narrative into explicit assumptions, then attaches
real source-grounded signals to each assumption as support / weaken / neutral, and
flags assumptions that have NO evidence at all.

Hard boundary — the product stops at the per-assumption evidence layer.
The AI does NOT roll signals up into an overall verdict on the thesis
(no AI-generated "supported / weakening / contradicted" status). Rolling many
pieces of evidence into one judgment is exactly where LLMs are least reliable.
The evidence table and the missing-evidence list are the output; the conclusion
is the user's to draw.

### Build Evidence Tracking, Not Verdicts

*(Posture revised 2026-08-05. The earlier version of this section listed buy
recommendations, sell recommendations, target prices, stop-loss prices,
personalized advice, and "hot stock" picks as things the product must not
provide, and treated that list as an enforced boundary. It is an investment
research application, and a prohibition list the system cannot actually enforce
was over-signaling. The reliability boundary below is unchanged; the enforcement
promise is dropped. See `docs/future-iterations.md` §13.7.)*

This is an investment research tool. It reads real source documents and reports
what they say — including a source's own outlook, preference, or price target,
attributed to that source.

What it does not do is add its own judgment layer on top: **no AI-generated
overall verdict on whether a thesis holds, and no system-authored
recommendation, ranking, or price target presented as the product's own view.**

The reason is reliability, not compliance theatre. Rolling many pieces of
evidence into one judgment is where LLMs are least reliable, so the product stops
where the model is dependable and leaves the conclusion to the reader. This
boundary is enforced structurally, not by disclaimer: there is no verdict column
in the schema, display states are derived at read time, and each `ThesisImpact`
row is one model judgment over exactly one (assumption, signal) pair.

Output is not investment advice.

The product should provide:

- Source-grounded research summaries with citations
- Supply-chain context
- Per-assumption support / weaken / neutral evidence mapping (not a thesis-level verdict)
- Confidence labels
- Missing information

### Core Product Value

The real value is not “AI summarizes stock news.”

The real value is:

> AI uses a supply-chain knowledge graph to answer company-specific questions with broader macro and industry context.

Example:

A normal RAG app may answer a question about Gold Circuit by only searching documents that mention Gold Circuit.

AI Supply Chain Radar should know:

```text
Gold Circuit
→ AI Server PCB
→ PCB / CCL
→ AI Server ODM
→ CSP Capex
→ AI Chip Demand
```

Then it should retrieve and reason over related documents, not only single-company documents.

---

## 3. MVP Scope

### MVP Theme

Focus on the **AI infrastructure supply chain**, especially:

- CSP capex
- AI chip demand
- Advanced node
- CoWoS / advanced packaging
- HBM
- ABF substrate
- PCB / CCL
- AI server ODM
- Power / cooling

### MVP Companies

Use these companies as the initial curated universe:

1. TSMC / 台積電
2. ASE / 日月光
3. Unimicron / 欣興
4. Gold Circuit / 金像電
5. Tripod / 健鼎
6. Elite Material / 台光電
7. Wiwynn / 緯穎
8. Quanta / 廣達
9. Delta / 台達電

These are seed companies for a resume project. They are not recommendations.

### MVP Supply-chain Nodes

Initial nodes:

```text
CSP Capex
AI Chip Demand
Advanced Node
CoWoS / Advanced Packaging
HBM
ABF Substrate
PCB / CCL
AI Server ODM
Power / Cooling
```

### MVP Data Size

The first resume-ready version should target:

```text
Companies: 8–10
Supply-chain nodes: 8–9
Curated source documents: 30–50
Evaluation cases: 20
Monthly revenue history: optional after core AI workflow
Weekly reports: 1–3 generated reports
```

### Prepared Real Dataset Rule

It is acceptable to use prepared data during development, but the data must be real.

Allowed:

- Real public news article excerpts
- Real company investor presentation excerpts
- Real financial report excerpts
- Real SEC filing excerpts
- Real monthly revenue data
- User-written research notes based on real sources

Not allowed:

- Fake company facts
- Fake supply-chain relationships
- Fake citations
- LLM-invented sources

Each source document should include:

```text
title
sourceName
url
sourceType
publishedAt
retrievedAt
selectedText or rawText
relatedCompany
relatedNode
```

For public GitHub, avoid storing copyrighted full articles when not necessary. Store metadata, selected excerpt, extracted signals, and citation URL.

---

## 4. Technology Stack

### Frontend

```text
Next.js
React
TypeScript
Tailwind CSS
shadcn/ui
```

The frontend is mainly for demo and user interaction. It should be clean, but not over-engineered.

### Backend

```text
Python
FastAPI
Pydantic
SQLAlchemy
Alembic
```

Python is chosen because:

- The user is learning Python through LeetCode and school.
- Official AI examples often use Python.
- AI pipeline, RAG, evaluation, and data processing are more natural in Python.
- It is suitable for AI Application Intern positioning.

### Database

```text
PostgreSQL
pgvector
```

Use PostgreSQL as the single source of truth.

Do not use separate vector DBs in the MVP.

Use:

```text
SQL tables = structured facts and relationships
pgvector = document chunks and embeddings
```

Avoid in MVP:

```text
Pinecone
Weaviate
Neo4j
Redis
Complex distributed architecture
```

### AI Provider

Primary:

```text
Claude API
```

But design the system with provider abstraction so it can later support:

```text
OpenAI-compatible APIs
DeepSeek
Qwen
GLM
Other lower-cost models
```

Do not hardcode Claude calls throughout the codebase.

Use an abstraction such as:

```python
class LLMProvider:
    def generate_text(self, prompt: str) -> str:
        ...

    def generate_json(self, prompt: str, schema: type) -> dict:
        ...
```

Recommended providers:

```text
ClaudeProvider
OpenAICompatibleProvider
EmbeddingProvider
```

### Deployment

MVP can be local first.

Later:

```text
Frontend: Vercel
Backend: Render / Railway / Fly.io
Database: Neon / Supabase PostgreSQL
```

---

## 5. Repository Structure

Recommended structure:

```text
ai-supply-chain-radar/
  frontend/
    app/
      dashboard/
      companies/
      nodes/
      sources/
      ask/
      evaluation/
    components/
    lib/
      api.ts
      types.ts

  backend/
    app/
      main.py

      api/
        routes/
          companies.py
          nodes.py
          sources.py
          extraction.py
          ask.py
          reports.py
          evaluation.py

      core/
        config.py
        database.py

      models/
        company.py
        supply_chain.py
        source_document.py
        document_chunk.py
        extracted_signal.py
        thesis.py
        evaluation.py

      schemas/
        company.py
        source_document.py
        extracted_signal.py
        rag.py
        evaluation.py

      services/
        company_service.py
        source_service.py
        graph_service.py
        extraction_service.py
        rag_service.py
        report_service.py
        evaluation_service.py

      ai/
        providers/
          base.py
          claude_provider.py
          openai_compatible_provider.py
        prompts/
          extract_signal.py
          answer_with_citations.py
          weekly_report.py

      rag/
        chunking.py
        embeddings.py
        retrieval.py
        context_builder.py

      graph/
        supply_chain_graph.py
        graph_expansion.py

      eval/
        evaluator.py
        test_cases.py

    alembic/
    requirements.txt
    pyproject.toml

  docs/
    PROJECT_PLAN.md
    architecture.md
    data-model.md
    ai-pipeline.md
    rag-design.md
    evaluation.md
    demo-script.md
```

---

## 6. Core Data Model

> SINGLE SOURCE OF TRUTH: `AI_SUPPLY_CHAIN_RADAR_DATA_MODEL_V0_3.md` defines the authoritative schema (v0.3).
> If anything in this section conflicts with the v0.3 data model doc, the v0.3 doc wins.
> This section is a high-level overview only — do not treat its field lists as the canonical schema.

### Company

Represents a company in the supply chain.

Fields:

```text
id
ticker
name
nameEn
country
industry
description
website
createdAt
updatedAt
```

### SupplyChainNode

Represents a supply-chain concept or layer.

Examples:

```text
CoWoS / Advanced Packaging
ABF Substrate
PCB / CCL
AI Server ODM
Power / Cooling
```

Fields:

```text
id
name
category
description
createdAt
updatedAt
```

### CompanyNodeExposure

Connects companies to supply-chain nodes.

Example:

```text
Unimicron → ABF Substrate
TSMC → CoWoS
Delta → Power / Cooling
```

Fields:

```text
id
companyId
nodeId
exposureType
description
confidence
sourceDocumentId
evidenceText
createdAt
updatedAt
```

### SupplyChainNodeRelation

Represents upstream / downstream relationships.

Example:

```text
CSP Capex → AI Chip Demand
AI Chip Demand → Advanced Node
Advanced Node → CoWoS
CoWoS → ABF Substrate
PCB / CCL → AI Server ODM
```

Fields:

```text
id
fromNodeId
toNodeId
relationType
description
confidence
sourceDocumentId
evidenceText
createdAt
updatedAt
```

### SourceDocument

Stores real source data.

Fields:

```text
id
title
url
sourceName
sourceType
publishedAt
retrievedAt
rawText or selectedText
summary
relatedCompanyId
relatedNodeId
licenseNote
createdAt
updatedAt
```

Source types:

```text
news
financial_report
earnings_call
investor_presentation
monthly_revenue
industry_report
sec_filing
manual_note
```

### DocumentChunk

Stores chunks for vector search.

Fields:

```text
id
sourceDocumentId
content
chunkIndex
embedding
metadata
createdAt
```

### ExtractedSignal

Stores structured AI outputs from real documents.

Fields:

```text
id
sourceDocumentId
companyId
nodeId
signalType
sentiment
summary
confidence_level
evidence_level
evidence_directness
salience
time_horizon
evidenceText
createdAt
```

> v0.3: `impact_weight`, `graph_distance` and the support/weaken judgment are thesis-relative and live on `ThesisImpact`, NOT on `ExtractedSignal`. `salience` is the thesis-agnostic importance kept here.

Signal types:

```text
demand_increase
demand_decrease
capacity_expansion
capacity_constraint
inventory_issue
margin_pressure
margin_improvement
customer_order_change
technology_transition
peer_comparison
capex_increase
capex_decrease
unknown
```

Sentiment:

```text
positive
negative
neutral
mixed
unknown
```

### Evidence Quality and Impact Fields

Each `ExtractedSignal` should also include evidence quality and signal importance metadata.

Additional fields:

```text
evidence_level
evidence_directness
salience
```

> v0.3: `impact_weight` and `graph_distance` are thesis-relative and live on `ThesisImpact`, not on `ExtractedSignal`. See the v0.3 data model doc.

#### evidence_level

Source quality.

Allowed values:

```text
primary
secondary
tertiary
weak
unknown
```

Definitions:

```text
primary:
Company official data, financial reports, earnings calls, SEC filings, official monthly revenue, official investor presentations.

secondary:
Credible media, industry research, exchange data, public company press releases summarized by reliable sources.

tertiary:
Analyst commentary, brokerage views, industry rumors summarized by media, second-hand interpretation.

weak:
Social media discussion, unverified claims, unsourced commentary, forum speculation.

unknown:
Source is unclear or cannot be classified.
```

#### evidence_directness

How directly the evidence relates to the signal's own company/node (decided at extraction). Distance to a thesis is `graph_distance` on `ThesisImpact`.

Allowed values:

```text
direct
indirect
contextual
unclear
```

Definitions:

```text
direct:
Evidence directly discusses the company, supply-chain node, or thesis assumption.

indirect:
Evidence discusses an upstream, downstream, customer, supplier, peer, or macro driver that affects the thesis through the supply chain.

contextual:
Evidence provides useful background but does not directly prove or disprove the thesis.

unclear:
The relationship is unclear.
```

#### impact_weight (on ThesisImpact, not ExtractedSignal)

How important this signal is for a SPECIFIC thesis. Stored on `ThesisImpact`.

Allowed values:

```text
high
medium
low
unknown
```

Definitions:

```text
high:
Affects a core thesis assumption, comes from strong evidence, and is recent or highly relevant.

medium:
Relevant but indirect, or credible but not decisive.

low:
Mostly background information, weakly related, or low confidence.

unknown:
Importance cannot be determined.
```

#### salience (on ExtractedSignal)

Thesis-agnostic materiality of the signal, used only for pre-thesis ranking. Allowed values: high / medium / low / unknown.

`salience` is used for pre-thesis ranking only. It must NOT be interpreted as investment importance or buy/sell relevance.

The explanation for `impact_weight` lives on `ThesisImpact` as its `reason` field.

#### Important Distinction

```text
confidence_level:
How confident the AI is that the extraction is correct.

evidence_level:
How strong or reliable the source is.

evidence_directness:
How directly the evidence relates to the signal's own company/node.

salience (ExtractedSignal):
Thesis-agnostic materiality, for pre-thesis ranking only.

impact_weight (ThesisImpact):
How important the signal is for a specific thesis.
```

#### MVP Rule

Use enums only. Do not build complex scoring formulas yet.

RAG and weekly reports should:

```text
prefer high salience signals (and high impact_weight once a thesis is attached)
prefer primary and direct evidence
clearly mention indirect or weak evidence
avoid changing thesis status based mainly on weak evidence
```

### InvestmentThesis

Represents a user or system-defined thesis.

Example:

```text
AI server demand will increase high-layer-count PCB demand.
```

Fields:

```text
id
title
description
relatedNodeId
createdAt
updatedAt
```

### ThesisImpact

Links extracted signals to thesis impact.

Fields:

```text
id
thesisId
assumptionId
signalId
impact
impact_weight
graph_distance
reason
confidence_level
createdAt
```

> v0.3: `impact_weight` and `graph_distance` (direct / one_hop / multi_hop) are thesis-relative and live here. The same signal can produce several ThesisImpact rows — one per thesis.

Impact:

```text
support
weaken
neutral
unclear
```

### WeeklyReport

Stores generated reports.

Fields:

```text
id
title
startDate
endDate
summary
content
createdAt
```

### EvaluationCase

Stores test cases for AI quality evaluation.

Fields:

```text
id
sourceDocumentId
inputText
expectedCompany
expectedNode
expectedSignalType
expectedSentiment
notes
createdAt
```

> v0.3: actual model outputs moved to `EvaluationResult` (keyed by case + run) so prompt versions can be compared on the same fixed cases. `EvaluationCase` holds only the immutable golden answer.

---

## 7. Core AI Workflow

The project must be built around this vertical slice:

```text
Real source document
→ LLM structured extraction
→ ExtractedSignal
→ Supply-chain graph context
→ Graph-guided retrieval
→ RAG answer with citations
→ Thesis impact classification
→ Evaluation
→ Weekly report
```

### Step 1: Ingest Source

User adds a real source document by:

- Pasting text
- Pasting URL and selected excerpt
- Adding metadata manually

The first version does not need a full crawler.

### Step 2: Extract Signals

Claude analyzes the document and outputs structured JSON.

Example output:

```json
{
  "company": "TSMC",
  "supplyChainNode": "CoWoS / Advanced Packaging",
  "signalType": "capacity_expansion",
  "sentiment": "positive",
  "summary": "TSMC is expanding CoWoS capacity to support AI demand.",
  "confidence_level": "high",
  "evidence_level": "primary",
  "evidence_directness": "direct",
  "salience": "high",
  "time_horizon": "medium_term",
  "evidenceText": "..."
}
```

The backend validates this output using Pydantic.

### Step 3: Store Signals

Validated signals are stored in `ExtractedSignal`.

### Step 4: Build Graph Context

When a user asks about a company, the backend should:

```text
1. Detect company
2. Look up CompanyNodeExposure
3. Expand related supply-chain nodes
4. Find upstream and downstream nodes
5. Find related peer companies
6. Use this graph context to guide retrieval
```

### Step 5: Retrieve Documents

The retrieval flow should not only use vector search over the literal query.

It should combine:

```text
query embedding
company metadata
node metadata
graph-expanded nodes
related signals
source documents
```

### Step 6: Generate Answer

Answers should include:

```text
Company view
Supply-chain view
Thesis impact
Evidence
Confidence
Missing information
```

Example answer structure:

```text
Company View:
...

Supply Chain View:
...

Per-Assumption Evidence:
- Assumption A: 3 supporting signals (primary, direct)
- Assumption B: 1 weakening signal (secondary)
- Assumption C: 0 signals — missing evidence

Evidence:
1. Source A
2. Source B

Confidence (per signal):
Medium

Missing Information:
...

Note: the system presents per-assumption evidence and gaps. It does NOT roll
these into an overall thesis verdict — that judgment is left to the user.
```

### Step 7: Evaluation

Evaluate extraction and citation quality.

Metrics:

```text
Company extraction accuracy
Node classification accuracy
Signal type accuracy
Sentiment accuracy
Citation coverage
Failure cases
```

---

## 8. Product Pages

### Dashboard

Purpose: show product value quickly.

Should display:

```text
Tracked theses
Latest thesis status
Latest signals
Bottleneck tracker
Latest weekly report
```

### Company Page

Shows:

```text
Company profile
Supply-chain exposure
Related nodes
Recent extracted signals
Thesis impact
Evidence sources
```

### Supply-chain Node Page

Shows:

```text
Node description
Upstream nodes
Downstream nodes
Related companies
Recent signals
Related documents
```

### Source Workspace

Shows:

```text
Source document list
Add source document
Source detail
Extracted signals from source
```

This is one of the most important MVP pages.

### Ask AI Page

Supports graph-guided RAG.

Answer must show:

```text
Answer
Supply-chain context used
Evidence
Confidence
Missing information
Why this answer?
```

### Why This Answer? Panel

This is a key technical demo feature.

Show system trace, not hidden chain-of-thought.

Example:

```text
Detected entity:
- Gold Circuit

Graph context:
- Gold Circuit → AI Server PCB
- AI Server PCB → PCB / CCL
- PCB / CCL → AI Server ODM
- AI Server ODM → CSP Capex

Retrieved sources:
- 3 company-related documents
- 4 node-related documents
- 2 downstream demand documents

Used signals:
- demand_increase
- peer_comparison
- capacity_constraint

Per-assumption evidence:
- "CSP capex strong": 3 supporting signals (primary)
- "downstream supplier benefit": 0 direct signals — missing evidence
- "order conversion confirmed": 1 weakening signal (secondary)

(No overall thesis verdict is generated; the user reads the evidence and decides.)
```

### Evaluation Page

Shows:

```text
Total test cases
Extraction accuracy
Citation coverage
Failed cases
Expected vs actual table
Failure notes
```

---

## 9. Development Strategy: Learn by Building

The user is learning by doing.  
Agents must not over-plan or build too many peripheral features first.

### Core Principle

Build the AI core first, then expand.

Correct order:

```text
1. Prepared real data
2. Claude structured extraction
3. Pydantic validation
4. ExtractedSignal storage
5. Company / Node graph
6. Graph-guided retrieval
7. RAG with citations
8. Evaluation
9. Dashboard / weekly report
10. README / demo video
```

Avoid starting with:

```text
full CRUD
auth
payment
beautiful UI
large crawler
all-market data
complex deployment
```

### Weekly Working Pattern

Each small unit should include:

```text
1. Product goal
2. Technical goal
3. What the user should learn
4. What AI agent can implement
5. Completion criteria
6. Documentation update
```

### What the User Should Personally Learn

The user should spend time understanding:

```text
Data modeling
Pydantic schema design
LLM structured output
Prompt design
pgvector basics
RAG basics
Graph-guided retrieval
Citation grounding
Evaluation
System design explanation
```

### What Agents Can Mostly Implement

Agents can generate or assist with:

```text
CRUD routes
basic frontend UI
tables and forms
seed scripts
API client code
basic loading states
simple URL metadata fetcher
crawler prototype
basic unit tests
```

Agents should not hide core logic from the user.  
When implementing core AI features, agents must explain the design in simple terms.

---

## 10. 8-week Plan

This is Version B, but prioritized.
> Roadmap amendment (post-narrative-framing):
> - Narrative intake + AI decomposition is folded INTO Week 4 alongside the source
>   workspace (both are light; the user already knows frontend).
> - Graph-guided RAG stays mid-stage (Weeks 5-6); it is the key differentiator and
>   must not be pushed to the end.
> - Evaluation is preserved (Week 7) and runs together with thesis validation:
>   the per-assumption mapping produces the labeled cases evaluation needs.
> - Week 8 becomes the monitoring dashboard + portfolio packaging.
> The technical ordering of the original 8 weeks is intentionally kept; only the
> product meaning of Week 4 changes.

The first 4–6 weeks should finish the highest-resume-value core.

### Week 1 — Prepared Real Dataset + AI Extraction Prototype

Goal:

Build the first AI vertical slice without full product complexity.

Build:

```text
Backend FastAPI skeleton
Claude provider abstraction
Pydantic schema for ExtractedSignal
Manual prepared real source documents
A script or API endpoint that sends one source to Claude
Validate structured output
Print or save extracted signal
```

Learn:

```text
FastAPI basics
Claude API
Pydantic validation
Structured output
Prompt design
```

Agent can help with:

```text
FastAPI setup
Claude API wrapper
Pydantic model boilerplate
Sample script
```

User must understand:

```text
Why schema matters
How extraction prompt works
How validation catches bad AI output
```

Completion criteria:

```text
Given one real source text, the system outputs a valid ExtractedSignal JSON.
```

Docs to update:

```text
docs/ai-pipeline.md
docs/data-sources.md
```

Resume value:

```text
LLM structured extraction from real industry documents.
```

---

### Week 2 — Database + SourceDocument + ExtractedSignal Storage

Goal:

Turn extraction output into stored product data.

Build:

```text
PostgreSQL setup
SQLAlchemy models
Alembic migrations
SourceDocument model
ExtractedSignal model
Create source endpoint
Extract signals endpoint
Save extracted signals to DB
```

Learn:

```text
SQLAlchemy
Alembic
Relational data modeling
FastAPI route/service structure
```

Agent can help with:

```text
Model boilerplate
Migration setup
CRUD endpoints
```

User must understand:

```text
Why SourceDocument and ExtractedSignal are separate
How unstructured text becomes structured data
```

Completion criteria:

```text
User can create a SourceDocument and run extraction to store ExtractedSignal rows.
```

Docs to update:

```text
docs/data-model.md
docs/ai-pipeline.md
```

Resume value:

```text
Unstructured document ingestion and structured signal pipeline.
```

---

### Week 3 — Company / Supply-chain Node Graph

Goal:

Add the supply-chain knowledge layer.

Build:

```text
Company model
SupplyChainNode model
CompanyNodeExposure model
SupplyChainNodeRelation model
Seed MVP companies and nodes
API to fetch company graph context
API to fetch node context
```

Learn:

```text
SQL graph modeling
Company-node relationship design
Graph traversal basics
```

Agent can help with:

```text
Seed script
CRUD APIs
Basic graph queries
```

User must understand:

```text
Why SQL graph is enough for MVP
Why this graph is more useful than plain vector search
```

Completion criteria:

```text
Given a company, backend returns related nodes, upstream/downstream nodes, and related companies.
```

Docs to update:

```text
docs/supply-chain-graph.md
docs/data-model.md
```

Resume value:

```text
SQL-based supply-chain knowledge graph.
```

---

### Week 4 — Multi-source / Multi-signal Extraction Pipeline

Goal:

Integrate multi-document, multi-signal extraction into the clean v0.4 architecture.

Build:

```text
Extract multiple ExtractedSignal rows from one SourceDocument using a JSON array prompt
Grounding validation: each evidence_text must be a verbatim substring of the source text
Grounding-failed signals are not written to official data, but are preserved in logs or run raw_output
Minimal ExtractionRun: one source document = one ExtractionRun with source_document_id and raw_output = many ExtractedSignal rows
Minimal dedupe within the same source/run using (company, node, signal_type)
Cross-source duplicates are marked for review, not deleted, so multi-source evidence is preserved
Case folder runner that reads multiple files and runs the same extraction flow per source
Map signal company/node back to Week 3 graph
Company match uses name / name_en / ticker exact match
Node match uses node.name exact match
CompanyAlias is deferred
Mock provider returns multi-signal output so the pipeline can run without calling the LLM API
Original Week 4 source workspace / minimal frontend work is moved to Week 8
```

Learn:

```text
Multi-signal structured extraction
Grounding validation
ExtractionRun as the unit of one model call
Dedupe vs preserving multi-source evidence
Graph mapping from extracted text to structured company/node records
```

Agent can help with:

```text
Case folder runner boilerplate
Pydantic list/container schema boilerplate
Mock provider multi-signal output
Persistence boilerplate for multiple ExtractedSignal rows
Basic logging for failed grounded signals
```

User must understand:

```text
Why one document can contain multiple business signals
Why evidence_text grounding reduces hallucination
Why one source document should have one ExtractionRun with many signals
Why cross-source duplicates should be reviewed before deletion
How extracted company/node strings map back to the supply-chain graph
```

Completion criteria:

```text
Given a multi-file case folder, each file is saved as a SourceDocument, each SourceDocument gets its own ExtractionRun, each run can produce multiple grounded ExtractedSignal rows, and each signal is mapped to company/node graph context when possible.
```

Docs to update:

```text
docs/ai-pipeline.md
AI_SUPPLY_CHAIN_RADAR_DATA_MODEL_V0_3.md
```

Resume value:

```text
Grounded multi-signal extraction pipeline over multi-source business documents.
```

---

### Week 5 — Chunking + Embedding + pgvector

Goal:

Prepare retrieval infrastructure.

Build:

```text
DocumentChunk model
Chunking function
Embedding provider abstraction
Store embeddings in pgvector
Basic vector search endpoint
```

Learn:

```text
Chunking
Embedding
pgvector
Top-k similarity search
Metadata filtering
```

Agent can help with:

```text
Chunking utility
Embedding provider boilerplate
pgvector setup
Search endpoint
```

User must understand:

```text
What embedding means
Why chunks are needed
How vector search differs from SQL search
```

Completion criteria:

```text
Given a query, backend returns relevant document chunks with source metadata.
```

Docs to update:

```text
docs/rag-design.md
```

Resume value:

```text
Vector retrieval over real supply-chain documents.
```

---

### Week 6 — Graph-guided RAG with Citations

Goal:

Build the most important differentiating feature.

Build:

```text
Ask endpoint
Company/entity detection
Graph context expansion
Retrieve graph-related documents
Build RAG context
Generate answer with citations
Return confidence and missing information
Why This Answer trace
Frontend Ask page (UI moved to Week 8; this week only builds backend Ask logic and trace)
Answer card UI (UI moved to Week 8; this week only defines response shape)
```

Learn:

```text
Graph-guided retrieval
RAG context construction
Citation grounding
Uncertainty handling
```

Agent can help with:

```text
Endpoint wiring
Prompt template
Backend Ask logic
Trace response schema
```

User must understand:

```text
Why this is better than normal RAG
How graph context expands retrieval beyond one company
How citations reduce hallucination
```

Completion criteria:

```text
Backend can answer a company-specific question with supply-chain-aware context, citations, missing information, and a trace explaining which graph and document evidence was used.
```

Docs to update:

```text
docs/rag-design.md
docs/architecture.md
```

Resume value:

```text
Graph-guided RAG using a supply-chain knowledge graph.
```

---

### Week 7 — Evaluation + Thesis Validation

Goal:

Show AI engineering maturity by evaluating extraction and validating thesis assumptions at the evidence level.

Build:

```text
EvaluationCase model
20 manually labeled evaluation cases
Run extraction evaluation
Compare expected vs actual
Metrics table
InvestmentThesis / ThesisAssumption / ThesisImpact persistence
Map ExtractedSignal rows to thesis assumptions as support / weaken / neutral
Missing-evidence report for assumptions with zero matching signals
Use per-assumption thesis labels as evaluation material; evaluation and thesis validation run together
Failure analysis page (UI moved to Week 8)
No AI-generated overall thesis verdict; this week only evaluates and validates at the per-assumption level
```

Learn:

```text
LLM evaluation
Failure analysis
Prompt iteration
Citation coverage
Per-assumption thesis validation
Missing-evidence analysis
```

Agent can help with:

```text
Comparison script
Metrics calculation
Thesis impact boilerplate
Missing-evidence report formatting
Evaluation data scaffolding
```

User must understand:

```text
Why AI output needs evaluation
What failure cases reveal
How to improve prompts based on errors
Why thesis validation should stop at per-assumption evidence mapping
Why the AI should not synthesize an overall thesis verdict
```

Completion criteria:

```text
Evaluation results show extraction accuracy, citation coverage, failed cases, and per-assumption thesis evidence status without producing an AI overall thesis verdict.
```

Docs to update:

```text
docs/evaluation.md
```

Resume value:

```text
Evaluation and per-assumption thesis validation for LLM-generated investment research signals.
```

---

### Week 8 — Frontend 集中週 + Portfolio Packaging

Goal:

Finish the delayed frontend in one focused week and make the project resume-ready.

Build:

```text
Source workspace: source list / add form / source detail / signal table
Company page / node page
Ask page + answer card connected to Week 6 backend
Evaluation dashboard UI connected to Week 7 evaluation results
Main dashboard + UI polish
Weekly report generator
Dashboard thesis status
README
Architecture diagram
Demo video script
Resume bullet points
Polish UI
Because the user has three years of frontend experience, concentrating UI work after the backend is stable is more efficient than spreading UI across earlier weeks
```

Learn:

```text
Technical writing
System design explanation
Demo storytelling
Frontend integration over stable backend APIs
Product packaging
```

Agent can help with:

```text
README draft
Diagram draft
Source workspace UI
Ask page UI
Evaluation dashboard UI
UI polish
Demo script
Resume bullet refinement
```

User must understand:

```text
How to explain the system clearly in an interview
How to describe design tradeoffs
How frontend surfaces the AI pipeline, graph context, RAG trace, and evaluation results
```

Completion criteria:

```text
Project can be shown in a 3–5 minute demo with source ingestion, signal extraction, graph-guided RAG, evaluation, and polished product UI.
```

Docs to update:

```text
README.md
docs/architecture.md
docs/demo-script.md
```

Resume value:

```text
Complete AI application project with data pipeline, graph-guided RAG, evaluation, frontend UI, and product demo.
```

---

## 10.5 Post-Week 8 Roadmap — Week 9-10 Functional MVP (Confirmed 2026-07-28)

> Context: Weeks 1-8 are complete, but the product owner judged the result an
> engineering integration demo rather than a functional MVP: part of the corpus
> was placeholder-grade, and the Week 7 thesis flow used hand-written seeds and
> a single manually mapped signal (see `docs/future-iterations.md` §1.1).
>
> Decision: complete the FUNCTIONAL loop first on real subscription research
> notes (定錨產業筆記 reports). Accuracy may be poor; features must be complete.
> Evaluation expansion, entity resolution, Prompt v2, and web research stay
> deferred until after Week 10.
>
> Detailed plans: `docs/learning/week-09.md` and `docs/learning/week-10.md`.
> No SSOT schema change is required or permitted in these two weeks.
>
> Legacy-section precedence: §3 (MVP data size), §6 (Core Data Model overview),
> and §8 predate this addendum and are kept frozen as Week 1-8 history.
> Where they conflict with the SSOT data model doc (v0.3/v0.4) or this section,
> the SSOT and this section win. Known stale spots in the frozen sections:
> §6's evidence_directness definitions still use pre-v0.3 thesis-relative wording;
> §6's signal_type list omits six v0.3 enum values; §6's InvestmentThesis field
> list omits v0.4's raw_narrative/status; §3's "Companies: 8-10" and
> "Curated source documents: 30-50" are superseded by the Week 9 seed expansion
> and the 30+ 定錨 corpus target below.

### Week 9 — Real Anchor-Corpus Batch Pipeline

Status: **Functional pipeline complete and archived (2026-08-05).** Baseline
commit: `35e4983`. The local acceptance run verified 20 real sources, 20 latest
successful Claude extraction runs, 333 persisted signals, 156 / 156 embedded
chunks, an idempotent 20-skipped indexing re-run, and Chinese cited answers
linked to source detail. Ask quality debts are recorded in
`docs/future-iterations.md` §13.4 and §13.6. The recommendation-intent red-team
result in §13.7 was originally logged as a P0 boundary-enforcement gap before
external demo; on 2026-08-05 that designation was withdrawn together with the
enforcement promise itself (§2 Product Philosophy). It was never an unimplemented
part of the Week 9 batch pipeline.

Goal:

```text
Replace the sample corpus with a batch of real 定錨 reports and make
multi-file upload -> batch extraction -> batch indexing -> RAG ask
a complete flow in the product UI.
```

Build:

```text
Corpus/copyright boundary: full texts live in git-ignored backend/app/data/corpus/;
  the currently tracked sources folder holds only short attributed excerpts;
  local 2493.txt is ignored rather than tracked (historical commits, if any,
  require a separate history audit/rewrite and are not changed by gitignore)
定錨 metadata conventions (industry_report / zh_tw / taiwan / source URL)
Multi-file upload UI creating one SourceDocument per file
POST /sources/extract-all and /sources/index-all as explicit provider actions
  with per-file failure isolation and idempotent re-runs
Seed expansion for 定錨-covered companies (揚博, 臻鼎-KY, 勝宏, Ibiden, 南電, 景碩...)
Chinese-corpus sanity checks for chunking, embedding, and verbatim grounding
```

Completion criteria:

```text
>= 15 real 定錨 reports uploaded from the local corpus folder, batch-extracted
(one ExtractionRun per file, failures isolated), batch-indexed, and answerable
in Chinese through Ask with citations that link back to source detail.
```

### Week 10 — Thesis End-to-End: Narrative -> Decompose -> Confirm -> Batch Evidence

Status: **not implemented.** The project is paused at the Week 9 baseline. A full
design review on 2026-08-05 settled every open decision and revised two items in
the plan below. A second review on 2026-12-08 (Week 10 v2) added the four items
under "v2 revisions" below. `docs/learning/week-10.md` is the authoritative task
book and carries the decisions plus their reasoning; its §8 is the v2 decision log
and its §7 gives the completion criteria for each stage. The candidate-generation
argument lives in `docs/future-iterations.md` §14.

Two revisions to the Build list below:

```text
1. "batch mapping over all signals x assumptions" is replaced by a named,
   versioned candidate-generation step (retrieval_v1: same node + 1 graph hop,
   union semantic top-30, union same-company signals, capped at 80 per
   assumption). Exhaustive scanning does not scale and makes `missing` less
   honest, not more. Judgment stays one (assumption, signal) pair per call.
2. Per-assumption display uses the five read-time states already implemented in
   thesis_service.derive_assumption_evidence_state, not four. `missing` means
   zero ThesisImpact rows; neutral/unclear-only is `inconclusive_evidence`.
```

v2 revisions (2026-12-08). The work runs in three stages, and stage 3 is
conditional. The Build list below is kept as the original record; where it
conflicts with these items, these items win.

```text
1. Run ledger and trace (stage 1). Each batch mapping writes one PipelineRun,
   implemented as SSOT §8.2 already defines it: a new table with an integer
   primary key like the existing tables, with no change to the SSOT or to any
   existing table. Every LLM and tool call writes a JSONL trace (git-ignored).
   This replaces the Build item "run provenance stays deferred": provenance
   now reaches the run ledger and the trace, although ThesisImpact still has no
   run foreign key. map-evidence becomes resumable steps called by the
   frontend.
2. Measurement of the mapping layer (stage 2). An exhaustive oracle over three
   evaluation assumptions, registered before anything runs, measures candidate
   recall; a 40-60 item human sample checks the judge. This measures Week 10's
   own candidate step. It is not the deferred evaluation track: 20+ golden
   cases, citation coverage, and Prompt v1 -> v2 stay deferred as "Boundaries
   Kept" says.
3. Bounded evidence-search agent (stage 3, conditional). Built only if a
   threshold registered before the oracle runs is met. It runs only on
   assumptions with no evidence or with evidence in one direction, searches
   only the uploaded corpus, and can only nominate signal ids; the same pairwise
   judge stays the only writer.
4. Division of labor. All code, prompts and core logic included, is AI-written
   with its design reasons and counts as final only after the user has read and
   agreed to it. This replaces "user-typed" in the Build list. The user still
   makes the human judgments: choosing the evaluation assumptions and the gate
   threshold, labeling the judge sample, and approving every billed run.
```

Goal:

```text
Upgrade the Week 7 seed-and-script thesis flow into a complete UI workflow:
paste a raw narrative -> AI decomposes it into draft assumptions -> user
confirms -> batch-map the whole corpus -> per-assumption evidence and gaps.
```

Build:

```text
decompose_narrative prompt + tool schema (core AI logic, user-typed)
POST /theses (store raw_narrative, status=draft)
POST /theses/{id}/decompose (explicit provider action, writes draft assumptions)
POST /theses/{id}/confirm (user workflow action only, draft -> confirmed)
POST /theses/{id}/map-evidence: batch mapping over all signals x assumptions,
  reusing the existing single-pair service, duplicate check, and
  application-computed graph_distance, with cost estimation before real runs
Thesis UI: narrative form, decomposition review, evidence + missing-gap report
Honest debt note: decomposition/mapping run provenance stays deferred
```

Completion criteria:

```text
A real 定錨-based narrative pasted in the UI produces confirmed assumptions,
batch evidence mapping completes over the corpus (mock end-to-end; one real
Claude run executed by the user), and thesis detail shows per-assumption
supported / weakened / mixed / missing (read-time derived per the rule in
docs/learning/week-10.md, never stored) with no overall verdict anywhere.
```

### Boundaries Kept

```text
No AI overall thesis verdict (SSOT v0.4 hard boundary)
No web research or external acquisition (future-iterations Iteration 3)
No SSOT schema changes; integer IDs and known schema debt stay as-is
No evaluation expansion in these two weeks (resumes after Week 10:
  20+ golden cases, citation coverage, Prompt v1 -> v2 comparison,
  then the resume XX% numbers and the LinkedIn post)
```

The 2026-12-08 v2 revisions stay inside these boundaries: PipelineRun is a table
the SSOT already defines (revision 1), the mapping-layer measurement is not the
deferred evaluation track (revision 2), and the agent searches only the uploaded
corpus and writes nothing (revision 3).

### Deferred P1 Decisions Discovered During Week 9 (2026-08-03)

```text
SourceDocument version identity: stable URLs can hide later document editions;
  choose URL + published_at, content hash, or a snapshot policy in a future
  SSOT design review.
Canonical ExtractionRun: multiple models can persist traceable signals, but
  production reads need one explicitly selected run to prevent duplicate or
  conflicting signals.
```

Detailed problem statements and candidate designs live in
`docs/future-iterations.md` §13. Neither item changes the Week 9-10 scope or
authorizes a schema change.

### Sequencing Decisions (2026-07-28)

```text
1. Resume numbers are DOWN-SCOPED to current reality immediately and upgraded
   only after each milestone is verified in the repo. Never written
   aspirationally for later backfill. See docs/resume-bullets.md for the
   current true bullets and the upgrade path.

2. The Week 9 corpus target for the resume claim is 30+ real documents
   (>= 15 is enough to validate the pipeline; 30+ unlocks the bullet-1 number).

3. Week 11 (evaluation track: 20+ golden cases, citation coverage metric,
   Prompt v1 -> v2 comparison) is NOT scheduled as a committed week. The user
   prioritizes interview prep (LeetCode) after Week 10 and will pick up
   Week 11 and the future-iterations items incrementally as future work.

4. User-simulation review (2026-07-28) confirmed the functional-MVP scope:
   nothing is added to Weeks 9-10 except surfacing the map-evidence result
   summary in the Week 10 UI (a near-zero-cost weak notification: "this batch
   changed assumptions X/Y"). Four experience-layer gaps discovered by the
   simulation are recorded in docs/future-iterations.md §12.
```

---

## 11. Agent Operating Rules

Future agents working on this project must follow these rules.

### Rule 1 — Read This Plan First

Before making changes, read:

```text
docs/PROJECT_PLAN.md
README.md
current task file or issue
```

### Rule 2 — Work on One Small Unit at a Time

Do not build multiple major features at once.

Each task should be scoped as one of:

```text
one endpoint
one model
one service
one UI page
one prompt
one evaluation function
one documentation update
```

### Rule 3 — Prioritize Core AI Workflow

When there is a choice, prioritize:

```text
extraction
graph context
RAG
citation
evaluation
```

over:

```text
auth
payment
complex UI
crawler
deployment optimization
```

### Rule 4 — Explain Learning Points

Because the user is learning by building, every completed task should include:

```text
What was built
Why it matters
What concept the user should understand
What files changed
How to test it
```

### Rule 5 — Do Not Hide Core AI Logic

Agents may generate boilerplate, but core AI logic must be readable and documented.

Core logic includes:

```text
signal schema
evidence_level / evidence_directness / salience / impact_weight / graph_distance definitions
extraction prompt
graph expansion
retrieval context construction
citation logic
evaluation comparison
```

### Rule 6 — Use Real Data Only

No fake investment facts.

For placeholder development, use clearly labeled mock data.  
For resume/demo data, use real public sources.

### Rule 7 — No Investment Advice

The app should classify thesis impact, not provide buy/sell advice.

Use terms like:

```text
support
weaken
neutral
unclear
confidence
missing information
```

Avoid:

```text
buy
sell
target price
stop loss
must buy
guaranteed
```

### Rule 8 — Keep Provider Abstraction

Do not call Claude directly everywhere.

Use provider classes so the system can later switch to OpenAI-compatible or lower-cost models.

### Rule 9 — Update Docs After Major Features

After each major feature, update the relevant docs:

```text
docs/data-model.md
docs/ai-pipeline.md
docs/rag-design.md
docs/evaluation.md
docs/architecture.md
```

### Rule 10 — Keep MVP Lean

Do not add new frameworks unless there is a clear reason.

Avoid early:

```text
LangChain
LangGraph
Neo4j
Pinecone
Redis
Full auth
Payment
Large crawlers
```

---

## 12. Interview Story

The user should be able to explain this project like this:

> I built an AI Supply Chain Radar platform for AI infrastructure research. The system uses a PostgreSQL-based supply-chain knowledge graph to represent companies, upstream/downstream nodes, and company exposure. It uses Claude to extract structured business signals from real financial and industry documents. Then it uses graph-guided RAG to answer company-specific questions with broader supply-chain context and source citations. I also built an evaluation dashboard to measure extraction accuracy, citation coverage, and failure cases.

### Key Technical Highlights

```text
Python FastAPI backend
PostgreSQL + pgvector
SQL-based supply-chain knowledge graph
Claude structured extraction
Pydantic validation
Graph-guided RAG
Source citations
Confidence and missing-information handling
Evaluation dashboard
Next.js frontend
```

### Resume Bullets Draft

```text
Built AI Supply Chain Radar, a full-stack AI research platform that transforms real financial and industry documents into structured supply-chain intelligence.

Designed a PostgreSQL-based supply-chain knowledge graph connecting companies, AI infrastructure nodes, upstream/downstream relationships, and investment theses.

Implemented a Python FastAPI backend with Claude API and Pydantic validation to extract structured demand, capacity, margin, inventory, and customer-order signals from unstructured documents.

Built graph-guided RAG using pgvector to expand retrieval beyond single-company documents through supply-chain relationships and generate source-grounded answers with citations.

Created an evaluation dashboard to measure extraction accuracy, citation coverage, and failure cases for LLM outputs.
```

---

## 13. Non-goals

The MVP should not attempt to solve:

```text
Stock price prediction
Trading signals
Buy/sell recommendations
Portfolio optimization
All-market scanning
Real-time news monitoring
Paid financial data integration
Advanced charting
Full commercial SaaS features
```

These may be considered later, but they are not needed for a resume-ready AI application project.

---

## 14. Completion Definition

The project is resume-ready when it can demonstrate:

```text
1. A user can add a real source document.
2. Claude can extract structured supply-chain signals.
3. Signals are stored in PostgreSQL.
4. Companies and supply-chain nodes are connected through a SQL graph.
5. A user can ask a company-specific question.
6. The system expands context using the graph.
7. The RAG answer includes citations, confidence, and missing information.
8. An evaluation dashboard shows at least 20 test cases.
9. The README explains architecture and tradeoffs.
10. A 3–5 minute demo can clearly show product value and technical depth.
```

Status correction (2026-08-05): **item 8 is NOT met.** Runs 7/8 contain five
golden cases, not 20. Expanding to 20+ belongs to the deferred evaluation track,
so item 8 is an open item. `docs/resume-bullets.md` bullet 3 deliberately does
not claim a case count, so the resume itself is unaffected. Item 10 (demo) is
also not yet recorded, though `docs/demo-script.md` exists.

### Post-Week 8 Functional-MVP Addendum (2026-07-28)

The Week 1-8 checklist above is complete except items 8 and 10 (see the status
correction above), but the project is only a functional MVP when it also
demonstrates, on real subscription research notes:

```text
11. A user can batch-upload many real 定錨 reports and run one-click batch
    extraction and indexing with per-file failure isolation.
12. Ask answers Chinese questions over that real corpus with citations.
13. A user can paste a raw narrative, review and confirm AI-decomposed
    assumptions, and batch-map the corpus to them.
14. Thesis detail shows per-assumption supported / weakened / mixed / missing
    (read-time derived, rule in docs/learning/week-10.md) — still with no AI
    overall verdict.
15. No copyrighted full text is tracked in git; the public repo carries only
    short attributed excerpts and metadata.
```

Accuracy quality is explicitly NOT part of this functional definition; it is
addressed by the deferred evaluation track (20+ cases, citation coverage,
Prompt v1 -> v2) after Week 10.

---

## 15. First Task Recommendation

The first task should be:

```text
Build the Claude structured extraction prototype.
```

Input:

```text
One real AI supply-chain source document
```

Output:

```text
Validated ExtractedSignal JSON
```

Do not start with authentication, crawler, or full UI.

First vertical slice:

```text
real source text
→ Claude prompt
→ Pydantic validation
→ extracted signal JSON
```

This gives the fastest proof that the project has real AI value.
