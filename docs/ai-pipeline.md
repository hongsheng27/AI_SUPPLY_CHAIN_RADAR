# AI Pipeline

## Current Week 4 Pipeline

The current pipeline converts a folder of real source excerpts into source-backed,
multi-signal extraction runs.

```text
case folder
-> .txt / .md source files
-> SourceDocument row per file
-> ExtractionRun row per file, status=running
-> provider.generate_tool_input(...)
-> require Claude stop_reason=tool_use
-> MultiSignalExtractionResult Pydantic validation
-> ExtractionRun status=success and raw_output saved
-> evidence_text exact-match grounding
-> same-run dedupe by (company, supply_chain_node, signal_type)
-> exact graph mapping to Company / SupplyChainNode
-> grounded ExtractedSignal rows saved
```

If validation or extraction fails after the run is created:

```text
ExtractionRun status=failed
error_message saved
no ExtractedSignal rows written
```

This keeps failed AI calls traceable without polluting official signal data.

## Provider Completion Integrity

Forced tool use constrains the response shape, but does not by itself prove that
the response completed. A token-limited Claude response can contain partial
tool input and still end with `stop_reason=max_tokens`.

The provider therefore accepts structured extraction only when:

```text
response.stop_reason == "tool_use"
```

`max_tokens` and every other non-`tool_use` reason raise an error. The
`ExtractionRun` is marked failed while preserving input/output token usage and
the error message. `ANTHROPIC_MAX_TOKENS` defaults to `4096`; increasing the
budget reduces truncation risk but does not replace the stop-reason check.

Completion, structure, and evidence are separate boundaries:

```text
stop_reason check
-> Pydantic schema validation
-> evidence_text exact-substring grounding
-> dedupe and graph mapping
-> persist official ExtractedSignal rows
```

Run the local mock pipeline:

```bash
LLM_PROVIDER=mock .venv/bin/python -m backend.scripts.extract_case_folder backend/app/data/sources
```

Run the failure-path check:

```bash
.venv/bin/python -m backend.scripts.extract_case_folder --force-invalid-output backend/app/data/sources
```

The failure-path command is expected to raise a Pydantic validation error. It
should still leave an `ExtractionRun` row with `status=failed` and an
`error_message`.

## Week 1 Vertical Slice

The first pipeline converted one real source excerpt plus source metadata into one validated `ExtractedSignal`.

```text
source text + source metadata
-> build extraction prompt and Claude tool schema
-> provider.generate_tool_input(...)
-> raw tool input dict
-> Pydantic validation
-> evidence_text exact-match validation
-> valid ExtractedSignal JSON
```

Claude tool use constrains the model output shape. Pydantic is still required because backend code should not trust model output until it passes local validation.

The current Claude default model is configured in `ClaudeProvider`.

Provider selection is controlled by environment configuration:

```text
LLM_PROVIDER=mock
LLM_PROVIDER=claude
```

The script does not decide whether to mock the LLM. It asks the provider factory to build the configured provider.

## Source Context

Week 1 uses two input files:

```text
backend/app/data/sources/tsmc_advanced_packaging_2025_excerpt.txt
backend/app/data/sources/tsmc_advanced_packaging_2025_metadata.json
```

`source_text` is the text Claude reads for extraction.  
`source_metadata` provides document context such as title, source name, URL, source type, related company, and related node.

The model may use metadata to identify context such as `company = TSMC`, but `evidence_text` must come from `source_text`.

## Grounding Rule

Week 1 introduced strict citation grounding:

```text
evidence_text must be an exact contiguous substring of source_text.
```

This catches cases where the model paraphrases, combines multiple quotes, changes punctuation, or normalizes symbols. This is intentionally strict for the first prototype.

## Week 4 Grounding and Dedupe

Week 4 moved grounding into `backend/app/services/grounding.py` and dedupe into
`backend/app/services/dedupe.py`.

Grounding rule:

```text
evidence_text must be an exact contiguous substring of source_text.
```

Dedupe rule:

```text
Within the same source/run, keep one signal per
(company, supply_chain_node, signal_type).
```

When duplicate keys occur, the runner keeps the signal with stronger:

```text
salience
then evidence_level
then confidence_level
```

Cross-source duplicates are not deleted because repeated evidence across
independent sources is meaningful research context.

## Week 4 Graph Mapping

The extraction prompt now includes the MVP supply-chain node list so the model
is more likely to emit exact graph node names such as:

```text
CoWoS / Advanced Packaging
Advanced Node
AI Chip Demand
```

The mapping service performs strict exact match only:

```text
company: Company.name / Company.name_en / Company.ticker
node:    SupplyChainNode.name
```

No fuzzy matching, alias lookup, normalization, or LLM second pass is used in
Week 4. If graph mapping fails, the signal can still be saved with
`company_id` / `node_id` as null as long as grounding passed.
