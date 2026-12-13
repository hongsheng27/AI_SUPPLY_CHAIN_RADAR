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


CACHE_CONTROL = {"type": "ephemeral"}


def cacheable(tool: dict[str, Any]) -> dict[str, Any]:
    """The tool definition, marked for caching.

    The schema is 2,802 characters and identical on every call, which is over half
    the fixed cost of extracting one segment.
    """

    return {**tool, "cache_control": CACHE_CONTROL}


def user_content(prompt: str, cache_prefix: str | None) -> Any:
    """The prompt, split so its unchanging head can be cached.

    Two text blocks concatenate to exactly the string passed in, so the model reads
    what it would have read as one block. That matters more than the saving: moving
    the rules into a system prompt would cache equally well and would also change
    what the model is shown, which would break comparison with measurements already
    taken.

    Falls back to a single block when the prefix is absent or does not match, since
    caching is an optimisation and a mismatch must not change the request.
    """

    if not cache_prefix or not prompt.startswith(cache_prefix):
        return prompt

    return [
        {"type": "text", "text": cache_prefix, "cache_control": CACHE_CONTROL},
        {"type": "text", "text": prompt[len(cache_prefix) :]},
    ]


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


def describe_blocks(content: Any) -> str:
    """A response's blocks by type and size, for error messages.

    Sizes rather than text, because the text can quote the corpus and errors end
    up in logs. That is still enough to tell an answer written as prose from
    reasoning that never reached an answer, or from no reply at all.
    """

    parts = []

    for block in content or []:
        kind = getattr(block, "type", "unknown")

        if kind == "text":
            parts.append(f"text {len(block.text)} chars")
        elif kind == "thinking":
            parts.append(f"thinking {len(block.thinking or '')} chars")
        elif kind == "tool_use":
            parts.append(f"tool_use {block.name}")
        else:
            parts.append(kind)

    return ", ".join(parts) or "no blocks"


class ClaudeProvider(LLMProvider):
    # How errors name the service. A subclass that reaches another service through
    # the same request shape overrides it, so a failure says which service failed.
    display_name = "Claude"

    def __init__(
        self,
        *,
        model: str | None = None,
        client: Anthropic | None = None,
        max_tokens: int | None = None,
    ) -> None:
        self.model = model or os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5")
        self.max_tokens = max_tokens or int(
            os.environ.get("ANTHROPIC_MAX_TOKENS", "16384")
        )

        # A subclass passes a client already pointed at its own service with its
        # own key, so only Claude itself needs the Anthropic key.
        if client is None:
            api_key = os.environ.get("ANTHROPIC_API_KEY")
            if not api_key:
                raise RuntimeError("ANTHROPIC_API_KEY is required to call Claude.")
            client = Anthropic(api_key=api_key)

        self.client = client
        self.last_usage: dict[str, int] | None = None
        self.last_stop_reason: str | None = None

    def tool_choice(self, tool_name: str) -> dict[str, Any]:
        """How the request forces the named tool.

        Every request here offers exactly one tool, so a service that cannot force
        a tool by name can force "any tool" instead and get the same call.
        """

        return {"type": "tool", "name": tool_name}

    def request_options(self) -> dict[str, Any]:
        """Arguments added to every request on top of the shared ones.

        Claude needs none. A subclass returns what its service needs, such as
        DeepInfra's reasoning switch, instead of copying the request code.
        """

        return {}

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict[str, Any],
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict[str, Any]:
        self.last_usage = None
        self.last_stop_reason = None

        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            tools=[cacheable(tool)],
            tool_choice=self.tool_choice(tool_name),
            messages=[
                {"role": "user", "content": user_content(prompt, cache_prefix)}
            ],
            **self.request_options(),
        )
        usage = response.usage
        self.last_usage = {
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            # Reported so a run can show whether caching actually engaged. Without
            # them a cached call and an uncached one look identical except in price.
            "cache_creation_input_tokens": getattr(
                usage, "cache_creation_input_tokens", 0
            )
            or 0,
            "cache_read_input_tokens": getattr(usage, "cache_read_input_tokens", 0)
            or 0,
        }
        self.last_stop_reason = response.stop_reason

        if response.stop_reason == "max_tokens":
            raise RuntimeError(
                f"{self.display_name} response was truncated "
                f"at max_tokens={self.max_tokens}."
            )

        if response.stop_reason != "tool_use":
            raise RuntimeError(
                f"{self.display_name} stopped with "
                f"stop_reason={response.stop_reason!r} "
                f"before returning tool input for {tool_name}; "
                f"it returned {describe_blocks(response.content)}."
            )

        for block in response.content:
            if getattr(block, "type", None) == "tool_use" and block.name == tool_name:
                return repair_tool_input(dict(block.input))

        raise RuntimeError(
            f"{self.display_name} did not return tool input for {tool_name}."
        )
