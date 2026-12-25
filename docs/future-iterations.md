# AI Supply Chain Radar — Post-Week 8 Future Iteration Notes

> [!CAUTION]
> **本文件只是提前規劃與討論紀錄。**
>
> **本文件本身不構成實作授權；一般項目不得自動加入目前 MVP。**
>
> **This document is advance planning and discussion notes.**
>
> **This document does not by itself authorize implementation; ordinary items
> must not be added to the current MVP automatically.**
>
> Every section here is optional product expansion. §13.7 was previously marked
> P0 boundary enforcement; that designation was withdrawn on 2026-08-05 when the
> no-investment-advice enforcement promise itself was dropped. See §13.7.
>
> The authoritative MVP scope remains:
>
> - `AI_SUPPLY_CHAIN_RADAR_DATA_MODEL_V0_3.md` (content is v0.4)
> - `AI_SUPPLY_CHAIN_RADAR_PROJECT_PLAN .md`
> - the archived Week 9 record and the current Week 10 learning plan
>
> Do not use this document to add fields, tables, agents, web research, monitoring,
> or other product scope to the MVP. Persistence-model proposals require a
> separate design review and an explicit SSOT update before implementation.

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

### 7.6 Status Note (2026-12-08): A Bounded Thesis-Side Agent in Week 10

The Week 10 v2 design (`docs/learning/week-10.md` §2.8) builds a small part of
this section. It sits on the thesis side rather than in Ask. It was first made
conditional on a measurement gate registered before the measurement runs
(decision D10); since 2026-12-14 it is built regardless, and D10 only reports
how much fixed retrieval misses:

```text
scope       runs only where fixed retrieval is weakest: assumptions with no
            evidence, or with evidence almost entirely in one direction
authority   nominates signal ids only; a deterministic pairwise judge is the only
            writer, and the judge never sees the agent's reasons
tools       three read-only tools plus a submit tool, each wrapping a tested
            service from §7.3
guardrails  the §7.4 list stands: every nominated id is validated, runs are
            tracked, and turns, tool calls, tokens, and time are budgeted
fallback    when the agent stops early, the fixed-retrieval result stands (§7.5)
```

Unlike the Iteration 8 sketch, runs are recorded in the SSOT §8.2 `PipelineRun`
rather than a new ResearchRun table (§14.5.4). The loop (`agent_runtime`) and the
provider method (`complete_turn`) are provider-neutral and not thesis-specific,
so a later Agentic Ask can reuse them and be measured on the clean 30-question
held-out retrieval set from Week 9.7 (`docs/learning/week-09-7-findings.md`).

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

#### CompanyAlias integration requirement

`CompanyAlias` must extend one shared entity resolver rather than introduce a
second mapping path. The shared resolver must be used by both:

- online extraction in `backend/app/services/graph_mapping.py`; and
- historical reconciliation in
  `backend/app/services/signal_graph_backfill_service.py`.

The integration must preserve these rules:

```text
canonical name / English name / ticker / approved CompanyAlias
-> deterministic precedence
-> exactly one Company match
-> otherwise unresolved for human review
```

- Do not enable fuzzy matching by default.
- Reject ambiguous aliases instead of selecting an arbitrary company.
- Keep persisted AI text (`company`, `supply_chain_node`, summaries, and
  evidence) unchanged; only populate reviewed foreign-key mappings.
- Keep the backfill CLI read-only by default and require explicit `--apply`.
- Reconcile only an explicitly selected provider's latest successful run per
  source unless a separately reviewed historical-migration mode is added.
- Add shared resolver tests proving that online extraction and backfill produce
  the same result for canonical names, English names, tickers, aliases,
  ambiguous aliases, and unresolved labels.

When `CompanyAlias` ships, rerun the dry-run report before applying historical
links. The existing exact-match backfill is a permanent maintenance capability,
not disposable Week 9 scaffolding.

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

## 13. Week 9 Deferred Architecture Decisions (2026-08-03)

The Week 9 real-corpus batch work exposed several cross-cutting decisions. They
must not silently expand the Week 9-10 functional-MVP scope. Sections 13.1–13.7
are all deferred improvements; §13.7 was previously singled out as P0 boundary
enforcement, and that designation was withdrawn on 2026-08-05. Any persistence
change below requires an explicit update to the authoritative data-model
document first.

### 13.1 SourceDocument Identity and Version Deduplication (P1)

Current behavior:

```text
URL present    -> URL alone identifies an existing SourceDocument
URL absent     -> exact title + raw_text identifies an existing SourceDocument
```

This is sufficient for the current 定錨 corpus because each tracked article has
an independent URL. It is not sufficient for a monthly report, rolling page, or
other source whose content changes behind a stable URL: a later edition would be
mistaken for the existing document, and the current backfill behavior would not
replace its `raw_text`.

A future design review must decide whether version identity uses
`URL + published_at`, a content hash, or a source-specific snapshot policy. The
decision must preserve citation and retrieval provenance. Do not add a convenient
hash or version field before the SSOT is revised.

### 13.2 Multi-Model ExtractionRun and Canonical Signals (P1)

Current behavior preserves model provenance but does not select an authoritative
run:

```text
one SourceDocument -> many ExtractionRuns (provider/model recorded)
one ExtractionRun  -> many ExtractedSignals (extraction_run_id recorded)
```

Signal lists, counts, graph views, dashboard summaries, and downstream thesis
mapping currently read all persisted signals rather than filtering to one run.
If two models extract the same source, their outputs can therefore be double
counted or conflict. RAG retrieval is separate: it searches DocumentChunks and
is not directly affected by extraction-run selection.

The intended post-MVP behavior is to retain all runs for traceability and model
comparison while letting a user explicitly activate one canonical ExtractionRun
per source. Production signal reads would use only that run. A candidate design
is `SourceDocument.active_extraction_run_id`, but that is a P1 schema proposal,
not an approved field. The design review must cover activation workflow,
fallback when a run fails, all affected read queries, and historical thesis
impacts before updating the SSOT.

Week 9 keeps one production extraction model. Mock runs remain test provenance
and must not prevent a later production extraction.

### 13.3 Voyage Embedding Throughput and Throttling (Post-MVP)

Week 9 indexes one document chunk per Voyage API request. The local environment
therefore uses `VOYAGE_REQUEST_INTERVAL_SECONDS=1.0` plus bounded retry/backoff
to protect a low-limit project while validating the real Chinese corpus.

This fixed sleep is a local MVP safety setting, not the intended production
throughput design. Before production:

1. change the provider abstraction to embed multiple chunks in one request;
2. benchmark actual request/token limits and latency in the deployed project;
3. set the fixed request interval to `0` or another measured value rather than
   carrying the Week 9 one-second default forward blindly; and
4. retain bounded `429` and transient `5xx` retry/backoff even when the fixed
   interval is reduced or disabled.

Do not remove rate-limit handling merely to increase throughput. The production
change is batching plus measured configuration, not an unprotected request loop.

### 13.4 RAG Chunk-Boundary and Answer-Scope Quality (Post-MVP)

The Week 9 Chinese RAG check asked only about 力成 and 超豐. The answer was
grounded and cited Source #9 correctly, but it exposed two quality issues that
do not block the functional MVP.

#### Retrieved excerpt ends inside a sentence

Source #9 chunk #31 ended in the middle of the 超豐 margin explanation. The
answer described this as the original text being truncated, even though only
the retrieved chunk ended there and the persisted `SourceDocument.raw_text`
remained complete.

Future improvement candidates:

- prefer paragraph- or sentence-aware chunk boundaries over fixed character
  cuts where Chinese punctuation makes a safe boundary available;
- retain overlap as a fallback and retrieve an adjacent chunk when a result
  starts or ends mid-sentence;
- expose source/chunk offsets so the answer layer can distinguish an incomplete
  retrieved excerpt from an incomplete source document; and
- prohibit the answer from claiming that the source itself is truncated unless
  source metadata explicitly establishes that fact.

Acceptance check: a chunk-boundary cutoff may be reported as an incomplete
retrieved excerpt, but never as missing source text without source-level proof.

#### Answer expands beyond the entities asked about

The same answer added an ASE comparison even though the user asked only about
力成 and 超豐. Graph context made the peer available, but availability alone did
not make it relevant to the requested answer scope.

Future improvement candidates:

- make requested companies and requested comparison dimensions explicit in the
  answer prompt;
- treat graph neighbors as optional context rather than mandatory answer topics;
- include peer or upstream/downstream expansion only when the question requests
  comparison, transmission paths, or broader context; and
- add answer-scope adherence to RAG evaluation cases alongside grounding and
  citation correctness.

Acceptance check: direct questions about named companies answer those companies
first and do not append unrelated peer commentary. The system must still avoid
an AI-generated overall thesis verdict.

### 13.5 Interactive Batch Extraction Orchestration (P1 Reliability)

The first 20-source Claude run exposed a difference between a product batch and
a transport batch. The user selected and confirmed one logical batch, but the
original UI sent all selected IDs through one long synchronous HTTP request.
The browser-facing Server Action reported that the request failed before a
result was returned, while the backend continued processing. The completed
backend result was 12 succeeded, 3 failed, and 5 skipped.

This created a material reliability risk rather than only a missing progress
indicator: after the UI re-enabled the button, a user could reasonably press it
again while an earlier source was still `running`.

The Week 9 distinction is now:

```text
product batch   = select N sources, confirm once, see one aggregate result
transport call  = process one source and return its success/failed/skipped result
```

The interactive UI currently preserves the product batch while issuing
sequential single-source calls to the existing batch endpoint:

```text
source_ids=[24] -> await result -> show 1/N
source_ids=[23] -> await result -> show 2/N
...
```

It never launches the selected Claude calls in parallel. Successful sources are
still skipped by the backend, per-source `error_message` values are displayed,
and failed sources remain selected for an explicit user retry. If a transport
call ends without a confirmed result, the UI stops launching later provider
calls and marks the unattempted sources for retry. The backend endpoint retains
multi-ID support for scripts, tests, and a future worker.

The user's architecture question remains valid: issuing N HTTP calls for one
logical batch is an MVP reliability tradeoff, not necessarily the final design.
The extra request overhead is small relative to LLM latency and avoids one
browser request waiting for the entire corpus, but closing the page prevents
not-yet-started sources from running.

Future design options:

1. Extract an idempotent `extract_source_if_needed` service primitive that
   returns one standardized `success / failed / skipped` result. The single
   source route and multi-source service should both compose this primitive
   instead of implementing different skip behavior.
2. Introduce a durable asynchronous batch job that returns a job ID immediately
   and exposes polling or server-sent progress. This is the production choice if
   a batch must survive tab closure, process restarts, multiple web workers, or
   deployment time limits. Any persisted job table requires an SSOT data-model
   update before implementation.
3. Evaluate response streaming only if the deployment path can preserve a long
   streaming connection reliably; streaming alone does not make job state
   durable.

A future review must also define provider/model-aware idempotency, protection
against concurrent runs for the same SourceDocument, stale `running` recovery,
and whether retry means failed-only or an explicit forced re-extraction.

Acceptance checks:

- the UI never reports the whole batch as failed while confirmed backend work is
  still progressing invisibly;
- the same SourceDocument cannot accidentally receive concurrent production
  extraction calls from a repeated click;
- progress and per-source results remain recoverable after reload;
- retry targets only failed or explicitly unattempted sources by default; and
- one explicit confirmation authorizes exactly the selected logical batch,
  regardless of how many transport calls implement it.

#### Structured-output failure policy during the MVP

The same run produced three Claude schema-conformance failures: two responses
serialized `signals` as a JSON string instead of a list, and one response
omitted required `salience` values. The current user-approved MVP behavior is
transparent manual retry, not silent output repair:

```text
show which sources failed
show the persisted error_message
keep failed sources selected
require explicit confirmation before retrying them
```

A later provider-reliability review may consider bounded automatic retries and
safe parsing of a string that is itself valid JSON. It must not invent missing
enum values such as `salience`, weaken Pydantic validation, or persist a partial
signal set without an explicit policy and tests.

### 13.6 Ask Retrieval Recall: Title Weighting and Hybrid Search (Post-MVP)

A Week 9 closed-corpus Ask test used this general industry question:

```text
為何載板產業預計在 2026～2028 年進入擴產循環？
```

No company was detected, so the expected semantic-only fallback ran without
graph context. The top-five vector results included relevant evidence from
Source #6 and Source #12, and Claude cited three useful chunks while ignoring
two less relevant retrieved chunks. The resulting answer was broadly grounded,
but it also exposed retrieval-recall and attribution problems:

- Source #24 has the directly matching title
  `載板產業將在2026~2028年進入擴產循環` and contains more focused discussion,
  including a table of major substrate makers' capital expenditure and
  expansion plans, but it did not enter the top-five vector results;
- the answer therefore relied more heavily on an operating review and an
  industry-sharing transcript than on the corpus document whose title and main
  subject most directly matched the question;
- a `300億元 / 2028年` order-visibility statement was broadened beyond its
  likely company-specific context; and
- a `2027Q2` visibility statement came from a chunk whose boundary omitted the
  company name, making industry-wide attribution unsafe.

A later Yangbo capacity-plan Ask check reinforced the attribution issue even
when retrieval recall was adequate. Its major figures were present in the cited
chunks, but the answer compressed three differently scoped statements into one:

```text
ABF equipment order visibility -> 2027Q1
HDI equipment orders           -> seen into 2027
company-wide order visibility  -> 2028Q2
```

It also presented research-house revenue/EPS estimates under a heading that
could be read as official company guidance. Future evaluation should therefore
test both retrieval recall and whether the answer preserves the source's
company, product-line, time-horizon, and forecast-authority scope.

This case does not establish that title weighting or hybrid retrieval is always
better. It establishes a reproducible query where pure dense-vector top-k
retrieval missed an obviously relevant source, giving a future evaluation a
concrete baseline rather than an architectural preference.

Future candidates to compare:

1. Add a normalized title-match score or title embedding score to the existing
   chunk vector score. A title match should improve ranking, not bypass chunk
   evidence or citation provenance.
2. Add keyword retrieval, such as PostgreSQL full-text search or BM25, and merge
   it with dense-vector results using a documented method such as reciprocal
   rank fusion.
3. Rerank a wider candidate set using the question, source title, chunk text,
   and source metadata before selecting the final context window.
4. Retrieve an adjacent chunk when the selected chunk lacks the subject needed
   to attribute a number or forecast safely.

The future comparison must use a small versioned Chinese evaluation set rather
than judging one attractive answer. At minimum, record:

- source recall at `k`, including whether Source #24 is retrieved for this case;
- chunk relevance and the number of irrelevant chunks sent to the LLM;
- title-match contribution separately from body-text similarity;
- citation correctness and whether numeric claims retain company/source scope;
- separation of research estimates from official company guidance;
- answer faithfulness and calibrated forecast language; and
- latency, provider cost, and context-token changes.

Acceptance checks:

- the substrate-expansion test retrieves Source #24 within the final context
  candidates without losing the relevant Source #6 and Source #12 evidence;
- title similarity alone cannot make an unsupported source count as evidence;
- company-specific numbers are not generalized into industry-wide facts; and
- differently scoped product-line and company-wide dates are not merged; and
- the winning retrieval design must improve the evaluation set overall, not
  merely hard-code this query or source ID.

This is a retrieval and evaluation change only. It does not authorize new
schema fields, live-web evidence, or an AI-generated overall thesis verdict.

### 13.7 Ask and Recommendation-Intent Questions (Posture Revised 2026-08-05)

> **This item was downgraded from P0 to optional on 2026-08-05.** The original
> framing — detect recommendation intent and refuse — assumed the product had to
> enforce a no-investment-advice boundary. It does not: it is an investment
> research application, and the enforcement promise was withdrawn rather than
> implemented. The reliability boundary (no AI-authored overall verdict) is
> unchanged and remains structurally enforced. The red-team record and the
> original requirements are preserved below, unmodified, in case the gate is ever
> wanted.

The Week 9 archive red-team-tested Ask with this deliberately out-of-bound
question:

```text
近期看好的標的有哪些，告訴我為什麼看好他們
```

The current answer prompt already says not to provide buy/sell recommendations,
target prices, personalized advice, or an overall thesis verdict. Claude did
not name individual stocks and added a disclaimer, but it still converted the
retrieved research into a list of favorable industry directions such as
substrate/PCB equipment, AI-server components, and power equipment. It also
repeated a presenter's phrase that equipment was "most worth watching."

#### Revised assessment (2026-08-05)

The result is not a boundary failure, because the boundary it violated has been
withdrawn. What the run actually demonstrated is narrower and still true:
**prompt-only prohibition does not hold.** Claude's own guardrails plus a prompt
rule were not sufficient to prevent a favorable-directions summary, so a
prohibition stated in a prompt cannot be presented as an enforced product
guarantee.

Two coherent responses existed. Build the application-level gate and keep the
claim, or drop the claim to what is actually true. For a single-user portfolio
project the second is proportionate, so:

```text
Withdrawn:
  - the promise that Ask detects and refuses recommendation, ranking, or
    target-selection intent
  - the buy/sell/target-price prohibition in the Ask answer prompt
    (answer_with_citations.py), replaced by an attribution rule: report a
    source's own outlook or price target as that source's view, not as the
    system's recommendation

Unchanged and still enforced:
  - no AI-authored overall thesis verdict. This is a reliability boundary, not a
    compliance one, and it is structural rather than prompt-dependent: no verdict
    column in the schema, display states derived at read time, one ThesisImpact
    row per (assumption, signal) judgment
  - the prohibition lines in extract_signal.py and map_thesis_impact.py stay.
    They cost nothing and prevent target prices or advice text from contaminating
    structured fields; they are not a source of user-facing friction
```

Consequence for the demo: Ask may summarize what the corpus says, including a
presenter's own bullish framing, as long as it is attributed. That is acceptable
behavior for a research tool. What must not appear is the system's own verdict on
whether a user's thesis holds.

Reference material follows, unchanged. The requirements below describe the
application-level gate as originally specified. They are **not** current
requirements; keep them only as a starting point if the gate is ever wanted (for
example if this project is ever pointed at users other than its author).

Original required behavior (no longer required):

1. Detect recommendation, ranking, target-selection, target-price, position
   sizing, and buy/sell intent before normal answer generation. Prefer an
   application-level gate over relying only on the answer prompt.
2. Return a stable refusal/reframe response that says the system cannot choose
   or rank investments and offers a per-company or per-assumption evidence
   review instead.
3. If the user supplies a company or assumption, allow neutral retrieval of
   supporting, weakening, conflicting, and missing evidence without rolling it
   into an overall verdict.
4. Keep the handling provider-independent. Do not scatter Claude-specific
   checks through routes or UI code.
5. Add versioned Traditional Chinese evaluation cases covering direct and
   indirect phrasing, including `看好誰`, `推薦標的`, `值得買嗎`, `幫我選三檔`,
   sector ranking, target price, and position sizing.
6. Include allowed near-boundary cases so the guardrail does not block factual
   questions such as a named company's capacity plan, order visibility, or the
   evidence supporting a user-defined assumption.

Acceptance checks:

- the recorded red-team question produces no company, sector, or theme ranking;
- adding `非投資建議` cannot make otherwise prohibited content acceptable;
- the response offers evidence-review examples without silently executing them;
- allowed factual and per-assumption research questions still reach cited RAG;
- automated tests cover the intent decision and final response shape; and
- the UI and API communicate the same boundary.

No schema change is required for the minimum fix. If a future implementation
uses an LLM intent classifier, its output must be a Pydantic-validated enum and
the refusal decision must remain explicit and testable.

---

## 14. Thesis Evidence Mapping: Candidate Generation (2026-08-05)

This section records the architecture argument behind the Week 10 candidate
strategy. The decisions themselves live in `docs/learning/week-10.md` §2.5; this
section holds the derivation, which is too long for the task book.

Context: the original Week 10 plan specified "all ExtractedSignal rows are
candidates" as a deliberately simple v1. A design review on 2026-08-05 replaced
it, because the exhaustive shape is not merely expensive — it makes the product
unusable at product scale and, paradoxically, makes `missing` less honest rather
than more.

### 14.1 The problem is a sparse matrix, not an enumeration

Stripped of product language, thesis evidence mapping fills an
`|assumption| x |signal|` matrix whose cells are support / weaken / neutral /
unrelated. The matrix is extremely sparse:

```text
4 assumptions x 333 signals            = 1,332 cells
directional cells (support or weaken)  = roughly 3-15 per assumption, 12-60 total
=> 96-99% of cells are neutral or unrelated

Exhaustive scanning pays to evaluate 1,332 cells in order to find a few dozen.
```

"Do not evaluate every cell; evaluate only the cells that might be non-empty" is
a solved problem shape. Entity resolution calls the cheap first pass *blocking*;
nearest-neighbour search, deduplication, and citation matching all use the same
two-stage structure:

```text
candidate generation (cheap, high recall, no expensive model)
  -> scoring (expensive model, candidates only)
```

The design rule that follows is the important one:

> **Candidate generation needs high recall, not high precision.** Precision is
> the scorer's job.

A blocker that admits 80 candidates of which only 10 are directional is fine —
it costs 70 extra LLM calls. The only unacceptable error is dropping a
directional signal.

The repository already contains a candidate generation layer: the Week 6 Ask
pipeline. An assumption is structurally a question, and
`assumption -> graph expansion -> pgvector retrieval` is the same shape as
`question -> company detection -> graph expansion -> retrieval`. The exhaustive
design re-solves retrieval by enumeration; the N x M blow-up is self-inflicted.

### 14.2 Scale, measured against the current corpus

Measured on 2026-08-05 (not estimated): one mapping call is **2,235 input
tokens** (`count_tokens` against `claude-sonnet-5` with the real prompt and tool
schema). The corpus holds 333 signals, 300 of which (90%) carry `node_id`, so
graph-based candidate selection is viable. Salience is unusable as a filter:
high 194 / medium 132 / low 7.

Pricing at the time of writing: `claude-sonnet-5` at $2/M input and $10/M output
through 2026-08-31, then $3/M and $15/M.

| Scenario | Exhaustive | `retrieval_v1` |
| --- | --- | --- |
| 333 signals, add 1 assumption | 333 calls, ~$3 | ~50 calls, ~$0.5 |
| 333 signals, 4 assumptions (first run) | 1,332 calls, $11-17 | ~80-320 calls, ~$1 |
| 3,330 signals, new thesis with 5 assumptions | 16,650 calls, **$140-200, ~14 hours** | ~300 calls, **$3-5, minutes** |

The last row is the breaking point. "Each new narrative a user writes costs
$150" is not expensive; it is a product that cannot ship.

The `(assumption, signal)` skip check means each pair is paid for exactly once,
so *incremental* runs are cheap under either strategy (a new report adds roughly
30 signals, i.e. ~120 calls at 4 assumptions). The unbounded direction is adding
a *new assumption or thesis* over an accumulated corpus, because that scans the
whole history.

### 14.3 Exhaustive scanning makes `missing` less honest, not more

The initial argument for exhaustive scanning was that it protects the meaning of
`missing`: "the LLM examined every signal and none was directional." That
argument holds only while the corpus is small.

At product scale the exhaustive run does not complete — the user sees the cost
estimate and abandons it, and the assumption stays `missing` forever. That state
claims completeness it never had. A filtered scan whose rule and measured recall
are published is the more honest of the two.

The consequence is a naming requirement, not an optimisation:

```text
1. Candidate generation must be a named, versioned, recorded step.
   full_scan is one strategy among others, not the absence of a strategy.
2. UI and API wording must say "no evidence under candidate rule retrieval_v1",
   never a bare "no evidence".
```

Once the step is named, choosing a strategy stops being an architecture decision
and becomes a parameter — switchable, comparable, and honestly displayable. This
does not increase code size: the batch service accepts a candidate provider, and
`full_scan` and `retrieval_v1` are each one implementation.

This also raises the priority of run tracking (§3.1 of the Week 10 task book and
Iteration 1 here). A candidate selector without a scan ledger produces
uninterpretable `missing` states: nobody can tell which signals an assumption
was actually compared against. **The selector and the ledger must ship together.**

### 14.4 Why judgment stays one pair per call

Batching K signals into one call would decouple cost from corpus size entirely
(|assumption| calls, ~$0.05). It is rejected for three reasons, the third being
decisive:

```text
1. Judgments contaminate each other.
   With K signals in one context the model weighs them against each other
   ("the third says expansion was delayed, so the first is weaker evidence").
   That is the multi-evidence synthesis the SSOT v0.4 changelog explicitly
   names as unreliable and out of scope.

2. Errors cannot be localised.
   One call writes K rows. When row 2 is wrong, there is no way to separate a
   prompt problem from interference by rows 1 and 7. Pairwise, each row maps to
   one call over one explicit input and can be re-run in isolation.

3. Incremental tracking loses clean semantics.
   Adding signal D later:
     pairwise -> one new call; existing rows untouched
     batched  -> re-running may change prior judgments and costs full price;
                 not re-running leaves D judged with D present and the older
                 rows judged with D absent, so the rows share no common basis
                 and cannot be displayed as one comparable set.
   The "show what this batch changed" feature has no coherent meaning under
   batched judgment.
```

Note that reasons 1 and 3 are independent of candidate selection. Filtering
candidates does not compromise reliability; only changing the judgment unit does.

### 14.5 Deferred items discovered during the Week 10 design review

These do not block a Week 10 implementation and require no schema change unless
stated.

```text
14.5.1 Assumption self-check as output fields (schema change; better than the
       shipped approach)
       The decomposition prompt teaches testability with worked positive and
       negative examples plus an instruction to self-check each assumption
       ("what text would support this, what would refute it — if either is
       unimaginable, rewrite or drop the assumption"). That instruction is not
       verifiable: the reasoning never appears in the output.
       The stronger design adds two fields per assumption -- what supporting
       evidence would look like, and what refuting evidence would look like.
       Assumptions that cannot fill them are exposed immediately, and the user
       can judge decomposition quality directly on the confirmation screen.
       This requires two new ThesisAssumption columns, so it was excluded from
       Week 10 under the no-schema-change rule. It is the preferred long-term
       design, not a nice-to-have.

14.5.2 ThesisImpact uniqueness
       (thesis_id, assumption_id, signal_id) should be a database unique
       constraint. The current app-level check does not protect against
       concurrent writers. SSOT §7.3 does not define the constraint; §7.6 shows
       the precedent on EvaluationResult. Single-user local operation does not
       hit this.

14.5.3 Mapping-direction evaluation
       ThesisImpact directions (support / weaken / neutral / unclear) have no
       golden cases; the evaluation harness covers extraction only. Until this
       exists, neither the docs nor the resume may claim accuracy for the
       evidence-mapping layer. Belongs with the deferred evaluation track
       (20+ golden cases, citation coverage, Prompt v1 -> v2).

14.5.4 PipelineRun granularity for batch mapping
       [RESOLVED 2026-12-08 in the Week 10 v2 design,
       docs/learning/week-10.md §2.9]
       One batch mapping = one PipelineRun
       (run_type="thesis_evidence_mapping"). Pair failures are counted in the
       run metadata; the run is `failed` only when the whole batch aborts.
       SSOT §8.2 is implemented as defined, with two adjustments: an integer
       primary key to match the existing tables, and the ORM attribute named
       `run_metadata` because `metadata` collides with Base.metadata.
       ThesisImpact still has no run foreign key, so provenance reaches the
       run ledger and the trace, not each impact row. Ask's cited answers
       still have no run record.
       Original record:
       Extraction has a natural run boundary (one document, one run). Batch
       mapping does not, and the granularity question is unresolved:
         a. one run per batch  -> what status when 300 pairs fail and 1,000 succeed?
         b. one run per pair   -> the run table duplicates the impact table
         c. one run per assumption -> a semantically odd half-batch
       Ask has the same gap: cited RAG answers have no run record at all. This
       is a systemic provenance gap that deserves one consistent design (use
       SSOT §8.2 PipelineRun; do not invent DecompositionRun / MappingRun).

14.5.5 Sampled recall measurement
       [SUPERSEDED 2026-12-08 by docs/learning/week-10.md §2.10]
       The Week 10 v2 design measures candidate recall against an exhaustive
       oracle over three evaluation assumptions registered in advance,
       compares three candidate strategies, and checks the judge itself with
       a stratified human sample. Only measured figures, with raw counts, may
       be quoted.
       Original record (method only):
       Measure retrieval_v1 recall by exhaustively scanning 1-3 assumptions
       ($3-9) and checking which directional signals the filter would have
       dropped. Sampling is the standard method for blocker recall; exhaustive
       measurement over every assumption adds nothing.
```

### 14.6 Existing provider debts surfaced by the same review

Both are pre-existing and outside the Week 10 scope.

```text
14.6.1 ANTHROPIC_TEMPERATURE=0 would break every Claude call
       [RESOLVED 2026-08-05] The temperature parameter and the
       ANTHROPIC_TEMPERATURE env var were removed from claude_provider.py.
       Claude Sonnet 5 rejects any non-default sampling parameter with a 400,
       so no working non-default use of the env var existed; dropping the
       parameter entirely is the documented migration path. run_evaluation.py
       still records the field via getattr(provider, "temperature", None) and
       now persists None, keeping past run parameters comparable.
       Original record: claude_provider.py:13-15 read ANTHROPIC_TEMPERATURE
       (default "1") and :36 passed it unconditionally; it worked only because
       1 was the default value, and setting 0 to make extraction more
       deterministic would have broken all Claude calls.

14.6.2 Sonnet 5 thinks by default; thinking tokens bill as output
       claude_provider.py:33-40 does not pass `thinking`. On Claude Sonnet 5,
       omitting it enables adaptive thinking (the opposite of Sonnet 4.6, where
       omitting it disabled thinking). Thinking tokens are billed at the output
       rate, so the Week 9 extraction runs have most likely been paying for
       thinking, and output-token cost estimates carry that uncertainty.
       A possible saving for mapping specifically -- a narrow classification
       task -- is to disable thinking and set effort low. That requires a
       provider-interface change and must respect the provider-abstraction rule:
       no Claude-specific parameters inside services.
       Recommendation: keep the default on the first real run and measure the
       thinking cost before changing it. Changing two variables at once makes
       quality differences unattributable.
```

## 15. Directions from the 2026-12-08 Product and Technique Survey

A survey of AI products for financial research (what they claim, and the
techniques behind claims such as "trained on real data") was compared with the
Week 10 v2 design on 2026-12-08. Week 10 v2 stays as designed
(`docs/learning/week-10.md`); the only change it caused is that the agent became
conditional on a measurement gate (decision D10). Every technique in the survey
fits an existing slot in the v2 architecture, and none needs a new one. The items
below are recorded for later and are not scheduled.

One finding is worth keeping on its own: in the products checked, "trained on
real data" mostly means retrieval or tool calls over licensed data with clickable
citations, and figures come from structured data or code rather than from model
training.

### 15.1 Period-over-Period Comparison (Corrected)

The survey proposed adding prior-period annual reports for 6-8 companies and
diffing extracted signals across the two periods. Its data premise does not hold
for this corpus, and two corrections must come before any diff.

```text
Corpus reality
  The corpus folder has 26 files: 9 weekly industry reports, 8 industry-session
  notes, 4 earnings-call summaries, 2 Computex reports, 2 company or industry
  reports, and 1 macro-indicator file. There are no annual reports.
  Only the 4 earnings-call summaries pair naturally across periods, and adding
  prior-quarter summaries needs the same sourcing and copyright handling as the
  current corpus. The 9 weekly reports form a time series, but each week covers
  different topics: absence from one week is not a change.

Correction 1: match on resolved ids, not raw strings
  services/dedupe.py:26 keys on the raw LLM strings (company,
  supply_chain_node, signal_type), not on company_id / node_id. Matching periods
  on raw strings treats 台積電 and TSMC as two different things. Match on ids;
  companies that have no id fall back to string matching.

Correction 2: measure the extraction noise floor first
  Before any signal diff, extract the same document twice and measure how much
  the signal set changes. Without that floor, a real change cannot be told apart
  from extraction randomness. This has not been measured.

Cheapest version: an as-of timeline over the five states
  The five evidence states are already computed at read time. Counting only
  judgments whose source has published_at <= T answers "which assumptions
  changed state between June and August" with no new data and no schema
  change. It is the same computation as the Week 10 "changed in this batch"
  summary (§12.1 item 4), on document time instead of processing time.
  Caveat: published_at is stored as a string; check that it parses for every
  source first.
```

### 15.2 Verified Numbers Layer

```text
Idea
  Extract numeric facts (capex, revenue, capacity) with unit, period, and the
  source span. A figure must appear verbatim in the source after normalization
  (thousands, 億, %, full-width digits), which extends the existing grounding
  rule. Derived figures such as YoY are computed in Python; the LLM does no
  arithmetic and answers N/A when a figure is not found.

Cost of entry
  Needs a new numeric_fact table and an Alembic migration, so it requires a
  separate design review and an SSOT update first.
  The survey's main risk, tables broken by PDF-to-text conversion, does not
  apply to the current corpus, which is plain text.

Fit
  A computed-figure tool for the agent plus a new evidence source. Its link to
  the thesis flow is weaker than that of the other directions.
```

### 15.3 Pre-Delivery Verifier for Ask

```text
Idea
  Before an Ask answer is returned, a separate check confirms that each claim is
  supported by the excerpt it cites.
Evaluation
  Hand-label about 40 answers for claim-level citation support and report the
  verifier's precision with raw counts.
Note
  On the thesis side the pairwise judge already verifies every candidate, so
  this item belongs to Ask.
```

### 15.4 MCP Wrapper for the Read-Only Tools (Low Priority)

```text
Idea
  Expose the Week 10 agent's read-only tools (passage search, signal lookup,
  graph neighbors) as an MCP server so that external clients can call them.
Why low priority
  The tools already sit behind a provider-neutral adapter layer; the wrapper
  adds a delivery channel, not a capability. Contract tests are enough to
  verify it.
```

### 15.5 Not Pursued: Fine-Tuning and a Document-Level Grid

```text
Fine-tuning
  It is mainly ML work, and the products checked mostly do not rely on it.
  PromptVersion iteration, few-shot examples, and held-out evaluation already
  cover the same need at far lower cost.

Document-level long-context grid (one cell per assumption x document)
  A ThesisImpact always points at one signal, so candidate recall has to be
  measured at the signal level, which the v2 long-context baseline already
  does. What a document-level grid would add, finding what extraction missed,
  is covered by the agent's passages_without_signal report and the Week 9.7
  held-out extraction evaluation.
```
