"""The Ask prompt, checked without calling a model."""

from backend.app.ai.prompts.answer_with_citations import (
    ANSWER_WITH_CITATIONS_TOOL_NAME,
    build_answer_with_citations_prompt,
)


def test_the_prompt_asks_for_the_tool_call_and_not_for_a_json_reply() -> None:
    """The request forces a tool call, so the prompt asks for that and nothing
    else.

    It used to end by asking for a JSON object, with the shape written out as a
    template: a second way to answer, in text, beside the one the request
    forces. The tool's schema already carries the shape.
    """

    prompt = build_answer_with_citations_prompt(
        question="Which suppliers does the sample company rely on?",
        graph_context=[],
        rag_context="[S1] An invented source.",
    )

    assert prompt.endswith(
        f"Answer by calling the {ANSWER_WITH_CITATIONS_TOOL_NAME} tool."
    )
    assert "Return a JSON object" not in prompt
