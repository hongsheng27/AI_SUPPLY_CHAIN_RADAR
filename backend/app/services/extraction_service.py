from typing import Any

from backend.app.ai.prompts.extract_signal import (
    EXTRACT_SIGNAL_TOOL_NAME,
    build_extract_signal_prompt,
    build_extract_signal_tool,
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
) -> MultiSignalExtractionResult:
    raw_result = provider.generate_tool_input(
        prompt=build_extract_signal_prompt(
            source_text=source_text,
            source_metadata=source_metadata,
        ),
        tool=build_extract_signal_tool(),
        tool_name=EXTRACT_SIGNAL_TOOL_NAME,
    )
    return validate_multi_signal_extraction(raw_result)
