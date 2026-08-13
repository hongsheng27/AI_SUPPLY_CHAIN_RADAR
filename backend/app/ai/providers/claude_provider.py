import json
import os
from typing import Any

from anthropic import Anthropic

from backend.app.ai.providers.base import LLMProvider

# Only a value that looks like JSON is a candidate for repair. Without this a
# summary field reading "2026" would be turned into an integer.
_JSON_OPENERS = ("[", "{")


def parse_json_prefix(value: str) -> Any | None:
    """The JSON value at the start of a string, ignoring trailing junk.

    raw_decode rather than loads, because the malformed forms observed carry a
    stray closing brace after the value ends -- loads rejects the whole string
    over one trailing character.
    """

    text = value.strip()

    if not text.startswith(_JSON_OPENERS):
        return None

    try:
        parsed, _ = json.JSONDecoder().raw_decode(text)
    except ValueError:
        return None

    return parsed


def repair_tool_input(raw: dict[str, Any]) -> dict[str, Any]:
    """Undo a tool input whose value arrived as a JSON string.

    Claude occasionally returns a tool_use block whose field holds the serialized
    JSON rather than the structure, in two shapes seen here:

        {"signals": "[{...}, {...}]}"}      the list, with a stray closing brace
        {"signals": "{\\"signals\\": [...]}"}  the whole payload wrapped again

    Both raise a Pydantic list_type error one layer up, which reads like the model
    answering wrongly rather than a serialization fault. It correlates with short
    inputs: 12 of 98 blocks between 65 and 189 characters hit it, and the golden
    cases are 51 to 322 characters, so an extraction evaluation would lose cases
    to it before measuring anything.
    """

    repaired: dict[str, Any] = {}

    for key, value in raw.items():
        parsed = parse_json_prefix(value) if isinstance(value, str) else None

        if parsed is None:
            repaired[key] = value
            continue

        # The wrapped-payload shape: the field contains an object carrying the
        # same field. Unwrap one level so the caller sees what it asked for.
        if isinstance(parsed, dict) and key in parsed:
            parsed = parsed[key]

        repaired[key] = parsed

    return repaired


class ClaudeProvider(LLMProvider):
    def __init__(self, *, model: str | None = None) -> None:
        self.model = model or os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5")
        self.max_tokens = int(os.environ.get("ANTHROPIC_MAX_TOKENS", "16384"))
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is required to call Claude.")
        self.client = Anthropic(api_key=api_key)
        self.last_usage: dict[str, int] | None = None
        self.last_stop_reason: str | None = None

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict[str, Any],
        tool_name: str,
    ) -> dict[str, Any]:
        self.last_usage = None
        self.last_stop_reason = None

        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            tools=[tool],
            tool_choice={"type": "tool", "name": tool_name},
            messages=[{"role": "user", "content": prompt}],
        )
        self.last_usage = {
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        }
        self.last_stop_reason = response.stop_reason

        if response.stop_reason == "max_tokens":
            raise RuntimeError(
                f"Claude response was truncated at max_tokens={self.max_tokens}."
            )

        if response.stop_reason != "tool_use":
            raise RuntimeError(
                "Claude stopped with "
                f"stop_reason={response.stop_reason!r} "
                f"before returning tool input for {tool_name}."
            )

        for block in response.content:
            if getattr(block, "type", None) == "tool_use" and block.name == tool_name:
                return repair_tool_input(dict(block.input))

        raise RuntimeError(f"Claude did not return tool input for {tool_name}.")
