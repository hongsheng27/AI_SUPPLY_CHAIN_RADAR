# AI Pipeline

## Week 1 Vertical Slice

The first pipeline converts one real source excerpt plus source metadata into one validated `ExtractedSignal`.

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

Week 1 uses strict citation grounding:

```text
evidence_text must be an exact contiguous substring of source_text.
```

This catches cases where the model paraphrases, combines multiple quotes, changes punctuation, or normalizes symbols. This is intentionally strict for the first prototype.

## Verified Week 1 Run

The final Week 1 Claude run completed:

```bash
LLM_PROVIDER=claude .venv/bin/python -m backend.scripts.extract_one_signal
```

It produced a valid `ExtractedSignal` and passed both Pydantic validation and evidence grounding.
