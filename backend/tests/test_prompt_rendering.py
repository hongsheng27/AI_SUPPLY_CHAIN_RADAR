import pytest

from backend.app.ai.prompts.extract_signal import (
    ALLOWED_SUPPLY_CHAIN_NODES,
    EXTRACT_SIGNAL_PROMPT_TEMPLATE,
    build_extract_signal_prompt,
)
from backend.app.ai.prompts.rendering import find_placeholders, render_prompt

# The rules that make bullet-1's claim true. Losing any of them would not raise
# anything: extraction would keep working while the model stopped being told to
# quote verbatim, and the grounding filter would silently start rejecting most
# signals. A refactor did exactly that once, by slicing the template at a marker
# string that also appears inside a rule line.
GROUNDING_RULES = (
    "evidence_text must be one contiguous substring copied verbatim from the source text.",
    "evidence_text must not join separate passages of the source text.",
    "Do not turn curly quotes into straight quotes or dashes into hyphens",
    "If there is no evidence_text that can be copied verbatim, set it to null.",
)


def test_template_keeps_the_rules_that_make_grounding_enforceable() -> None:
    for rule in GROUNDING_RULES:
        assert rule in EXTRACT_SIGNAL_PROMPT_TEMPLATE


def test_template_states_the_allowed_node_vocabulary_literally() -> None:
    """The vocabulary must live in the template, not be injected at render time.

    Otherwise a database change silently alters the prompt without producing a
    new PromptVersion, and an earlier measurement can no longer be reproduced.
    """

    block = EXTRACT_SIGNAL_PROMPT_TEMPLATE[
        EXTRACT_SIGNAL_PROMPT_TEMPLATE.index("\n<allowed_supply_chain_nodes>") :
        EXTRACT_SIGNAL_PROMPT_TEMPLATE.index("</allowed_supply_chain_nodes>")
    ]
    listed = [line[2:] for line in block.split("\n") if line.startswith("- ")]

    assert listed == ALLOWED_SUPPLY_CHAIN_NODES
    assert "{{" not in block


def test_rendering_leaves_no_placeholder_behind() -> None:
    prompt = build_extract_signal_prompt(
        source_text="某段來源文字",
        source_metadata={"title": "某報告", "language": "zh_tw"},
    )

    assert "{{" not in prompt
    assert "某段來源文字" in prompt
    assert "title: 某報告" in prompt
    # Absent metadata is stated rather than blank, matching the rule that tells
    # the model to use "unknown" when a field cannot be determined.
    assert "region: unknown" in prompt


def test_rendering_a_stored_template_does_not_need_current_code() -> None:
    stored = "問題：{{ source_text }}／來源：{{ title }}"

    prompt = build_extract_signal_prompt(
        source_text="X",
        source_metadata={"title": "Y"},
        template=stored,
    )

    assert prompt == "問題：X／來源：Y"


def test_missing_value_is_refused_rather_than_sent_to_the_model() -> None:
    with pytest.raises(ValueError, match="source_text"):
        render_prompt("{{ source_text }}", {})


def test_unused_value_is_refused() -> None:
    with pytest.raises(ValueError, match="typo_field"):
        render_prompt("{{ source_text }}", {"source_text": "x", "typo_field": "y"})


def test_uppercase_placeholder_is_not_recognised_as_one() -> None:
    """A typo must fail loudly at render time, not survive into the prompt."""

    assert find_placeholders("{{ SourceText }}") == set()
    with pytest.raises(ValueError, match="source_text"):
        render_prompt("{{ SourceText }} {{ source_text }}", {})
