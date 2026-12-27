import copy
from abc import ABC, abstractmethod
from typing import Any

from backend.app.ai.providers.turns import AssistantTurn, Message


class ProviderUnavailableError(RuntimeError):
    """The model service gave no answer: no connection, or an error status
    after the SDK's own retries.

    Not for an answer that cannot be used. That is the caller's to judge, since
    trying again or skipping one item may be enough, while every call after
    this error would meet the same one.
    """


class LLMProvider(ABC):
    last_usage: dict[str, int] | None = None

    def for_thread(self) -> "LLMProvider":
        """The provider one worker thread calls through, when calls run at once.

        A call leaves its usage on the provider (last_usage), where the run's
        trace reads it, so threads sharing one provider would read each
        other's. A shallow copy keeps that per thread and shares the rest, the
        HTTP client included, which serves several threads at once.
        """

        return copy.copy(self)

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

    def complete_turn(
        self,
        *,
        system: str,
        conversation: list[Message],
        tools: list[dict[str, Any]],
    ) -> AssistantTurn:
        """One agent turn: the model reads the conversation and either asks for
        tools or ends its turn. tool_choice is left to the model.

        The loop around it lives outside the provider (10.27), so budgets, tool
        dispatch and stop conditions are written once for every provider. The
        provider only translates the neutral conversation into its own request
        and the reply back into an AssistantTurn, and reports usage the way
        generate_tool_input does.

        Not abstract: only the providers that run the agent implement it, and
        a provider that does not names itself in the error.
        """

        raise NotImplementedError(f"{type(self).__name__} does not run agent turns.")
