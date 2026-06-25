import os
from typing import Any

from anthropic import Anthropic

from backend.app.ai.providers.base import LLMProvider


class ClaudeProvider(LLMProvider):
    def __init__(self, *, model: str = "claude-haiku-4-5") -> None:
        self.model = model
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is required to call Claude.")
        self.client = Anthropic(api_key=api_key)

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict[str, Any],
        tool_name: str,
    ) -> dict[str, Any]:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=1200,
            tools=[tool],
            tool_choice={"type": "tool", "name": tool_name},
            messages=[{"role": "user", "content": prompt}],
        )

        for block in response.content:
            if getattr(block, "type", None) == "tool_use" and block.name == tool_name:
                return dict(block.input)

        raise RuntimeError(f"Claude did not return tool input for {tool_name}.")
