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
    ) -> dict[str, Any]:
        """Return the input object produced by the selected LLM tool."""
