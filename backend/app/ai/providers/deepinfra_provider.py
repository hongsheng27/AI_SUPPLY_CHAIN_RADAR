"""DeepSeek through DeepInfra, the provider for development runs.

DeepInfra serves its models behind an endpoint that accepts Claude's request
shape: the Messages API, tool definitions, a forced tool choice and cache
markers. So this provider is ClaudeProvider pointed at another address with
another key, and only what differs lives here: the key, the address, the model
and the reasoning switch.

Three things are assumed until R1b calls the service: that a forced tool choice
is honoured, that cache markers produce cache reads, and that
reasoning_effort="none" turns reasoning off. If one fails, the fix lands in this
file and ClaudeProvider stays as it is.
"""

import os
from typing import Any

from anthropic import Anthropic

from backend.app.ai.providers.claude_provider import ClaudeProvider

DEFAULT_MODEL = "deepseek-ai/DeepSeek-V4.1-Flash-1017"
DEFAULT_BASE_URL = "https://api.deepinfra.com/anthropic"
# Off by default: reasoning tokens are billed as output. R4 measures whether
# turning it on is worth the cost.
DEFAULT_REASONING_EFFORT = "none"
# Fixed rather than read from ANTHROPIC_MAX_TOKENS, which is set for Claude.
# Lowered after R1b if Flash's output limit turns out to be smaller.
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
            # the environment, so a Claude key is never sent to DeepInfra. It
            # also covers whichever header DeepInfra reads; R1b checks which.
            client=Anthropic(
                api_key=api_key,
                auth_token=api_key,
                base_url=os.environ.get("DEEPINFRA_BASE_URL") or DEFAULT_BASE_URL,
            ),
            max_tokens=DEFAULT_MAX_TOKENS,
        )
        self.reasoning_effort = (
            os.environ.get("DEEPINFRA_REASONING_EFFORT") or DEFAULT_REASONING_EFFORT
        )

    def request_options(self) -> dict[str, Any]:
        # The SDK has no reasoning_effort parameter; extra_body adds the field to
        # the JSON body as it is sent.
        return {"extra_body": {"reasoning_effort": self.reasoning_effort}}
