"""A tool input arriving as a JSON string instead of a structure.

Claude sometimes serializes a tool_use field's value rather than sending the
value. One layer up it surfaces as a Pydantic list_type error, which reads like
the model answering badly rather than a serialization fault, so each observed
shape is pinned here. It correlates with short inputs, and the golden cases are
short, so an extraction evaluation would lose cases to it.
"""

from backend.app.ai.providers.claude_provider import (
    parse_json_prefix,
    repair_tool_input,
)


def test_a_well_formed_input_is_left_alone() -> None:
    raw = {"signals": [{"company": "Intel"}], "note": "plain text"}

    assert repair_tool_input(raw) == raw


def test_a_list_with_a_stray_closing_brace_is_recovered() -> None:
    """The first shape seen: the array serialized, plus one character too many."""

    raw = {"signals": '[{"company": "全新"}]}'}

    assert repair_tool_input(raw) == {"signals": [{"company": "全新"}]}


def test_the_whole_payload_wrapped_again_is_unwrapped() -> None:
    """The second shape: the field holds an object carrying the same field."""

    raw = {"signals": '{"signals": [{"company": "Micron"}]}'}

    assert repair_tool_input(raw) == {"signals": [{"company": "Micron"}]}


def test_a_string_that_merely_looks_numeric_stays_a_string() -> None:
    """Repairing every string would turn a summary reading "2026" into an int."""

    raw = {"summary": "2026", "evidence_text": "true"}

    assert repair_tool_input(raw) == raw


def test_a_string_opening_like_json_but_broken_is_left_alone() -> None:
    """Better to fail validation with the original than to guess at a repair."""

    assert parse_json_prefix("[not json") is None
    assert repair_tool_input({"signals": "[not json"}) == {"signals": "[not json"}


def test_trailing_prose_after_a_valid_value_is_discarded() -> None:
    assert parse_json_prefix('[1, 2] and then some words') == [1, 2]
