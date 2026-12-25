from collections.abc import Sequence
from typing import Any

from backend.app.ai.providers.base import LLMProvider
from backend.app.ai.providers.turns import (
    AssistantTurn,
    Message,
    ToolCall,
    check_conversation,
)


def scripted_turn(
    call_id: str, tool_name: str, tool_input: dict[str, Any], text: str = ""
) -> AssistantTurn:
    """A turn that asks for one tool, as a turn script writes it.

    Usage is zero in every field the real providers report, so a trace or a
    budget reads a scripted turn the same way it reads a real one.
    """

    return AssistantTurn(
        text=text,
        tool_calls=[ToolCall(id=call_id, name=tool_name, input=tool_input)],
        stop_reason="tool_use",
        usage={
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_creation_input_tokens": 0,
            "cache_read_input_tokens": 0,
        },
    )


# The agent's round as design §2.8 sketches it: search the corpus, look up
# signals, submit. It nominates nothing, because a made-up signal id would be
# dropped by submit's validation anyway, and with LLM_PROVIDER=mock nothing
# real should be nominated. The tool inputs follow the design's tool table;
# 10.28 fixes the schemas and updates them if they differ.
DEFAULT_TURN_SCRIPT: tuple[AssistantTurn, ...] = (
    scripted_turn(
        "mock_call_1",
        "search_passages",
        {"query": "CoWoS capacity expansion", "top_k": 8},
        text="Searching the corpus with the assumption's own wording first.",
    ),
    scripted_turn(
        "mock_call_2",
        "find_signals",
        {"node": "CoWoS / Advanced Packaging", "limit": 20},
    ),
    scripted_turn(
        "mock_call_3",
        "submit_candidates",
        {
            "nominations": [],
            "passages_without_signal": [],
            "searched": "One search on the assumption's wording and one signal "
            "lookup on its node.",
            "outcome": "nothing_found",
        },
    ),
)


class MockProvider(LLMProvider):
    last_usage = None
    last_stop_reason: str | None = None
    # A class attribute as well, so a test subclass with its own __init__
    # still has a script.
    turn_script: tuple[AssistantTurn, ...] = DEFAULT_TURN_SCRIPT

    def __init__(self, turn_script: Sequence[AssistantTurn] | None = None) -> None:
        if turn_script is not None:
            self.turn_script = tuple(turn_script)

    def for_thread(self) -> "MockProvider":
        # The same mock on every thread: a test reads its calls off the one it
        # handed in, and the judge's answers report no usage to mix up.
        return self

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict[str, Any],
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict[str, Any]:
        if tool_name == "map_thesis_impact":
            return {
                "impact": "support",
                "impact_weight": "high",
                "reason": (
                    "The signal directly describes continued advanced packaging "
                    "capacity expansion, which supports the assumption that TSMC "
                    "continues expanding that capacity."
                ),
                "confidence_level": "high",
            }

        if tool_name == "decompose_thesis":
            # Invented boilerplate in English, every node from the allowed list,
            # and one assumption with no node, so the confirm screen shows both.
            return {
                "title": "AI capex keeps advanced packaging tight",
                "assumptions": [
                    {
                        "description": (
                            "Cloud providers keep raising AI data-center capital "
                            "spending through 2027."
                        ),
                        "related_node_name": "CSP Capex",
                        "importance": "high",
                    },
                    {
                        "description": (
                            "CoWoS capacity stays short of AI accelerator demand "
                            "through 2026."
                        ),
                        "related_node_name": "CoWoS / Advanced Packaging",
                        "importance": "high",
                    },
                    {
                        "description": (
                            "HBM supply grows fast enough that it does not cap "
                            "accelerator shipments."
                        ),
                        "related_node_name": "HBM",
                        "importance": "medium",
                    },
                    {
                        "description": (
                            "Export rules do not cut the main AI chip makers off "
                            "from their largest customers."
                        ),
                        "related_node_name": None,
                        "importance": "low",
                    },
                ],
            }

        if tool_name == "record_document_segments":
            # One segment for the whole document. The prompt ends with the
            # document, and an anchor is the start of a unit copied from it.
            document = prompt.split("\nDocument:\n", 1)[1]

            return {"segments": [{"anchor": document[:60], "subject": None}]}

        if tool_name == "answer_with_citations":
            return {
                "answer": (
                    "The retrieved sources indicate that TSMC continued expanding "
                    "advanced packaging capacity, including CoWoS, and continued "
                    "investing in advanced packaging facilities in Taiwan. [S1] [S2]"
                ),
                "citations": [
                    {
                        "citation_id": "S1",
                        "source_document_id": 3,
                        "chunk_id": 6,
                        "excerpt": "continued to expand advanced packaging capacity, including CoWoS",
                    },
                    {
                        "citation_id": "S2",
                        "source_document_id": 2,
                        "chunk_id": 5,
                        "excerpt": "continue to invest in leading edge and advanced packaging facilities",
                    },
                ],
                "confidence": "medium",
                "missing_information": [
                    "The current retrieved sources do not quantify the exact CoWoS capacity increase."
                ],
            }

        return {
            "signals": [
                {
                    "company": "TSMC",
                    "supply_chain_node": "CoWoS / Advanced Packaging",
                    "signal_type": "capacity_expansion",
                    "sentiment": "positive",
                    "summary": "TSMC will continue investing in leading edge and advanced packaging facilities in Taiwan over the next several years.",
                    "confidence_level": "high",
                    "evidence_level": "primary",
                    "evidence_directness": "direct",
                    "salience": "high",
                    "time_horizon": "long_term",
                    "evidence_text": "We will continue to invest in leading edge and advanced packaging facilities in Taiwan over the next several years across several locations",
                },
                {
                    "company": "TSMC",
                    "supply_chain_node": "Advanced Node",
                    "signal_type": "capex_increase",
                    "sentiment": "positive",
                    "summary": "TSMC plans continued investment in leading edge facilities, indicating sustained advanced-node capital intensity.",
                    "confidence_level": "medium",
                    "evidence_level": "primary",
                    "evidence_directness": "direct",
                    "salience": "medium",
                    "time_horizon": "long_term",
                    "evidence_text": "We will continue to invest in leading edge and advanced packaging facilities in Taiwan over the next several years across several locations",
                },
            ]
        }

    def complete_turn(
        self,
        *,
        system: str,
        conversation: list[Message],
        tools: list[dict[str, Any]],
    ) -> AssistantTurn:
        """The scripted turn for where this conversation has got to.

        The position is the number of assistant turns already in the
        conversation, not a cursor kept here. So one mock answers the
        conversations of several assumptions, each from its first turn, the
        way one provider serves a whole mapping run.

        It refuses what a real call would refuse or never return: a
        conversation the Messages API would reject, a turn past the end of the
        script, and a call to a tool this request did not offer.
        """

        self.last_usage = None
        self.last_stop_reason = None
        check_conversation(conversation)

        position = sum(isinstance(message, AssistantTurn) for message in conversation)

        if position >= len(self.turn_script):
            raise RuntimeError(
                f"The turn script has {len(self.turn_script)} turn(s), and the "
                f"conversation asks for turn {position + 1}."
            )

        turn = self.turn_script[position]
        offered = {tool["name"] for tool in tools}
        not_offered = [
            call.name for call in turn.tool_calls if call.name not in offered
        ]

        if not_offered:
            raise RuntimeError(
                f"Scripted turn {position + 1} calls {not_offered}, which this "
                f"request does not offer; it offers {sorted(offered)}."
            )

        self.last_usage = dict(turn.usage)
        self.last_stop_reason = turn.stop_reason
        return turn
