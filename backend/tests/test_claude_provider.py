from types import SimpleNamespace
from typing import Any

import anthropic
import httpx
import pytest

from backend.app.ai.providers.base import ProviderUnavailableError
from backend.app.ai.providers.claude_provider import ClaudeProvider
from backend.app.ai.providers.turns import UserMessage

TOOL_NAME = "extract_signals"
TOOL = {
    "name": TOOL_NAME,
    "input_schema": {
        "type": "object",
        "properties": {
            "signals": {"type": "array"},
        },
    },
}


def build_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> ClaudeProvider:
    monkeypatch.setenv(
        "ANTHROPIC_API_KEY",
        "test-api-key",
    )
    monkeypatch.setenv("ANTHROPIC_MAX_TOKENS", "16384")
    return ClaudeProvider()


def test_generate_tool_input_accepts_completed_tool_use(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = build_provider(monkeypatch)

    response = SimpleNamespace(
        usage=SimpleNamespace(
            input_tokens=100,
            output_tokens=25,
        ),
        stop_reason="tool_use",
        content=[
            SimpleNamespace(
                type="tool_use",
                name=TOOL_NAME,
                input={"signals": []},
            )
        ],
    )
    provider.client = SimpleNamespace(
        messages=SimpleNamespace(
            create=lambda **_kwargs: response,
        )
    )

    result = provider.generate_tool_input(
        prompt="Test prompt",
        tool=TOOL,
        tool_name=TOOL_NAME,
    )

    assert result == {"signals": []}
    # Cache counters are reported too. Without them a cached call and an uncached
    # one look identical except in price, and per-segment extraction sends the same
    # fixed prefix 370 times.
    assert provider.last_usage == {
        "input_tokens": 100,
        "output_tokens": 25,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
    }
    assert provider.last_stop_reason == "tool_use"


def test_generate_tool_input_rejects_max_tokens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = build_provider(monkeypatch)

    response = SimpleNamespace(
        usage=SimpleNamespace(
            input_tokens=100,
            output_tokens=16384,
        ),
        stop_reason="max_tokens",
        content=[
            SimpleNamespace(
                type="tool_use",
                name=TOOL_NAME,
                input={"signals": []},
            )
        ],
    )
    provider.client = SimpleNamespace(
        messages=SimpleNamespace(
            create=lambda **_kwargs: response,
        )
    )

    with pytest.raises(
        RuntimeError,
        match="Claude response was truncated",
    ):
        provider.generate_tool_input(
            prompt="Test prompt",
            tool=TOOL,
            tool_name=TOOL_NAME,
        )

    assert provider.last_usage == {
        "input_tokens": 100,
        "output_tokens": 16384,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
    }
    assert provider.last_stop_reason == "max_tokens"


def test_the_prompt_is_split_so_its_fixed_head_can_be_cached() -> None:
    """Two blocks, concatenating to exactly the prompt that was passed in.

    Per-segment extraction sends the same rules and tool schema on every call: 95%
    of the input is identical characters, against 50% when a whole document went in
    one call. Splitting rather than restructuring matters more than the saving --
    moving the rules into a system prompt would cache equally well and would change
    what the model is shown, breaking comparison with measurements already taken.
    """

    from backend.app.ai.providers.claude_provider import user_content

    blocks = user_content("RULES\nthen the text", "RULES\n")

    assert [block["text"] for block in blocks] == ["RULES\n", "then the text"]
    assert "".join(block["text"] for block in blocks) == "RULES\nthen the text"
    assert blocks[0]["cache_control"] == {"type": "ephemeral"}
    assert "cache_control" not in blocks[1]


def test_a_prefix_that_does_not_match_sends_the_prompt_whole() -> None:
    """Caching is an optimisation; a mismatch must not alter the request."""

    from backend.app.ai.providers.claude_provider import user_content

    assert user_content("the prompt", "something else") == "the prompt"
    assert user_content("the prompt", None) == "the prompt"
    assert user_content("the prompt", "") == "the prompt"


def test_claude_sends_only_the_shared_request_arguments(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """request_options() is empty for Claude, and the tool is forced by name.

    Both are where a subclass adapts the request to its own service. Claude's
    requests stay exactly as before, so they still match the runs already
    measured.
    """

    provider = build_provider(monkeypatch)
    sent: dict[str, object] = {}
    response = SimpleNamespace(
        usage=SimpleNamespace(
            input_tokens=100,
            output_tokens=25,
        ),
        stop_reason="tool_use",
        content=[
            SimpleNamespace(
                type="tool_use",
                name=TOOL_NAME,
                input={"signals": []},
            )
        ],
    )

    def create(**kwargs: object) -> SimpleNamespace:
        sent.update(kwargs)
        return response

    provider.client = SimpleNamespace(
        messages=SimpleNamespace(
            create=create,
        )
    )

    provider.generate_tool_input(
        prompt="Test prompt",
        tool=TOOL,
        tool_name=TOOL_NAME,
    )

    assert set(sent) == {"model", "max_tokens", "tools", "tool_choice", "messages"}
    assert sent["tool_choice"] == {"type": "tool", "name": TOOL_NAME}


def test_an_answer_without_the_tool_call_is_described_but_not_quoted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """end_turn means the model answered without calling the tool.

    The error says what came back instead, by block type and size, so a log can
    tell an answer written as prose from an empty one. The text itself stays out:
    it can quote the corpus, and errors end up in logs.
    """

    provider = build_provider(monkeypatch)
    thought = "Checking the sources first."
    answer = "Here is the answer in prose."
    response = SimpleNamespace(
        usage=SimpleNamespace(
            input_tokens=100,
            output_tokens=25,
        ),
        stop_reason="end_turn",
        content=[
            SimpleNamespace(type="thinking", thinking=thought),
            SimpleNamespace(type="text", text=answer),
        ],
    )
    provider.client = SimpleNamespace(
        messages=SimpleNamespace(
            create=lambda **_kwargs: response,
        )
    )

    with pytest.raises(RuntimeError) as raised:
        provider.generate_tool_input(
            prompt="Test prompt",
            tool=TOOL,
            tool_name=TOOL_NAME,
        )

    message = str(raised.value)
    assert message.startswith("Claude stopped with stop_reason='end_turn'")
    assert message.endswith(
        f"it returned thinking {len(thought)} chars, text {len(answer)} chars."
    )
    assert thought not in message
    assert answer not in message


REQUEST = httpx.Request("POST", "https://model.invalid/v1/messages")
SDK_ERRORS = {
    "no connection": anthropic.APIConnectionError(request=REQUEST),
    "error status": anthropic.APIStatusError(
        "Payment Required",
        response=httpx.Response(402, request=REQUEST),
        body=None,
    ),
}


@pytest.mark.parametrize("error", SDK_ERRORS.values(), ids=SDK_ERRORS)
@pytest.mark.parametrize("method", ["generate_tool_input", "complete_turn"])
def test_a_service_that_gives_no_answer_raises_the_neutral_error(
    monkeypatch: pytest.MonkeyPatch, method: str, error: Exception
) -> None:
    provider = build_provider(monkeypatch)

    def create(**_kwargs: Any) -> Any:
        raise error

    provider.client = SimpleNamespace(messages=SimpleNamespace(create=create))
    arguments = {
        "generate_tool_input": {
            "prompt": "Test prompt",
            "tool": TOOL,
            "tool_name": TOOL_NAME,
        },
        "complete_turn": {
            "system": "Test system",
            "conversation": [UserMessage("Test prompt")],
            "tools": [TOOL],
        },
    }[method]

    with pytest.raises(ProviderUnavailableError) as raised:
        getattr(provider, method)(**arguments)

    # The reader learns which service and why; the SDK's error is kept as the
    # cause for whoever debugs it.
    assert "Claude gave no answer" in str(raised.value)
    assert type(error).__name__ in str(raised.value)
    assert raised.value.__cause__ is error
