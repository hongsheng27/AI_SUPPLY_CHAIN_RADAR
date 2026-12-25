"""DeepInfraProvider, checked without calling DeepInfra.

Every test swaps in a fake client or a fake transport, so nothing leaves the
machine. What only the live service can answer is R1b's job; the list is in
docs/learning/week-10-r-stage.md.
"""

import json
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from backend.app.ai.providers import deepinfra_provider
from backend.app.ai.providers.deepinfra_provider import DeepInfraProvider
from backend.app.ai.providers.factory import build_llm_provider

TOOL_NAME = "extract_signals"
TOOL = {
    "name": TOOL_NAME,
    "input_schema": {
        "type": "object",
        "properties": {"signals": {"type": "array"}},
    },
}
DEEPINFRA_KEY = "deepinfra-test-key"

# A Messages API response body carrying one tool call, for the fake transport.
TOOL_USE_MESSAGE = {
    "id": "msg_test",
    "type": "message",
    "role": "assistant",
    "model": "deepseek-ai/DeepSeek-V4.1-Flash-1017",
    "content": [
        {
            "type": "tool_use",
            "id": "toolu_test",
            "name": TOOL_NAME,
            "input": {"signals": []},
        }
    ],
    "stop_reason": "tool_use",
    "stop_sequence": None,
    "usage": {"input_tokens": 100, "output_tokens": 25},
}


def use_test_environment(monkeypatch: pytest.MonkeyPatch, **settings: str) -> None:
    """The test key, and every other DeepInfra setting at its default.

    Importing the app loads the real .env into the environment for the whole test
    session, so without this its values would decide what these tests see.
    """

    for name in ("DEEPINFRA_MODEL", "DEEPINFRA_BASE_URL", "DEEPINFRA_THINKING_BUDGET"):
        monkeypatch.delenv(name, raising=False)

    monkeypatch.setenv("DEEPINFRA_API_KEY", DEEPINFRA_KEY)

    for name, value in settings.items():
        monkeypatch.setenv(name, value)


def test_a_missing_key_is_named_in_the_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An Anthropic key does not stand in for it: the two services share no keys."""

    monkeypatch.delenv("DEEPINFRA_API_KEY", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-test-key")

    with pytest.raises(RuntimeError, match="DEEPINFRA_API_KEY is required"):
        DeepInfraProvider()


def test_the_defaults_are_flash_with_reasoning_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    use_test_environment(monkeypatch)
    # Set for Claude. DeepInfra keeps its own limit.
    monkeypatch.setenv("ANTHROPIC_MAX_TOKENS", "4096")

    provider = DeepInfraProvider()

    assert provider.model == "deepseek-ai/DeepSeek-V4.1-Flash-1017"
    assert str(provider.client.base_url).startswith(
        "https://api.deepinfra.com/anthropic"
    )
    assert provider.thinking_budget == 0
    assert provider.request_options() == {}
    assert provider.max_tokens == 16384


def test_only_the_deepinfra_key_is_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    """Even with Anthropic credentials in the environment, as on this machine.

    Read off the HTTP request itself, so it also covers anything the SDK adds on
    its own. The request goes to a fake transport instead of the network.
    """

    use_test_environment(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-key-must-not-leak")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "anthropic-token-must-not-leak")
    sent: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json=TOOL_USE_MESSAGE)

    real_anthropic = deepinfra_provider.Anthropic
    monkeypatch.setattr(
        deepinfra_provider,
        "Anthropic",
        lambda **kwargs: real_anthropic(
            **kwargs,
            http_client=httpx.Client(transport=httpx.MockTransport(respond)),
        ),
    )

    result = DeepInfraProvider().generate_tool_input(
        prompt="Test prompt",
        tool=TOOL,
        tool_name=TOOL_NAME,
    )

    assert result == {"signals": []}
    [request] = sent
    assert str(request.url) == "https://api.deepinfra.com/anthropic/v1/messages"
    assert request.headers["x-api-key"] == DEEPINFRA_KEY
    assert request.headers["authorization"] == f"Bearer {DEEPINFRA_KEY}"
    assert not any("must-not-leak" in value for value in request.headers.values())
    # Forced the way DeepInfra accepts, with nothing that turns reasoning on.
    body = json.loads(request.content)
    assert body["tool_choice"] == {"type": "any"}
    assert "thinking" not in body


def test_the_request_forces_the_tool_and_turns_thinking_on_when_asked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A forced tool call and the cache markers are what make extraction
    checkable and cheap.

    DeepInfra refuses Claude's way of forcing a tool by name, so the call is
    forced as "any tool" instead; with one tool offered, that is the same call.
    The cache markers go out as they do to Claude. Thinking is added only when a
    budget is set.
    """

    use_test_environment(monkeypatch, DEEPINFRA_THINKING_BUDGET="2048")
    provider = DeepInfraProvider()
    sent: dict[str, Any] = {}
    response = SimpleNamespace(
        usage=SimpleNamespace(input_tokens=100, output_tokens=25),
        stop_reason="tool_use",
        content=[
            SimpleNamespace(type="tool_use", name=TOOL_NAME, input={"signals": []})
        ],
    )

    def create(**kwargs: Any) -> SimpleNamespace:
        sent.update(kwargs)
        return response

    provider.client = SimpleNamespace(messages=SimpleNamespace(create=create))

    provider.generate_tool_input(
        prompt="RULES\nthen the text",
        tool=TOOL,
        tool_name=TOOL_NAME,
        cache_prefix="RULES\n",
    )

    assert sent["tool_choice"] == {"type": "any"}
    assert sent["tools"] == [{**TOOL, "cache_control": {"type": "ephemeral"}}]
    assert sent["messages"][0]["content"][0]["cache_control"] == {"type": "ephemeral"}
    assert sent["thinking"] == {"type": "enabled", "budget_tokens": 2048}


@pytest.mark.parametrize("budget", ["16384", "-1", "a lot"])
def test_a_thinking_budget_that_cannot_fit_is_refused(
    monkeypatch: pytest.MonkeyPatch, budget: str
) -> None:
    """The budget counts toward max_tokens, so one that cannot fit is a setup
    error, reported before any call is paid for."""

    use_test_environment(monkeypatch, DEEPINFRA_THINKING_BUDGET=budget)

    with pytest.raises(RuntimeError, match="DEEPINFRA_THINKING_BUDGET must be"):
        DeepInfraProvider()


def test_errors_name_deepinfra_rather_than_claude(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A model that answers in prose instead of calling the tool stops with
    end_turn. The error has to say which service did it."""

    use_test_environment(monkeypatch)
    provider = DeepInfraProvider()
    response = SimpleNamespace(
        usage=SimpleNamespace(input_tokens=100, output_tokens=25),
        stop_reason="end_turn",
        content=[SimpleNamespace(type="text", text="No tool call.")],
    )
    provider.client = SimpleNamespace(
        messages=SimpleNamespace(create=lambda **_kwargs: response)
    )

    with pytest.raises(
        RuntimeError,
        match="DeepInfra stopped with stop_reason='end_turn'",
    ):
        provider.generate_tool_input(
            prompt="Test prompt",
            tool=TOOL,
            tool_name=TOOL_NAME,
        )


def test_the_factory_builds_it_when_llm_provider_is_deepinfra(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    use_test_environment(monkeypatch, LLM_PROVIDER="deepinfra", LLM_RUN_MODE="final")

    assert isinstance(build_llm_provider(), DeepInfraProvider)
