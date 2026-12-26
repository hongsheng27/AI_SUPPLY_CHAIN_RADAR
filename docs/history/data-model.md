# AI Supply Chain Radar — Data Model v0.3

> Purpose: This document defines the first stable schema design for **AI Supply Chain Radar**.  
> Future agents must read this file before creating database models, Pydantic schemas, prompts, extraction outputs, RAG logic, or evaluation logic.  
> This schema is designed for learn-by-building. It is not final forever, but it should be stable enough for the first MVP.

---
## 0. Changelog (v0.3 → v0.4)

Product reframed to narrative validation. Two schema-level consequences:

```text
1. InvestmentThesis now stores the user's raw narrative and a workflow lifecycle status
   (draft / confirmed / archived). This status is a USER workflow state, NOT an AI verdict.

2. Deliberate non-field: there is NO AI-computed "overall thesis verdict"
   (no supported/weakening/contradicted column). The support/weaken picture is DERIVED
   at read time from the ThesisImpact rows attached to each assumption — never written
   by the LLM as a synthesized judgment. This keeps the AI on tasks it is reliable at
   (decompose, map one signal to one assumption, report missing evidence) and off the
   multi-evidence synthesis it is weak at.
```

All v0.3 tables are unchanged except InvestmentThesis below. Nothing on the
extraction layer (SourceDocument, ExtractionRun, ExtractedSignal, PromptVersion) changes.

## 0. Changelog (v0.2 → v0.3)

This revision fixes three consistency problems that would otherwise surface during RAG and evaluation:

```text
1. Thesis-relative fields moved off ExtractedSignal.
   - impact_weight and graph distance depend on WHICH thesis you ask about,
     so they now live on ThesisImpact, not on the (thesis-agnostic) signal.
   - ExtractedSignal keeps a thesis-agnostic `salience` for ranking before any thesis exists.
   - evidence_directness is redefined as "relative to the signal's own company/node".

2. Evaluation results separated from evaluation cases.
   - EvaluationCase now holds ONLY the immutable golden answer (expected_*).
   - New EvaluationResult table holds actual_* per (case, run), so prompt v1 vs v2
     can be compared on the same fixed cases without overwriting each other.

3. Per-signal subjective scores use enums, not floats.
   - confidence becomes a confidence_level enum (high/medium/low/unknown),
     consistent with the "avoid 0.73" rule. Floats remain only for aggregate metrics.
```

Core principle introduced: separate **intrinsic** signal properties (objective at extraction time) from **relational** judgments (only meaningful relative to a thesis/viewpoint, often computed from the graph).

---

## 1. Design Goals

AI Supply Chain Radar is not a generic stock chatbot.

It is a supply-chain-aware AI research system that converts real documents into structured intelligence.

The data model must support:

```text
1. Real source documents
2. Company and alias resolution
3. Supply-chain graph
4. LLM structured extraction
5. Evidence quality and impact weighting
6. Graph-guided RAG
7. Thesis impact tracking
8. Evaluation and prompt iteration
```

The schema should make it possible to answer:

```text
What company is this signal about?
Which supply-chain node does it affect?
How reliable is the source?
Is the evidence direct or indirect?
How important is this signal for thesis judgment?
Which source supports this answer?
Which prompt/model produced this extraction?
Was the AI output correct during evaluation?
```

---

## 2. Naming Rules

### Backend / Database Naming

Use snake_case for database columns and Python fields.

Example:

```text
source_document_id
evidence_level
impact_weight
created_at
```

### Frontend Naming

Frontend may convert to camelCase if needed.

Example:

```text
sourceDocumentId
evidenceLevel
impactWeight
createdAt
```

### Enum Style

For MVP, use string enums.

Do not use complex numeric scoring in v0.3.

Good:

```text
primary
secondary
high
medium
direct
indirect
```

Avoid (for subjective per-signal judgments like confidence, evidence quality, salience, impact):

```text
0.73
score_87
strongly_support_92
```

Floats are still fine for aggregate evaluation metrics (e.g. accuracy, citation coverage in `EvaluationRun.metrics`).

---

## 3. MVP Priority Levels

Each table is marked with a priority.

```text
P0 = required for core MVP
P1 = strongly recommended for resume-quality MVP
P2 = can be added after core workflow works
```

Do not build P2 before P0 is working.

---

## 4. Core Tables Overview

### P0 Tables

```text
Company
CompanyAlias
SupplyChainNode
CompanyNodeExposure
SupplyChainNodeRelation
SourceDocument
DocumentChunk
ExtractedSignal
ExtractionRun
PromptVersion
```

### P1 Tables

```text
InvestmentThesis
ThesisAssumption
ThesisImpact
EvaluationCase
EvaluationRun
EvaluationResult
```

### P2 Tables

```text
WeeklyReport
PipelineRun
UserWatchlist
ThemeWatchlist
```

MVP can start as a single-user system. Auth is not needed for v0.3.

---

## 5. Enums

### source_type

Used by `SourceDocument`.

```text
news
financial_report
earnings_call
investor_presentation
monthly_revenue
industry_report
sec_filing
company_press_release
manual_note
other
unknown
```

### document_language

```text
zh_tw
zh_cn
en
ja
other
unknown
```

### source_region

```text
taiwan
us
china
global
other
unknown
```

### signal_type

Used by `ExtractedSignal`.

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
revenue_growth
revenue_decline
pricing_power
pricing_pressure
supply_shortage
supply_normalization
unknown
```

### sentiment

Used by `ExtractedSignal`.

```text
positive
negative
neutral
mixed
unknown
```

### confidence_level

How confident the AI is that the extraction itself is correct. Used by `ExtractedSignal`, graph edges, and `ThesisImpact`.

```text
high
medium
low
unknown
```

### evidence_level

Source quality.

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

### evidence_directness

How directly the evidence relates to **the signal's own company/node**, decided at extraction time. Distance to a *thesis* is a separate, graph-derived concept (`graph_distance` on `ThesisImpact`).

```text
direct
indirect
contextual
unclear
```

Definitions:

```text
direct:
Evidence explicitly discusses this company or supply-chain node.

indirect:
Evidence discusses an upstream, downstream, customer, supplier, or peer that affects this company/node.

contextual:
Evidence is useful background but does not directly concern this company/node.

unclear:
The relationship is unclear.
```

### impact_weight

Importance of a signal **for a specific thesis**. Used by `ThesisImpact` (not stored on `ExtractedSignal`, because the same signal can matter differently for different theses).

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

### salience

How material a signal is **on its own terms**, independent of any thesis. Used by `ExtractedSignal` for RAG ranking and weekly-report ranking before a thesis is involved.

```text
high
medium
low
unknown
```

Definitions:

```text
high:
A major, market-moving development on its own (e.g. a large capex change, a major order shift).

medium:
Noteworthy but not decisive.

low:
Minor or routine background.

unknown:
Materiality cannot be determined.
```

`salience` is used for pre-thesis ranking only. It must NOT be interpreted as investment importance or buy/sell relevance.

### graph_distance

How many supply-chain graph hops separate the signal's subject from the thesis subject. Used by `ThesisImpact`, computed from the graph — not freely chosen by the LLM.

```text
direct
one_hop
multi_hop
unclear
```

Definitions:

```text
direct:
The signal's company/node IS the thesis subject.

one_hop:
Connected through a single supplier/customer/upstream/downstream edge.

multi_hop:
Connected through two or more edges.

unclear:
No known graph path.
```

### time_horizon

Optional but recommended for `ExtractedSignal`.

```text
short_term
medium_term
long_term
unknown
```

Definitions:

```text
short_term:
Likely relevant within weeks to one quarter.

medium_term:
Likely relevant across one to four quarters.

long_term:
Likely relevant over multiple years.

unknown:
Time horizon cannot be determined.
```

### relation_type

Used by graph relationship tables.

```text
supplier_to
customer_of
upstream_of
downstream_of
peer_of
exposed_to
depends_on
benefits_from
risk_from
related_to
unknown
```

### thesis_impact

Used by `ThesisImpact`.

```text
support
weaken
neutral
unclear
```

### thesis_status

Workflow lifecycle of a thesis. NOT an AI judgment of support/weaken.

```text
draft       # narrative captured, AI decomposition done, not yet confirmed by user
confirmed   # user reviewed the decomposition and confirmed the thesis for tracking
archived    # no longer tracked
```

### evaluation_result

```text
pass
fail
partial
not_evaluated
```

### run_status

```text
pending
running
success
failed
cancelled
```

---

## 6. P0 Tables

---

## 6.1 Company

Represents a company.

Priority: P0

### Fields

```text
id: uuid, primary key
ticker: string, nullable
exchange: string, nullable
name: string, required
name_en: string, nullable
country: string, nullable
industry: string, nullable
description: text, nullable
website: string, nullable
created_at: datetime
updated_at: datetime
```

### Notes

A company may have many aliases.

Do not rely on only one company name because LLM output may use:

```text
台積電
TSMC
Taiwan Semiconductor Manufacturing Company
2330
TSM
```

### Relationships

```text
Company 1 — many CompanyAlias
Company 1 — many CompanyNodeExposure
Company 1 — many ExtractedSignal
```

---

## 6.2 CompanyAlias

Stores alternative names for entity resolution.

Priority: P0

### Fields

```text
id: uuid, primary key
company_id: uuid, foreign key -> Company.id
alias: string, required
alias_type: string, nullable
language: document_language, nullable
created_at: datetime
updated_at: datetime
```

### alias_type examples

```text
ticker
english_name
chinese_name
abbreviation
brand_name
legal_name
```

### Example

```text
Company: TSMC

Aliases:
台積電
TSMC
Taiwan Semiconductor Manufacturing Company
2330
TSM
```

### Why this matters

Entity resolution will affect:

```text
LLM extraction
RAG retrieval
Company detection
Graph-guided context expansion
Evaluation
```

---

## 6.3 SupplyChainNode

Represents an industry layer or supply-chain concept.

Priority: P0

### Fields

```text
id: uuid, primary key
name: string, required
category: string, nullable
description: text, nullable
created_at: datetime
updated_at: datetime
```

### MVP Seed Nodes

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

---

## 6.4 CompanyNodeExposure

Connects a company to a supply-chain node.

Priority: P0

### Fields

```text
id: uuid, primary key
company_id: uuid, foreign key -> Company.id
node_id: uuid, foreign key -> SupplyChainNode.id
exposure_type: relation_type, required
description: text, nullable
confidence_level: confidence_level, nullable
source_document_id: uuid, nullable, foreign key -> SourceDocument.id
evidence_text: text, nullable
created_at: datetime
updated_at: datetime
```

### Example

```text
Company: Unimicron
Node: ABF Substrate
Exposure type: exposed_to
Description: Unimicron has exposure to ABF substrate demand related to advanced packaging and AI chips.
```

### Notes

This edge should eventually be source-backed.

For the initial seed data, it is acceptable to manually create edges, but the edge should be marked with source evidence as soon as real sources are added.

---

## 6.5 SupplyChainNodeRelation

Represents upstream/downstream node relationships.

Priority: P0

### Fields

```text
id: uuid, primary key
from_node_id: uuid, foreign key -> SupplyChainNode.id
to_node_id: uuid, foreign key -> SupplyChainNode.id
relation_type: relation_type, required
description: text, nullable
confidence_level: confidence_level, nullable
source_document_id: uuid, nullable, foreign key -> SourceDocument.id
evidence_text: text, nullable
created_at: datetime
updated_at: datetime
```

### Example

```text
CSP Capex → AI Chip Demand
AI Chip Demand → Advanced Node
Advanced Node → CoWoS / Advanced Packaging
CoWoS / Advanced Packaging → ABF Substrate
PCB / CCL → AI Server ODM
AI Server ODM → Power / Cooling
```

### Why this matters

This table enables graph-guided RAG.

When a user asks about one company, the system can expand context through the graph.

---

## 6.6 SourceDocument

Stores real source material.

Priority: P0

### Fields

```text
id: uuid, primary key
title: string, required
url: string, nullable
source_name: string, nullable
source_type: source_type, required
published_at: datetime, nullable
retrieved_at: datetime, nullable
language: document_language, default unknown
region: source_region, default unknown
raw_text: text, nullable
selected_text: text, nullable
summary: text, nullable
content_hash: string, nullable
license_note: text, nullable
related_company_id: uuid, nullable, foreign key -> Company.id
related_node_id: uuid, nullable, foreign key -> SupplyChainNode.id
created_at: datetime
updated_at: datetime
```

### raw_text vs selected_text

Use `raw_text` when legally and practically acceptable.

Use `selected_text` when only storing a short excerpt is safer.

For public GitHub demos, avoid storing full copyrighted articles unless clearly allowed.

### content_hash

Used to detect duplicate sources.

### Why this matters

Source quality and traceability are critical.

Every answer should be grounded in source documents.

---

## 6.7 DocumentChunk

Stores chunks for vector retrieval.

Priority: P0

### Fields

```text
id: uuid, primary key
source_document_id: uuid, foreign key -> SourceDocument.id
content: text, required
chunk_index: integer, required
embedding: vector, nullable
metadata: json, nullable
created_at: datetime
```

### metadata examples

```json
{
  "company_ids": ["..."],
  "node_ids": ["..."],
  "source_type": "earnings_call",
  "published_at": "2026-06-01"
}
```

### Notes

Do not store embeddings before the chunking strategy is implemented.

For MVP:

```text
simple chunking is enough
semantic chunking can come later
```

---

## 6.8 PromptVersion

Tracks prompt changes.

Priority: P0

### Fields

```text
id: uuid, primary key
name: string, required
version: string, required
task_type: string, required
prompt_text: text, required
model_provider: string, nullable
model_name: string, nullable
created_at: datetime
updated_at: datetime
```

### task_type examples

```text
signal_extraction
rag_answer
weekly_report
thesis_impact
evaluation
```

### Why this matters

Prompt versioning is necessary because extraction behavior will change over time.

Without this table, evaluation results become hard to compare.

---

## 6.9 ExtractionRun

Tracks each LLM extraction run.

Priority: P0

### Fields

```text
id: uuid, primary key
source_document_id: uuid, foreign key -> SourceDocument.id
prompt_version_id: uuid, nullable, foreign key -> PromptVersion.id
model_provider: string, required
model_name: string, required
input_token_count: integer, nullable
output_token_count: integer, nullable
status: run_status, required
raw_output: json, nullable
error_message: text, nullable
created_at: datetime
updated_at: datetime
```

### Relationships

```text
ExtractionRun 1 — many ExtractedSignal
```

### Why this matters

This allows you to know:

```text
Which model produced the signal?
Which prompt version was used?
What raw output did the LLM return?
Did the run fail?
```

---

## 6.10 ExtractedSignal

Stores structured AI outputs.

Priority: P0

### Fields

```text
id: uuid, primary key
extraction_run_id: uuid, nullable, foreign key -> ExtractionRun.id
source_document_id: uuid, foreign key -> SourceDocument.id
company_id: uuid, nullable, foreign key -> Company.id
node_id: uuid, nullable, foreign key -> SupplyChainNode.id

signal_type: signal_type, required
sentiment: sentiment, required
summary: text, required
confidence_level: confidence_level, nullable

evidence_level: evidence_level, required
evidence_directness: evidence_directness, required
salience: salience, required
time_horizon: time_horizon, default unknown

evidence_text: text, nullable
created_at: datetime
updated_at: datetime
```

### Important Distinctions

```text
confidence_level:
How confident the AI is that the extraction is correct.

evidence_level:
How strong or reliable the source is.

evidence_directness:
How directly the evidence relates to the signal's own company/node.

salience:
How material the signal is on its own terms (thesis-agnostic).
```

Thesis-relative judgments (`impact_weight`, `graph_distance`, support/weaken) are NOT stored here. They live on `ThesisImpact`, because the same signal can matter differently for different theses.

### Example

```json
{
  "company": "TSMC",
  "supply_chain_node": "CoWoS / Advanced Packaging",
  "signal_type": "capacity_expansion",
  "sentiment": "positive",
  "summary": "TSMC is expanding CoWoS capacity to support AI demand.",
  "confidence_level": "high",
  "evidence_level": "primary",
  "evidence_directness": "direct",
  "salience": "high",
  "time_horizon": "medium_term",
  "evidence_text": "..."
}
```

### MVP Rule

Use enums for evidence and impact.

Do not create complex weighted formulas in v0.3.

---

## 7. P1 Tables

---

## 7.1 InvestmentThesis

Represents a thesis being monitored.

Priority: P1

### Fields

```text
id: uuid, primary key
title: string, required
description: text, nullable
related_node_id: uuid, nullable, foreign key -> SupplyChainNode.id
created_at: datetime
updated_at: datetime
raw_narrative: text, nullable          # the user's original rough narrative, pre-decomposition
status: thesis_status, default draft    # workflow lifecycle ONLY, not an AI support verdict
```

### Example

```text
Title:
AI server demand will increase high-layer-count PCB demand.

Description:
The thesis assumes that AI server growth increases PCB complexity and value per server, benefiting companies exposed to high-end PCB and CCL.
```

---

## 7.2 ThesisAssumption

Breaks a thesis into testable assumptions.

Priority: P1

### Fields

```text
id: uuid, primary key
thesis_id: uuid, foreign key -> InvestmentThesis.id
description: text, required
related_node_id: uuid, nullable, foreign key -> SupplyChainNode.id
importance: impact_weight, default medium
created_at: datetime
updated_at: datetime
```

### Example

```text
Thesis:
AI server demand will increase high-layer-count PCB demand.

Assumptions:
- CSP capex remains strong.
- AI server shipments continue to grow.
- PCB layer count and material requirements increase.
- PCB suppliers improve utilization.
```

### Why this matters

This prevents the product from being a vague summary tool.

The system can classify whether new signals support or weaken specific assumptions.

> v0.4: the per-assumption support/weaken/missing picture is DERIVED from the
> ThesisImpact rows pointing at this assumption (>=1 support and 0 weaken looks
> supported; 0 ThesisImpact rows = missing evidence). It is NOT stored as an
> AI-written verdict column on the assumption.
> This derivation is computed in a read-time service/query, NOT cached as a
> column. Do not add a status column to ThesisAssumption.

---

## 7.3 ThesisImpact

Links extracted signals to thesis impact.

Priority: P1

### Fields

```text
id: uuid, primary key
thesis_id: uuid, foreign key -> InvestmentThesis.id
assumption_id: uuid, nullable, foreign key -> ThesisAssumption.id
signal_id: uuid, foreign key -> ExtractedSignal.id
impact: thesis_impact, required
impact_weight: impact_weight, required
graph_distance: graph_distance, default unclear
reason: text, nullable
confidence_level: confidence_level, nullable
created_at: datetime
updated_at: datetime
```

### Example

```text
Signal:
CSP capex increase

Thesis impact:
support

Reason:
CSP capex is a core upstream driver of AI server demand.
```

### Notes

Thesis-relative judgments live here, not on `ExtractedSignal`:

```text
impact_weight:  importance of this signal FOR THIS thesis
graph_distance: supply-chain hops from the signal subject to the thesis subject (computed from the graph)
impact:         support / weaken / neutral / unclear
```

The same `ExtractedSignal` can produce several `ThesisImpact` rows — one per thesis — each with its own `impact_weight` and `graph_distance`.

---

## 7.4 EvaluationCase

Stores human-labeled test cases.

Priority: P1

### Fields

```text
id: uuid, primary key
source_document_id: uuid, nullable, foreign key -> SourceDocument.id
input_text: text, required

expected_company_id: uuid, nullable, foreign key -> Company.id
expected_node_id: uuid, nullable, foreign key -> SupplyChainNode.id
expected_signal_type: signal_type, nullable
expected_sentiment: sentiment, nullable
expected_evidence_level: evidence_level, nullable
expected_evidence_directness: evidence_directness, nullable
expected_salience: salience, nullable

notes: text, nullable
created_at: datetime
updated_at: datetime
```

### Notes

`EvaluationCase` holds ONLY the immutable golden answer (`expected_*`). Actual model outputs for each run are stored in `EvaluationResult` (§7.6), so the same case can be scored across many prompt versions without overwriting.

### Why this matters

Evaluation is a resume differentiator.

It proves the system is not just an AI wrapper.

---

## 7.5 EvaluationRun

Tracks a batch evaluation.

Priority: P1

### Fields

```text
id: uuid, primary key
prompt_version_id: uuid, nullable, foreign key -> PromptVersion.id
model_provider: string, required
model_name: string, required
total_cases: integer, default 0
passed_cases: integer, default 0
failed_cases: integer, default 0
partial_cases: integer, default 0
metrics: json, nullable
created_at: datetime
updated_at: datetime
```

### metrics example

```json
{
  "company_accuracy": 0.85,
  "node_accuracy": 0.75,
  "signal_type_accuracy": 0.70,
  "sentiment_accuracy": 0.80,
  "citation_coverage": 0.90
}
```

---

## 7.6 EvaluationResult

Stores one model output for one case in one run.

Priority: P1

### Fields

```text
id: uuid, primary key
evaluation_case_id: uuid, foreign key -> EvaluationCase.id
evaluation_run_id: uuid, foreign key -> EvaluationRun.id

actual_company_id: uuid, nullable, foreign key -> Company.id
actual_node_id: uuid, nullable, foreign key -> SupplyChainNode.id
actual_signal_type: signal_type, nullable
actual_sentiment: sentiment, nullable
actual_evidence_level: evidence_level, nullable
actual_evidence_directness: evidence_directness, nullable
actual_salience: salience, nullable

result: evaluation_result, default not_evaluated
notes: text, nullable
created_at: datetime
```

### Unique constraint

```text
(evaluation_case_id, evaluation_run_id) should be unique.
```

### Why this matters

Keeping actual results separate from the golden `EvaluationCase` lets you compare prompt v1 vs v2 (and model A vs B) on the same fixed cases. If actual results lived on the case row, each new run would overwrite the last and prompt versioning would be pointless.

---

## 8. P2 Tables

---

## 8.1 WeeklyReport

Generated weekly research report.

Priority: P2

### Fields

```text
id: uuid, primary key
title: string, required
start_date: date, required
end_date: date, required
summary: text, nullable
content: text, required
created_at: datetime
updated_at: datetime
```

### Notes

WeeklyReport should be generated after:

```text
SourceDocument
ExtractedSignal
ThesisImpact
RAG citation logic
```

are stable.

---

## 8.2 PipelineRun

Tracks larger workflows.

Priority: P2

### Fields

```text
id: uuid, primary key
run_type: string, required
status: run_status, required
started_at: datetime, nullable
ended_at: datetime, nullable
metadata: json, nullable
error_message: text, nullable
created_at: datetime
updated_at: datetime
```

### run_type examples

```text
source_ingestion
extraction_batch
embedding_batch
weekly_report_generation
evaluation_batch
```

---

## 8.3 UserWatchlist

Optional future user feature.

Priority: P2

### Fields

```text
id: uuid, primary key
company_id: uuid, foreign key -> Company.id
note: text, nullable
created_at: datetime
updated_at: datetime
```

No auth is required in MVP.

---

## 8.4 ThemeWatchlist

Optional future theme tracking.

Priority: P2

### Fields

```text
id: uuid, primary key
node_id: uuid, foreign key -> SupplyChainNode.id
note: text, nullable
created_at: datetime
updated_at: datetime
```

---

## 9. Recommended MVP Build Order

Do not build the schema all at once if it slows learning.

Use this order:

### Step 1 — Extraction Prototype

Implement:

```text
PromptVersion
SourceDocument
ExtractionRun
ExtractedSignal
```

Goal:

```text
Real source text → Claude → validated ExtractedSignal JSON
```

### Step 2 — Store Signals

Add DB storage and simple API.

### Step 3 — Add Company and Node Graph

Implement:

```text
Company
CompanyAlias
SupplyChainNode
CompanyNodeExposure
SupplyChainNodeRelation
```

Goal:

```text
Given a company, return supply-chain context.
```

### Step 4 — Add DocumentChunk and pgvector

Goal:

```text
Query → relevant source chunks
```

### Step 5 — Add Graph-guided RAG

Goal:

```text
Question → company detection → graph expansion → retrieval → cited answer
```

### Step 6 — Add Evaluation

Implement:

```text
EvaluationCase
EvaluationRun
EvaluationResult
```

Goal:

```text
Show extraction accuracy and failure cases.
```

### Step 7 — Add Thesis and Weekly Report

Implement:

```text
InvestmentThesis
ThesisAssumption
ThesisImpact
WeeklyReport
```

Goal:

```text
Thesis status and weekly research report.
```

---

## 10. Migration Risk Notes

These are fields that are harder to change later.

Think carefully before removing or renaming them:

```text
CompanyAlias.alias
SourceDocument.url
SourceDocument.source_type
SourceDocument.published_at
SourceDocument.content_hash
ExtractedSignal.signal_type
ExtractedSignal.evidence_level
ExtractedSignal.evidence_directness
ExtractedSignal.salience
ThesisImpact.impact_weight
ThesisImpact.graph_distance
ExtractionRun.prompt_version_id
ExtractionRun.model_name
DocumentChunk.source_document_id
```

### Why

These fields affect:

```text
entity resolution
deduplication
evaluation
RAG citation
prompt comparison
model comparison
weekly report ranking
```

---

## 11. Agent Rules for Schema Work

Future agents must follow these rules.

### Rule 1 — Do Not Add Random Fields

If adding a field, explain:

```text
Why it is needed
Which feature uses it
Whether it is P0/P1/P2
Whether it affects extraction, RAG, evaluation, or report generation
```

### Rule 2 — Preserve Pydantic Validation

All enum-like fields must use Pydantic validation.

Do not accept arbitrary strings for:

```text
signal_type
sentiment
confidence_level
evidence_level
evidence_directness
salience
impact_weight
graph_distance
time_horizon
thesis_impact
evaluation_result
```

### Rule 3 — Do Not Skip Run Tracking

For AI outputs, always track:

```text
model_provider
model_name
prompt_version
raw_output
status
error_message
```

### Rule 4 — Keep Extraction Output Explainable

Every extracted signal should have:

```text
summary
evidence_text
confidence
evidence_level
evidence_directness
salience
```

Thesis-relative explainability (`impact_weight`, `graph_distance`, `reason`) belongs on each `ThesisImpact` row.

### Rule 5 — No Complex Scores in MVP

Do not implement complex scoring formulas yet.

Use enums and explanations.

### Rule 6 — Keep Source Traceability

Every answer and signal should be traceable back to `SourceDocument`.

### Rule 7 — Make Learning Visible

When implementing schema-related work, explain to the user:

```text
What table was added
Why it exists
How it supports the AI pipeline
How to test it
```

---

## 12. Open Questions for Future Iteration

These do not block MVP.

```text
Should Company and SupplyChainNode later become a unified Entity table?
Should graph relationships move to a generic Edge table later?
Should source reliability be stored on SourceDocument in addition to ExtractedSignal?
Should we support multiple extracted signals per source section?
Should we add sentence-level citation spans?
Should weekly report generation use only ExtractedSignal or also raw chunks?
Should user feedback update evaluation cases?
```

For v0.3, keep the schema simple and explicit.

---

## 13. Final v0.3 Recommendation

Start with these tables first:

```text
SourceDocument
PromptVersion
ExtractionRun
ExtractedSignal
Company
CompanyAlias
SupplyChainNode
CompanyNodeExposure
SupplyChainNodeRelation
```

Then add:

```text
DocumentChunk
EvaluationCase
EvaluationRun
EvaluationResult
```

Then add:

```text
InvestmentThesis
ThesisAssumption
ThesisImpact
WeeklyReport
```

This order supports learn-by-building while keeping the architecture clean.
