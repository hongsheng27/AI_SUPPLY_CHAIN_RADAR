from types import SimpleNamespace

import pytest

from backend.app.ai.providers.claude_provider import ClaudeProvider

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
    assert provider.last_usage == {
        "input_tokens": 100,
        "output_tokens": 25,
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
    }
    assert provider.last_stop_reason == "max_tokens"
