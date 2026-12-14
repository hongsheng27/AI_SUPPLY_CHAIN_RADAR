"""Week 10's two prompts, checked without calling a model.

The decomposition prompt (week-10.md §2.3) and the judge prompt, which 10.03
moved into a template so both can be recorded as PromptVersions.
"""

import json
import re
from pathlib import Path

from backend.app.ai.prompts.decompose_thesis import (
    DECOMPOSE_THESIS_PROMPT_TEMPLATE,
    THESIS_DECOMPOSITION_TOOL_NAME,
    build_thesis_decomposition_prompt,
    build_thesis_decomposition_tool,
)
from backend.app.ai.prompts.extract_signal import ALLOWED_SUPPLY_CHAIN_NODES
from backend.app.ai.prompts.map_thesis_impact import (
    THESIS_IMPACT_PROMPT_TEMPLATE,
    build_thesis_impact_prompt,
)
from backend.app.ai.prompts.rendering import find_placeholders
from backend.app.schemas.thesis import ThesisDecompositionResult
from backend.scripts.register_prompt_version import TEMPLATES

CJK = re.compile(r"[㐀-鿿豈-﫿]")
FIXTURE = Path(__file__).parent / "fixtures" / "thesis_impact_prompt_sample.json"

NARRATIVE = "An invented narrative about AI servers."


def prompt_nodes(prompt: str) -> list[str]:
    block = prompt.split("<allowed_supply_chain_nodes>\n")[1].split(
        "\n</allowed_supply_chain_nodes>"
    )[0]
    return [line.removeprefix("- ") for line in block.splitlines()]


# --- decomposition prompt -------------------------------------------------


def test_the_narrative_comes_last_before_the_tool_call():
    prompt = build_thesis_decomposition_prompt(narrative=NARRATIVE)

    assert f"<narrative>\n{NARRATIVE}\n</narrative>" in prompt
    assert prompt.index("</allowed_supply_chain_nodes>") < prompt.index("<narrative>")
    assert prompt.endswith(
        f"Answer by calling the {THESIS_DECOMPOSITION_TOOL_NAME} tool."
    )


def test_the_prompt_lists_exactly_the_nodes_the_tool_offers():
    tool = build_thesis_decomposition_tool()
    node_field = tool["input_schema"]["$defs"]["DecomposedAssumption"]["properties"][
        "related_node_name"
    ]
    offered = next(o["enum"] for o in node_field["anyOf"] if o.get("type") == "string")

    assert prompt_nodes(DECOMPOSE_THESIS_PROMPT_TEMPLATE) == offered
    assert offered == ALLOWED_SUPPLY_CHAIN_NODES


def test_the_prompt_teaches_testable_assumptions_by_example_and_self_check():
    # Contrast pairs plus a self-check, both (§2.3): examples alone get their
    # sentence pattern copied, a rule alone is too abstract.
    assert (
        len(re.findall(r"^\d\. Weak: ", DECOMPOSE_THESIS_PROMPT_TEMPLATE, re.MULTILINE))
        == 3
    )
    assert (
        len(
            re.findall(
                r"^   Testable: ", DECOMPOSE_THESIS_PROMPT_TEMPLATE, re.MULTILINE
            )
        )
        == 3
    )
    assert (
        "ask what passage would support it and what passage would weaken it"
        in DECOMPOSE_THESIS_PROMPT_TEMPLATE
    )


def test_the_prompt_forbids_padding_outside_facts_and_verdicts():
    assert "Do not pad" in DECOMPOSE_THESIS_PROMPT_TEMPLATE
    assert "Use only the user's narrative" in DECOMPOSE_THESIS_PROMPT_TEMPLATE
    assert "Do not give an overall verdict" in DECOMPOSE_THESIS_PROMPT_TEMPLATE


def test_the_prompt_is_english_and_asks_for_english():
    # R stage D1: English only. The design's older rule asked for Chinese.
    assert not CJK.search(DECOMPOSE_THESIS_PROMPT_TEMPLATE)
    assert "one sentence in English" in DECOMPOSE_THESIS_PROMPT_TEMPLATE


def test_a_stored_decomposition_template_can_be_rerun():
    stored = "Old version.\n{{ narrative }}"

    assert (
        build_thesis_decomposition_prompt(narrative=NARRATIVE, template=stored)
        == f"Old version.\n{NARRATIVE}"
    )


def test_the_tool_offers_three_importance_values():
    tool = build_thesis_decomposition_tool()
    importance = tool["input_schema"]["$defs"]["DecomposedAssumption"]["properties"][
        "importance"
    ]

    assert importance["enum"] == ["high", "medium", "low"]
    assert '"unknown"' not in json.dumps(tool)


def test_an_unknown_importance_still_validates():
    # The list binds what the model is shown; a stray "unknown" is still a value
    # the column accepts, so it does not fail the whole decomposition.
    result = ThesisDecompositionResult.model_validate(
        {
            "title": "Packaging stays tight",
            "assumptions": [
                {
                    "description": "CoWoS capacity stays short of demand.",
                    "related_node_name": None,
                    "importance": "unknown",
                }
            ],
        }
    )

    assert result.assumptions[0].importance == "unknown"


# --- judge prompt -----------------------------------------------------------


def test_the_judge_prompt_renders_exactly_as_before_the_template():
    sample = json.loads(FIXTURE.read_text())

    rendered = build_thesis_impact_prompt(
        thesis_title=sample["thesis_title"],
        assumption=sample["assumption"],
        signal=sample["signal"],
    )

    assert rendered == sample["expected"]


def test_the_judge_template_declares_its_three_inputs():
    assert find_placeholders(THESIS_IMPACT_PROMPT_TEMPLATE) == {
        "thesis_title",
        "assumption_json",
        "signal_json",
    }


def test_a_stored_judge_template_can_be_rerun():
    stored = "Old judge.\n{{ thesis_title }}\n{{ assumption_json }}\n{{ signal_json }}"

    rendered = build_thesis_impact_prompt(
        thesis_title="T", assumption={"a": 1}, signal={"s": 2}, template=stored
    )

    assert rendered == 'Old judge.\nT\n{\n  "a": 1\n}\n{\n  "s": 2\n}'


# --- registration -----------------------------------------------------------


def test_both_week_10_prompts_can_be_registered():
    assert TEMPLATES["thesis_decomposition"] == (
        "decompose_thesis",
        DECOMPOSE_THESIS_PROMPT_TEMPLATE,
    )
    assert TEMPLATES["thesis_impact"] == (
        "map_thesis_impact",
        THESIS_IMPACT_PROMPT_TEMPLATE,
    )
