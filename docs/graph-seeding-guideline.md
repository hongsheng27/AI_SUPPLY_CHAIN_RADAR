# Graph Seeding Guideline

## 1. Purpose

This document defines how a human or an independent subagent may propose additions to:

- `Company`
- `SupplyChainNode`
- `CompanyNodeExposure`
- `SupplyChainNodeRelation`

It is a review contract, not permission to change the database autonomously.

Authority order:

1. `AI_SUPPLY_CHAIN_RADAR_DATA_MODEL_V0_3.md` (content version v0.4)
2. `AI_SUPPLY_CHAIN_RADAR_PROJECT_PLAN.md`
3. This guideline
4. Existing seed code

If existing code or stored data conflicts with the data model, report the conflict. Do not copy the conflicting pattern into new data.

## 2. Hard boundaries

- A company is an actor. A supply-chain node is an industry layer, product class, capability, or demand concept.
- A newly observed company does not automatically justify a new node.
- Do not add schema fields while performing graph seeding.
- Do not invent enum values.
- Do not infer an overall investment thesis verdict.
- Exposure and relation proposals must be traceable to a real `SourceDocument`.
- Do not fabricate, paraphrase, or combine evidence excerpts. `evidence_text` must be a verbatim substring of the source.
- Keep provider abstraction intact. Graph seeding does not authorize a Claude or embedding-provider call.
- Do not create temporary alias, fuzzy-match, or normalization logic. `CompanyAlias` remains a deferred feature.
- A subagent may prepare a patch and validation report, but must not execute the seed against the database without explicit user confirmation.

## 3. Entity definitions

### 3.1 Company

`Company` represents one canonical legal or market entity.

A candidate company may be added only when:

1. The source clearly identifies a real company.
2. It is not an alias, abbreviation, translated name, or ticker for an existing company.
3. Its canonical identity can be verified from an authoritative source such as an exchange filing or official investor-relations page.
4. The required seed fields can be populated without guessing.

Canonical identity verification and graph evidence are different:

- Exchange or official corporate information may verify `ticker`, `exchange`, `name`, `name_en`, country, and website.
- A project `SourceDocument` must support any proposed exposure or node relation.

Examples:

```text
國巨                  -> Company
YAGEO                 -> possible alias of 國巨, not a second Company
Passive Components   -> SupplyChainNode, not a Company
```

If identity matching is uncertain, use `defer`. Do not create a probable duplicate.

### 3.2 SupplyChainNode

`SupplyChainNode` represents a reusable industry layer or supply-chain concept.

A candidate node should satisfy all of the following:

1. It is not a company, ticker, one-time event, financial metric, or article-specific phrase.
2. Existing nodes cannot describe it accurately without semantic distortion.
3. It appears across multiple signals, companies, or source documents, or represents a clearly necessary missing layer in the graph.
4. It is stable enough to remain useful beyond the current report.
5. It is inside the AI infrastructure supply-chain product scope.
6. It can participate in at least one meaningful company exposure or node relation.

Prefer `null` over forcing a signal into the nearest allowed node. Consumer-device, automotive, macro-market, or general financial signals may legitimately have no node.

Bad node candidates:

```text
Tesla FY2026 Q2 margin decline   # one event
國巨                              # company
2026 memory price increase       # time-bound signal
```

Potentially valid node candidates:

```text
Memory (DRAM / NAND / NOR)
Semiconductor Packaging & Testing (OSAT)
Passive Components / MLCC
```

Node granularity must be reviewed across the whole current corpus. Do not add a narrow node merely to classify one signal.

#### Direct product-layer convention

For `ExtractedSignal` classification and company exposure mapping, use the company's direct product or service layer as the primary node. Do not use a downstream demand driver merely because the company benefits from it.

Examples:

```text
政美應用提供 CoWoS 檢測設備
Signal node: Semiconductor & Advanced Packaging Equipment
Node relation: Equipment --supplier_to--> CoWoS / Advanced Packaging

禾伸堂的 MLCC 受惠於 800V HVDC
Signal node: Passive Components / MLCC
Node relation: Passive Components / MLCC --supplier_to--> Power / Cooling
```

If one source sentence contains multiple direct product layers, split it into atomic signals when the evidence supports that split. If it cannot be split without inventing or weakening evidence, use `null` or defer classification instead of assigning multiple approximate nodes.

This convention keeps one primary node per signal. Cross-layer effects belong in `SupplyChainNodeRelation`, while a company's participation in multiple layers is represented by multiple `CompanyNodeExposure` records.

### 3.3 CompanyNodeExposure

`CompanyNodeExposure` connects one canonical company to one existing or approved node.

Ask:

> What source-backed relationship does this company have to this supply-chain concept?

Requirements:

1. Both the company and node resolve to canonical records.
2. The node follows the direct product-layer convention above.
3. The relationship is explicit or directly supported by a real `SourceDocument`.
4. The evidence refers to the same company and node relationship.
5. The relation type is a valid SSOT `relation_type`.
6. If the connection is only contextual or ambiguous, defer it.

For broad initial company-to-node coverage, prefer the conservative `exposed_to` value unless the source clearly establishes a more specific allowed relation.

Do not use values such as `manufacturer` or `supplier`; they are not members of the SSOT enum.

### 3.4 SupplyChainNodeRelation

`SupplyChainNodeRelation` connects two nodes and represents reusable supply-chain structure.

A company addition normally does not require a new node relation. Propose a relation only when:

1. Both endpoints are approved nodes.
2. The direction has a clear meaning.
3. The relationship is stable beyond a single company or event.
4. It is supported by a real `SourceDocument`.
5. It improves graph traversal without creating a speculative path.

Example:

```text
Passive Components / MLCC --supplier_to--> AI Server Components
```

Do not use convenient but invalid labels such as `drives`, `requires`, `pulls_through`, or `supplies`.

## 4. Allowed relation types

The SSOT `relation_type` enum is:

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

Every proposed exposure and relation must use exactly one of these values. Before a seed patch is accepted, validate values through the project's Pydantic `RelationType`, not only through string comparison.

## 5. Classification workflow

Process candidates in this order:

```text
Extracted company label
    |
    +-- exact canonical Company exists? ----------> reuse it
    |
    +-- known alias of an existing Company? ------> defer to CompanyAlias
    |
    +-- verified new legal/market entity? --------> propose Company
    |
    +-- otherwise --------------------------------> defer

Observed supply-chain concept
    |
    +-- existing node is semantically exact? -----> reuse it
    |
    +-- outside product scope? --------------------> keep node null
    |
    +-- repeated, stable missing layer? ----------> propose Node
    |
    +-- otherwise --------------------------------> defer

Approved Company + approved Node
    |
    +-- source proves direct participation? ------> propose Exposure
    |
    +-- otherwise --------------------------------> no edge

Approved Node + approved Node
    |
    +-- source proves stable directed structure? -> propose Relation
    |
    +-- otherwise --------------------------------> no edge
```

Classify in dependency order: companies and nodes first, exposures second, relations last.

## 6. Required review manifest

Before editing executable seed data, the subagent must produce a review manifest. These are review fields, not new database schema fields.

```yaml
- candidate_type: company | node | exposure | relation
  observed_label: ""
  canonical_name: ""
  existing_match: null
  proposed_from: null
  proposed_to: null
  relation_type: null
  source_document_id: null
  evidence_text: null
  identity_source: null
  reason: ""
  confidence: high | medium | low
  decision: add | reuse | defer | reject
```

Rules:

- `identity_source` is for canonical company verification.
- `source_document_id` and `evidence_text` are required for exposure and relation proposals.
- `evidence_text` must be checked as an exact substring of the referenced `SourceDocument.raw_text`.
- `medium` and `low` confidence node, exposure, and relation candidates default to `defer`.
- Composite extracted labels such as `Google, 台積電` must be split or rejected during extraction review; they are not canonical companies.

## 7. Subagent deliverables

An independent graph-seeding subagent must return:

1. Corpus audit summary:
   - source documents reviewed
   - extraction runs reviewed
   - signal count
   - existing-node, null-node, and suspicious-node counts
2. Review manifest grouped by company, node, exposure, and relation.
3. Explicit lists of:
   - reused entities
   - proposed additions
   - deferred aliases
   - rejected or out-of-scope concepts
4. Any SSOT/code/database inconsistencies discovered.
5. A proposed seed patch only after the manifest is internally validated.
6. Validation results, without executing the seed.

The report must distinguish observed facts from the subagent's taxonomy inference.

## 8. Validation gates

Before human review:

- Company names are unique.
- `(exchange, ticker)` pairs are unique.
- Every exposure references an existing or proposed company and node.
- Every relation references existing or proposed nodes.
- Every relation type passes Pydantic `RelationType` validation.
- Every evidence excerpt is an exact substring of its `SourceDocument.raw_text`.
- No company label was promoted to a node.
- No alias was added as a second canonical company.
- No new node exists only to avoid a legitimate `null` classification.
- Seed execution and real-provider calls have not occurred.

Automated tests passing does not replace taxonomy review. Tests must specifically cover enum validation and referential integrity of the seed lists.

## 9. Human approval gate

The user reviews, at minimum:

- each new canonical company identity
- each new node name and scope
- each exposure mapping
- each node-relation direction
- every deferred alias decision

Only after explicit approval may the main agent:

1. finalize the executable seed patch
2. run the relevant checks and tests
3. show the exact database change that would occur
4. request confirmation to execute the seed

Database seeding is a separate approval from accepting the classification proposal.

## 10. Known legacy issue

At the time this guideline was introduced, existing seed code and stored graph data included non-SSOT relationship strings such as:

```text
manufacturer
supplier
drives
pulls_through
requires
supplies
```

Do not propagate these values. Their cleanup requires a separately reviewed compatibility and data-migration decision because existing database rows and graph responses may depend on them.
