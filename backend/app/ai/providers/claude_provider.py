import copy
import json
import os
from typing import Any

from anthropic import Anthropic, APIConnectionError, APIStatusError

from backend.app.ai.providers.base import LLMProvider, ProviderUnavailableError
from backend.app.ai.providers.turns import (
    AssistantTurn,
    Message,
    ToolCall,
    ToolResults,
    UserMessage,
    check_conversation,
)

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


# An agent turn leaves the choice of tool to the model. Forcing a tool is for
# generate_tool_input's one-shot calls.
AUTO_TOOL_CHOICE = {"type": "auto"}


def usage_counts(usage: Any) -> dict[str, int]:
    """The four counters recorded for one call, read the way
    generate_tool_input reads them: a missing cache counter counts as 0."""

    return {
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "cache_creation_input_tokens": getattr(usage, "cache_creation_input_tokens", 0)
        or 0,
        "cache_read_input_tokens": getattr(usage, "cache_read_input_tokens", 0) or 0,
    }


def cacheable_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The tool list with a cache marker on its last tool only.

    A marker caches everything before it, so one on the last tool covers the
    whole list. One on every tool would pass the API's limit of four markers
    per request as soon as the agent has four tools.
    """

    return [*tools[:-1], cacheable(tools[-1])]


def assistant_blocks(turn: AssistantTurn) -> list[dict[str, Any]]:
    """An assistant turn as Messages API content.

    A turn that came from this provider goes back exactly as it arrived. Its
    thinking blocks must be returned unchanged and in place, and any other
    difference would also break the cached prefix from that turn on. A turn
    written by hand, with no provider_content, is rebuilt from its text and
    tool calls.
    """

    if turn.provider_content is not None:
        return list(turn.provider_content)

    blocks: list[dict[str, Any]] = []
    if turn.text:
        blocks.append({"type": "text", "text": turn.text})
    blocks.extend(
        {"type": "tool_use", "id": call.id, "name": call.name, "input": call.input}
        for call in turn.tool_calls
    )
    return blocks


def tool_result_blocks(message: ToolResults) -> list[dict[str, Any]]:
    """One turn's results as the tool_result blocks of a single user message.

    is_error is always sent, so a request does not change shape depending on
    whether a tool failed.
    """

    return [
        {
            "type": "tool_result",
            "tool_use_id": result.call_id,
            "content": result.content,
            "is_error": result.is_error,
        }
        for result in message.results
    ]


def api_messages(conversation: list[Message]) -> list[dict[str, Any]]:
    """The neutral conversation as Messages API messages, with a cache marker
    on the last block.

    The marker moves to the end on every turn, so each request reads what the
    previous one sent from the cache. The marker itself is not part of the
    cached text, so moving it does not break the match.
    """

    check_conversation(conversation)
    messages: list[dict[str, Any]] = []

    for message in conversation:
        if isinstance(message, UserMessage):
            content = [{"type": "text", "text": message.text}]
            messages.append({"role": "user", "content": content})
        elif isinstance(message, AssistantTurn):
            messages.append({"role": "assistant", "content": assistant_blocks(message)})
        else:
            messages.append({"role": "user", "content": tool_result_blocks(message)})

    # The last message is always ours, built fresh above, so marking it cannot
    # change a block stored in an earlier turn.
    last = messages[-1]["content"]
    last[-1] = {**last[-1], "cache_control": CACHE_CONTROL}
    return messages


def request_block(block: Any) -> dict[str, Any] | None:
    """A response block as the request block that sends it back next turn, or
    None for a kind an agent turn does not expect.

    Fields are copied by name rather than dumped whole, so nothing that exists
    only on responses is sent back.
    """

    kind = getattr(block, "type", None)

    if kind == "text":
        return {"type": "text", "text": block.text}
    if kind == "thinking":
        return {
            "type": "thinking",
            "thinking": block.thinking,
            "signature": block.signature,
        }
    if kind == "redacted_thinking":
        return {"type": "redacted_thinking", "data": block.data}
    if kind == "tool_use":
        return {
            "type": "tool_use",
            "id": block.id,
            "name": block.name,
            "input": block.input,
        }

    return None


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

    def send(self, **request: Any) -> Any:
        """Every request leaves here, so the SDK's errors stop here too: what
        calls a provider never has to know whose SDK it is built on.

        The message is cut because an error status can carry a whole page.
        """

        try:
            return self.client.messages.create(**request)
        except (APIConnectionError, APIStatusError) as error:
            raise ProviderUnavailableError(
                f"{self.display_name} gave no answer "
                f"({type(error).__name__}: {str(error)[:300]})."
            ) from error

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

        response = self.send(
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

    def complete_turn(
        self,
        *,
        system: str,
        conversation: list[Message],
        tools: list[dict[str, Any]],
    ) -> AssistantTurn:
        """One agent turn through the Messages API.

        tool_choice is auto, so the model may call several tools or none. The
        same request_options() as generate_tool_input apply, so a service that
        reasons there reasons here too. Three cache markers, under the API's
        limit of four: the system prompt, the last tool and the conversation's
        last block.

        Tool inputs come back as the model wrote them. generate_tool_input
        repairs inputs because a one-shot call gets no second try; an agent
        call can be answered with is_error and corrected, so whether to repair
        is up to the tool that validates the input.
        """

        self.last_usage = None
        self.last_stop_reason = None

        if not tools:
            raise ValueError("An agent turn needs at least one tool to offer.")

        # Checks the conversation first, so a malformed one is never paid for.
        messages = api_messages(conversation)

        response = self.send(
            model=self.model,
            max_tokens=self.max_tokens,
            system=[{"type": "text", "text": system, "cache_control": CACHE_CONTROL}],
            tools=cacheable_tools(tools),
            tool_choice=AUTO_TOOL_CHOICE,
            messages=messages,
            **self.request_options(),
        )
        usage = usage_counts(response.usage)
        self.last_usage = usage
        self.last_stop_reason = response.stop_reason

        # A tool input cut off at max_tokens must not be run. Every other stop
        # reason is the loop's to judge, so the turn is returned as it is.
        if response.stop_reason == "max_tokens":
            raise RuntimeError(
                f"{self.display_name} turn was truncated "
                f"at max_tokens={self.max_tokens}."
            )

        blocks: list[dict[str, Any]] = []

        for block in response.content:
            sendable = request_block(block)

            if sendable is None:
                raise RuntimeError(
                    f"{self.display_name} returned a "
                    f"{getattr(block, 'type', 'unknown')} block, which an agent "
                    "turn cannot send back; it returned "
                    f"{describe_blocks(response.content)}."
                )

            blocks.append(sendable)

        return AssistantTurn(
            text="\n".join(
                block["text"] for block in blocks if block["type"] == "text"
            ),
            # Copied, so the loop cannot change what is sent back next turn.
            tool_calls=[
                ToolCall(
                    id=block["id"],
                    name=block["name"],
                    input=copy.deepcopy(block["input"]),
                )
                for block in blocks
                if block["type"] == "tool_use"
            ],
            stop_reason=response.stop_reason,
            usage=dict(usage),
            provider_content=blocks,
        )
