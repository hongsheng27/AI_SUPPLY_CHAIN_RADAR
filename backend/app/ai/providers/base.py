from abc import ABC, abstractmethod
from typing import Any


class LLMProvider(ABC):
    last_usage: dict[str, int] | None = None

    @abstractmethod
    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict[str, Any],
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict[str, Any]:
        """Return the input object produced by the selected LLM tool.

        ``cache_prefix`` names the leading part of ``prompt`` that is identical on
        every call, so a provider that supports prompt caching can mark it. Ignoring
        it must not change the result: it is a cost optimisation, and a provider
        that cannot cache simply sends the prompt whole.
        """
