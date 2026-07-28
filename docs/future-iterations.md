# AI Supply Chain Radar — Post-Week 8 Future Iteration Notes

> [!CAUTION]
> **本文件只是提前規劃與討論紀錄。**
>
> **目前 MVP 不應使用或實作本文件提出的設計。**
>
> **This document is advance planning and discussion notes only.**
>
> **The current MVP must not implement the designs proposed here.**
>
> The authoritative MVP scope remains:
>
> - `AI_SUPPLY_CHAIN_RADAR_DATA_MODEL_V0_3.md` (content is v0.4)
> - `AI_SUPPLY_CHAIN_RADAR_PROJECT_PLAN .md`
> - the current Week 7 and Week 8 learning plans
>
> Do not use this document to add fields, tables, agents, web research, monitoring,
> or other scope to the MVP. Any proposal below requires a separate post-Week 8
> design review and an explicit SSOT update before implementation.

## 1. Why This Document Exists

This document records product and architecture ideas discussed during Week 7 so
they are not lost, while protecting the current MVP from scope creep.

The discussion explored:

- Whether a generic graph-guided RAG app can remain differentiated as frontier
  AI products gain web search and agentic research capabilities.
- How the product could evolve from a one-time answer generator into a
  persistent evidence system for Taiwan's AI supply chain.
- How assumptions could eventually be proposed by AI, confirmed by a user, and
  tracked over time.
- How public-web research could enter the existing source and signal pipeline.
- Whether the fixed Ask pipeline should eventually become agentic.
- Which Week 7 components are durable foundations and which are temporary
  learning scaffolding.
- Why completing the Week 7 engineering checklist does not by itself validate a
  real research product: the persisted sample mapping is a mock fixture, the
  corpus is manually selected, and no external counterevidence search occurs.
- How one bounded Micron-earnings-to-Taiwan-supply-chain case could test the
  future product loop after Week 8 without generating an overall verdict.

These are post-Week 8 possibilities, not current requirements.

### 1.1 Product Concern Raised During MVP Review

The product owner raised an explicit concern:

> Without external web / filing evidence acquisition and at least one real,
> bounded end-to-end research case, the current simple sample is difficult to
> describe as a genuine product MVP.

The current implementation proves useful engineering components:

```text
structured extraction
persistence
closed-corpus RAG
citations
evaluation infrastructure
thesis-impact mapping
missing-evidence reporting
```

It does not yet prove that the product can independently investigate a real
supply-chain theory:

```text
the corpus is manually selected in advance
the persisted sample ThesisImpact is produced by a mock fixture
the real-provider smoke test maps one preselected signal
no external primary-source acquisition occurs
no systematic counterevidence search occurs
no period-over-period evidence update occurs
no complete real-world research case has been evaluated
```

For honest positioning, distinguish:

```text
current stage:
closed-corpus engineering MVP / portfolio integration demo

future product-validation milestone:
one bounded real-world case with external primary sources, supporting and
weakening evidence, source snapshots, run provenance, human review, and explicit
missing-evidence output
```

Web search alone does not solve the concern. The future milestone requires an
inspectable evidence workflow, not merely a model-generated web summary.

This concern does not expand Week 8. It defines a post-Week 8 validation gate
before calling the system a real-world product MVP.

## 2. Product Differentiation Thesis

### 2.1 What Is Not a Durable Advantage

A product whose main flow is:

```text
user asks a financial or supply-chain question
-> AI searches the web
-> AI generates a cited report
```

is at high risk of becoming an AI wrapper.

The following capabilities alone should not be treated as product moats:

```text
web search
reading financial reports
generic multi-source synthesis
cited answers
a chat interface
generic RAG
generic tool calling
an AI-generated knowledge graph
```

Frontier AI products already provide agentic web research and cited multi-source
reports. The future product should use frontier models as replaceable research
engines rather than compete with their general research ability.

### 2.2 Proposed Long-Term Positioning

Avoid positioning the product as:

> An AI that answers Taiwan supply-chain questions.

Possible long-term positioning:

> A persistent evidence system that tracks, challenges, and revisits assumptions
> about Taiwan's AI supply chain across reporting periods.

The product should eventually be able to answer questions that require durable,
versioned state:

```text
What did the user believe before the latest earnings release?
What evidence changed this quarter?
Which assumptions received new supporting or weakening evidence?
Which supply-chain link remains unverified?
Which statement came directly from a company?
Which part of the transmission path is an inference?
Did the expected observable outcome occur within the stated horizon?
Where did an earlier research assumption fail?
```

The differentiated asset would be the accumulated, reviewed domain state:

```text
source-backed Taiwan supply-chain relationships
normalized English and Chinese entities
historical evidence and claim mappings
period-over-period changes
human corrections and evaluation cases
prospective assumptions and later observable outcomes
```

## 3. Verification Has Multiple Meanings

The future product must not claim that AI can prove an investment thesis is true.
It can provide several narrower and more defensible kinds of verification.

### 3.1 Evidence Integrity

The system can check:

```text
whether a source exists
whether evidence_text is grounded in the stored source
when the source was published and retrieved
whether the source is primary, secondary, tertiary, weak, or unknown
whether a citation points to the evidence actually used
whether the same evidence was accidentally counted more than once
```

Current foundations include:

```text
SourceDocument
ExtractedSignal
evidence_text grounding
evidence_level
evidence_directness
ExtractionRun
PromptVersion
```

### 3.2 Reasoning-Path Inspection

The system can expose where a supply-chain inference has support or a gap.

Example:

```text
Micron reports increased HBM demand
-> Micron increases a specific type of capacity or procurement
-> that investment requires a particular equipment or material category
-> a Taiwan company has documented exposure to that category
-> the company receives incremental orders
-> orders convert into revenue or earnings
```

Each step should eventually be distinguished as one of:

```text
observed fact
company statement
documented relationship
model inference
missing evidence
```

This makes a causal narrative inspectable. It still does not prove causality.

### 3.3 Prospective Outcome Validation

A stronger future workflow would save an assumption before its expected outcome
is known.

Example:

```text
Assumption created in 2026 Q1:
Micron's HBM-related capex will contribute to additional orders for Taiwan
equipment supplier X within two quarters.
```

The system could later compare the assumption with observable evidence:

```text
Did Micron execute the expected capex?
Did supplier X report related orders, backlog, revenue, or customer activity?
Did the expected evidence appear within the stated horizon?
Which link in the original reasoning path remained unsupported?
Did contrary evidence appear?
```

This would reduce hindsight bias and narrative drift. It would validate whether
observable outcomes matched a previously recorded assumption, not prove that one
company caused another company's result.

## 4. Example Future Research Case

The discussion used this example:

```text
How does Micron's latest financial report affect Taiwan's supply chain?
```

This is broader than a directional investment thesis. It may be better modeled
in the future as a `ResearchCase`.

Possible decomposition:

```text
ResearchCase:
Micron FY2026 Q3 earnings impact on Taiwan's AI supply chain

Claims:
1. Micron's HBM demand is increasing.
2. Micron is increasing relevant capacity or procurement.
3. That spending requires particular equipment, packaging, or materials.
4. Specific Taiwan companies have documented exposure.
5. The exposure can produce an observable operating impact within a stated horizon.
```

This example requires more than a single support or weaken label. It requires
source provenance, temporal scope, a supply-chain path, and explicit missing links.

## 5. Possible Long-Term Domain Model

### 5.1 Current MVP Model

```text
InvestmentThesis
-> ThesisAssumption
-> ThesisImpact
-> ExtractedSignal
-> SourceDocument
```

This is an appropriate MVP model and should be implemented as defined by the SSOT.

### 5.2 Possible Post-MVP Evolution

After Week 8, the concepts might evolve toward:

```text
ResearchCase
-> Claim
-> ClaimRelation
-> ClaimEvidence
-> ExtractedSignal
-> SourceDocument
```

Possible conceptual mappings:

| MVP concept | Possible future concept |
|---|---|
| `InvestmentThesis` | A claim collection within a `ResearchCase` |
| `ThesisAssumption` | `Claim` |
| `ThesisImpact` | `ClaimEvidence` |
| `ExtractedSignal` | Structured observation or event |
| `graph_distance` | A source-backed evidence path |

This is not approval to rename tables or add fields during the MVP.

### 5.3 Claim Relationships

The MVP treats assumptions as a flat list. A future claim graph might express:

```text
depends_on
causes
requires
contradicts
refines
```

Example:

```text
HBM demand increases
    -> requires
Micron increases relevant capacity
    -> depends_on
Taiwan supplier has documented exposure
    -> required before
Incremental orders are attributed to the demand change
```

### 5.4 Evidence Paths

The MVP `graph_distance` enum is useful but deliberately coarse:

```text
direct
one_hop
multi_hop
unclear
```

A future version may need the actual path used:

```text
Micron
-> HBM
-> advanced packaging
-> packaging equipment
-> Taiwan supplier X
```

Each edge should be source-backed where possible. Two multi-hop paths should not
be treated as equally reliable merely because they have the same hop count.

## 6. Future Web Research

Future web research should extend source acquisition rather than bypass the
evidence model.

Preferred flow:

```text
Claim or assumption
-> generate research queries
-> search filings, company sources, and the web
-> select relevant source material
-> create SourceDocument
-> extract and ground ExtractedSignal
-> resolve company and node entities
-> map signal to claim or assumption
-> report evidence and gaps
```

Possible source adapters:

```text
manual source entry
SEC filings
company investor relations sites
Taiwan public disclosures
earnings-call transcripts
licensed news or research providers
public web search
```

The source adapter may change; the evidence pipeline should remain consistent.

Avoid this future anti-pattern:

```text
agent searches several pages
-> agent directly writes a final thesis judgment
-> evidence exists only inside the model context window
```

## 7. Future Agentic Ask

### 7.1 Fixed Pipeline Today

The current Ask flow is controlled by application code:

```text
detect company
-> expand company graph
-> retrieve a fixed number of chunks
-> build context
-> generate and validate a cited answer
```

This fixed pipeline is predictable, testable, and suitable for the MVP.

### 7.2 Possible Bounded Agentic Flow

A future agent could receive read-only tools such as:

```text
resolve_entities
get_company_graph
search_chunks
get_signals
get_source_document
get_assumption_evidence
find_evidence_gaps
```

The model could decide:

```text
which tool to call first
what query to use
whether to investigate another company or node
whether a missing link requires another retrieval round
when enough evidence has been collected to answer
```

Conceptual example:

```text
question about Micron HBM capex
-> get Micron graph context
-> search Micron report chunks
-> identify missing Taiwan supplier evidence
-> query relevant Taiwan company signals
-> inspect the original source for a candidate exposure
-> return a cited answer and explicitly report the remaining gap
```

### 7.3 What Becomes a Tool

Existing domain capabilities may later be wrapped as tools:

| Current capability | Possible future tool |
|---|---|
| entity detection | `resolve_entities` |
| graph service | `get_company_graph` |
| pgvector retrieval | `search_chunks` |
| signal queries | `get_signals` |
| source lookup | `get_source_document` |
| missing-evidence query | `find_evidence_gaps` |

The preferred layering is:

```text
route / script / agent tool adapter
-> shared domain service
-> database, graph, or retrieval layer
```

An agent tool should wrap a tested service rather than reimplement its logic.

### 7.4 What Must Not Become Agent-Controlled

The following remain application guardrails:

```text
Pydantic validation
SQLAlchemy models and database constraints
evidence grounding
permissions
run tracking
tool argument validation
cost, token, time, and iteration budgets
canonical persistence rules
```

Write operations require stricter controls than read tools. A future agent may
propose a candidate claim-evidence mapping, but it should not freely write
canonical evidence without validation and an explicit acceptance policy or human
review.

### 7.5 Hybrid Is Preferred

Do not assume every future Ask request needs an agent.

```text
simple direct lookup
-> fixed pipeline

complex comparison, multi-hop research, or evidence-gap investigation
-> bounded agentic workflow

agent failure or budget exhaustion
-> fixed-pipeline fallback or explicit incomplete result
```

Agentic operation is an implementation technique, not product differentiation by
itself.

## 8. How Week 7 Maps to the Future

### 8.1 Durable Foundations

| Week 7 component | Future role |
|---|---|
| `InvestmentThesis` | Persistent research narrative or precursor to `ResearchCase` |
| `ThesisAssumption` | Testable claim |
| `ThesisImpact` | Evidence-to-claim mapping |
| support/weaken/neutral/unclear | Stance of one evidence item toward one claim |
| missing-evidence report | Evidence-gap detection |
| no overall thesis verdict | Durable product boundary |
| Pydantic enum validation | Stable data contract |
| PromptVersion and run tracking | Reproducibility |
| EvaluationCase/Run/Result | Domain evaluation infrastructure |

### 8.2 Scaffolding That May Be Replaced

```text
the initial five golden cases
exact-match-only metrics
hard-coded sample thesis data
seed scripts used only for development
manual-only workflows
integer IDs retained for the current learning codebase
```

The infrastructure and concepts remain useful even if these specific artifacts
are replaced.

### 8.3 Future Gaps Not Covered by Week 7

Week 7 does not implement:

```text
assumption-decomposition provenance and revision history
ThesisImpact mapping prompt/model/run provenance
ResearchCase
claim dependency graphs
source-backed full evidence paths
web research
counterevidence acquisition
continuous ingestion and monitoring
period-over-period earnings deltas
temporal validity of claims and evidence
prospective outcome tracking
one bounded real-world product validation case
provisional AI mappings and human review
ResearchRun and ToolCall trace
fixed-versus-agentic routing
agentic retrieval evaluation
```

These omissions are intentional for the MVP.

## 9. Possible Post-Week 8 Iteration Order

The exact roadmap requires a future design review. A reasonable sequence discussed
was:

### Iteration 1 — Review Product Evidence and Update the SSOT

Before implementing new tables or fields, review the gap between the Week 7
fixture flow and a real research workflow:

```text
the current persisted ThesisImpact was produced by a mock fixture
the real-provider mapping smoke test was not persisted
ThesisImpact does not currently identify its mapping prompt/model/run provenance
sources are manually selected before the mapping starts
the system does not actively search for counterevidence
```

The design review must decide:

```text
how to distinguish fixture, human-reviewed, and AI-generated mappings
how a ThesisImpact links to prompt/model/run provenance
how a research run records its evidence request and completion state
how source snapshots, retrieval dates, and deduplication are represented
how human review and mapping revisions are preserved
```

Any persistence change requires an authoritative data-model revision first.
Do not add convenient fields directly to `ThesisImpact`.

### Iteration 2 — Complete Known Hardening

```text
CompanyAlias-backed entity resolution
node resolution
graph relation_type enum cleanup
rerun Prompt v1
Prompt v2
controlled model comparison
```

This sequence is already deferred by the current evaluation plan.

### Iteration 3 — Add Trusted Web and Filing Acquisition

Build deterministic acquisition tools before asking an agent to orchestrate
research:

```text
trusted-source search
SEC / company-filing adapters
company investor-relations adapters
Taiwan MOPS / company-disclosure adapters where appropriate
source snapshot and retrieval timestamp
content hash and deduplication
primary-source preference
structured extraction through the existing pipeline
```

Acquisition is not itself validation. It supplies traceable evidence that can be
mapped to assumptions as support, weaken, neutral, unclear, or missing.

### Iteration 4 — Run One Bounded Real-World Product Validation Case

Use one explicit research case before attempting continuous monitoring:

```text
Micron earnings
-> write the Taiwan supply-chain assumptions before researching the outcome
-> define what supporting and weakening evidence would look like
-> acquire Micron filing / earnings / IR primary sources
-> acquire relevant Taiwan-company primary disclosures
-> snapshot and deduplicate the sources
-> extract signals
-> resolve companies and nodes
-> map each signal to one assumption
-> show supporting, weakening, inconclusive, and missing evidence
-> preserve source and run provenance
-> stop without an overall thesis verdict
```

The goal is not to prove that a predetermined Micron theory is correct. The goal
is to test whether the product can maintain an inspectable evidence record and
surface where the proposed transmission path lacks evidence.

### Iteration 5 — Evaluate Acquisition and Thesis Mapping

The current five cases evaluate extraction only and are not enough to validate
the future research workflow.

Add separate, human-reviewed evaluation material for:

```text
source relevance
source provenance and snapshot correctness
support / weaken / neutral / unclear mapping
impact_weight
evidence-gap detection
counterevidence retrieval
mapping reason groundedness
```

Keep extraction evaluation and thesis-mapping evaluation distinct. Expand to at
least 20 representative cases before making comparative model or prompt claims.

### Iteration 6 — Add Source-Backed Graph Traversal

```text
define directed versus undirected traversal semantics
define an allowlist of traversable relation types
set a maximum traversal depth
add cycle-safe bounded BFS
return the actual node and edge path, not only multi_hop
include edge evidence and confidence in the path trace
add direct, one-hop, multi-hop, no-path, and cycle test cases
recompute or backfill existing ThesisImpact.graph_distance values
```

This work must happen after entity and node resolution plus graph relation cleanup,
and before agentic research depends on graph-path tools.

### Iteration 7 — Strengthen the Evidence Ledger and Time Model

```text
human review of assumption decomposition
reviewed claim-evidence mappings
better evidence-gap categories
time-aware research snapshots
period-over-period signal changes
prospective outcome tracking
```

Record assumptions before outcomes are known, define observable evidence and a
time horizon, and later show where the original transmission path held or failed.

### Iteration 8 — Add Bounded Agentic Research

Only add agentic orchestration after acquisition, graph, mapping, and provenance
work as stable tools:

```text
wrap stable services as tools
add ResearchRun and tool-call trace
set iteration, latency, and cost limits
keep the fixed pipeline as a baseline and fallback
evaluate retrieval coverage, grounding, and evidence-gap detection
```

The agent may decide which approved tool to call next. It must not bypass source
snapshotting, Pydantic validation, run provenance, or the no-overall-verdict
boundary.

### Parallel Performance Track — Evaluate Prompt Caching

Prompt caching is a post-Week 8 performance experiment, not an approved MVP
feature or a prerequisite for real-world product validation. Do not add caching
only to claim that the project uses it.

Prerequisites:

```text
complete the Week 8 product integration
establish a repeated workload with a stable reusable prompt prefix
expand the evaluation dataset to at least 20 representative cases
keep model, prompt version, parameters, and cases fixed
separate stable instructions from per-request dynamic input
track provider usage fields for cache writes, cache reads, and uncached input
```

Run a controlled comparison:

```text
baseline run with prompt caching disabled
versus
run with the provider's short-duration prompt cache enabled
```

Measure:

```text
cache creation tokens
cache read tokens
uncached input tokens
total and estimated input cost
total latency
p50 and p95 latency
evaluation accuracy and failure cases
cache hit rate and invalidation causes
```

Adoption criteria:

```text
use actual measurements, not theoretical provider savings
confirm that evaluation quality does not regress
keep vendor-specific cache controls inside provider implementations
keep domain services provider-agnostic
retain the uncached path for comparison and troubleshooting
adopt caching only when cost or latency improves meaningfully
```

Resume value comes from a reproducible benchmark and measured result. Merely
adding a cache-control parameter is not a meaningful project differentiator.

### Later Option — Consider a General Claim–Evidence Graph

Only consider this after real product usage demonstrates that flat assumptions and
`ThesisImpact` cannot represent the required research paths.

## 10. Guardrails for Future Agents and Contributors

Until Week 8 is complete:

```text
Do not add future fields or tables from this document.
Do not replace the fixed Ask pipeline with an agent.
Do not add web research or monitoring.
Do not rename thesis models to generic claim models.
Do not add an AI-generated overall thesis verdict.
Do not restart deferred entity-resolution work.
```

After Week 8:

```text
Treat each section as a proposal, not a requirement.
Start with observed failure cases and user workflow needs.
Update the authoritative data model before schema changes.
Keep source traceability and evidence grounding mandatory.
Evaluate new agentic behavior against the fixed baseline.
Prefer bounded, inspectable workflows over unrestricted autonomy.
Keep frontier AI providers replaceable.
```

## 11. External Capability Context

The discussion was informed by the fact that frontier AI products already offer
agentic multi-source research and citations:

- [OpenAI Deep Research](https://openai.com/index/introducing-deep-research/)
- [Claude Research](https://support.anthropic.com/en/articles/11088861-using-research-on-claude-ai)
- [Gemini Deep Research](https://blog.google/innovation-and-ai/technology/developers-tools/deep-research-agent-gemini-api/)

These links are context for future product positioning. They do not change the
current MVP implementation plan.

## 12. User-Simulation Findings (2026-07-28)

A persona simulation (Taiwan semi-professional retail investor who subscribes
to 定錨產業筆記, reads filings, and tracks a PCB/wet-process-equipment thesis)
was run against the Week 9-10 functional-MVP scope. The durable findings:

### 12.1 Roadmap Blind Spots (not previously written anywhere)

```text
1. Evidence-table export / sharing
   Retail users who post and discuss want to take the per-assumption evidence
   table with them. Also a free distribution channel for the portfolio demo.

2. Holdings-first entry point
   The data model's first-class citizen is the thesis; the user's mental model
   starts from "my holdings". One holding can relate to several theses.
   UserWatchlist (P2) exists in the SSOT but has no link to InvestmentThesis.

3. Expiry-driven revalidation UX
   Assumptions with deadlines ("capacity x1.5 by end of 2026") should carry a
   due date and enter a "needs revalidation" queue when due. Iteration 7 has
   the concept (prospective outcome tracking) but this concrete UX was never
   specified.

4. Notification / monitoring has no owning iteration
   §8.3 mentions monitoring, but no iteration commits to it. A weak version is
   nearly free and lands in Week 10: after map-evidence, show "this batch
   changed the state of assumptions X and Y". A real push/monitoring channel
   should be slotted around Iteration 7.
```

### 12.2 Priority Insight from the Simulation

```text
The simulated user asks for web verification (Iteration 3), but the
highest-value capabilities for them are period-over-period comparison and
proactive counterevidence search (Iterations 4/7). When post-MVP work resumes,
weigh these ahead of raw acquisition breadth.

Position sizing stays out of scope permanently: the product reports evidence
state CHANGES (supported -> challenged, missing lists, evidence levels); the
sizing decision belongs to the user. This is both the SSOT reliability
boundary and the no-investment-advice rule.
```
