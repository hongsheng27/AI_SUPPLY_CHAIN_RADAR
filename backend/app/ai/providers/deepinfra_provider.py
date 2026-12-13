"""DeepSeek through DeepInfra, the provider for development runs.

DeepInfra serves its models behind an endpoint that accepts Claude's request
shape: the Messages API, tool definitions and cache markers. So this provider is
ClaudeProvider pointed at another address with another key, and only what
differs lives here: the key, the address, the model, how a tool is forced and
the reasoning switch.

R1b checked the endpoint with Flash on 2026-12-12:

- Claude's way of forcing a tool, {"type": "tool", "name": ...}, is refused with
  a 400. DeepInfra converts the request to OpenAI's format, and that form does
  not convert. {"type": "any"} converts and forces the call.
- Cache markers are accepted, and a repeated prefix is read from the cache.
- Reasoning stays off unless Claude's thinking field turns it on. DeepInfra's
  own reasoning_effort has no effect on this endpoint.
"""

import os
from typing import Any

from anthropic import Anthropic

from backend.app.ai.providers.claude_provider import ClaudeProvider

DEFAULT_MODEL = "deepseek-ai/DeepSeek-V4.1-Flash-1017"
DEFAULT_BASE_URL = "https://api.deepinfra.com/anthropic"
# Fixed rather than read from ANTHROPIC_MAX_TOKENS, which is set for Claude.
# DeepInfra accepted it for Flash in R1b.
DEFAULT_MAX_TOKENS = 16384


class DeepInfraProvider(ClaudeProvider):
    display_name = "DeepInfra"

    def __init__(self, *, model: str | None = None) -> None:
        api_key = os.environ.get("DEEPINFRA_API_KEY")
        if not api_key:
            raise RuntimeError("DEEPINFRA_API_KEY is required to call DeepInfra.")

        super().__init__(
            model=model or os.environ.get("DEEPINFRA_MODEL") or DEFAULT_MODEL,
            # The DeepInfra key fills both places the SDK can send a key from.
            # With both set, neither can fall back to an Anthropic credential in
            # the environment, so a Claude key is never sent to DeepInfra.
            # DeepInfra accepts either header (R1b).
            client=Anthropic(
                api_key=api_key,
                auth_token=api_key,
                base_url=os.environ.get("DEEPINFRA_BASE_URL") or DEFAULT_BASE_URL,
            ),
            max_tokens=DEFAULT_MAX_TOKENS,
        )
        self.thinking_budget = read_thinking_budget(self.max_tokens)

    def tool_choice(self, tool_name: str) -> dict[str, Any]:
        # Forcing by name is refused here (see the module docstring). Every
        # request offers this one tool only, so "any tool" means this tool.
        return {"type": "any"}

    def request_options(self) -> dict[str, Any]:
        # Off by default: reasoning tokens are billed as output. R4 measures
        # whether turning it on is worth the cost.
        if not self.thinking_budget:
            return {}

        return {"thinking": {"type": "enabled", "budget_tokens": self.thinking_budget}}


def read_thinking_budget(max_tokens: int) -> int:
    """DEEPINFRA_THINKING_BUDGET: how many tokens Flash may reason before it
    answers. Unset or 0 keeps reasoning off. The budget counts toward
    max_tokens, so it must be smaller."""

    raw = os.environ.get("DEEPINFRA_THINKING_BUDGET") or "0"

    try:
        budget = int(raw)
    except ValueError:
        budget = -1

    if not 0 <= budget < max_tokens:
        raise RuntimeError(
            "DEEPINFRA_THINKING_BUDGET must be a whole number from 0 to "
            f"{max_tokens - 1}, got {raw!r}."
        )

    return budget
