from typing import Any

from backend.app.ai.prompts.extract_signal import (
    EXTRACT_SIGNAL_TOOL_NAME,
    build_extract_signal_prompt,
    build_extract_signal_tool,
    cacheable_prefix,
)
from backend.app.ai.providers.base import LLMProvider
from backend.app.schemas.extracted_signal import MultiSignalExtractionResult


def validate_multi_signal_extraction(
    raw_result: dict[str, Any],
) -> MultiSignalExtractionResult:
    return MultiSignalExtractionResult.model_validate(raw_result)


def extract_signals_from_source(
    *,
    source_text: str,
    source_metadata: dict | None = None,
    provider: LLMProvider,
    prompt_template: str | None = None,
) -> MultiSignalExtractionResult:
    """Extract signals from one source text.

    ``prompt_template`` lets a caller pin a recorded ``PromptVersion.prompt_text``
    instead of whatever the code currently authors. The product leaves it unset;
    the evaluation harness sets it so a measurement stays reproducible after the
    template changes.
    """

    raw_result = provider.generate_tool_input(
        prompt=build_extract_signal_prompt(
            source_text=source_text,
            source_metadata=source_metadata,
            template=prompt_template,
        ),
        tool=build_extract_signal_tool(),
        tool_name=EXTRACT_SIGNAL_TOOL_NAME,
        cache_prefix=cacheable_prefix(prompt_template),
    )
    return validate_multi_signal_extraction(raw_result)
