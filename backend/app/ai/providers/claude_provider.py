import os
from typing import Any

from anthropic import Anthropic

from backend.app.ai.providers.base import LLMProvider


class ClaudeProvider(LLMProvider):
    def __init__(self, *, model: str | None = None) -> None:
        self.model = model or os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5")
        self.max_tokens = int(os.environ.get("ANTHROPIC_MAX_TOKENS", "16384"))
        self.temperature = float(os.environ.get("ANTHROPIC_TEMPERATURE", "1"))
        if not 0 <= self.temperature <= 1:
            raise ValueError("ANTHROPIC_TEMPERATURE must be between 0 and 1.")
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
            temperature=self.temperature,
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
                return dict(block.input)

        raise RuntimeError(f"Claude did not return tool input for {tool_name}.")
