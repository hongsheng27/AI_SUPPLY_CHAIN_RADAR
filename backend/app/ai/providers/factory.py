import os

from backend.app.ai.providers.base import LLMProvider
from backend.app.ai.providers.claude_provider import ClaudeProvider
from backend.app.ai.providers.deepinfra_provider import DeepInfraProvider
from backend.app.ai.providers.mock_provider import MockProvider
from backend.app.ai.providers.run_guard import check_run_mode
from backend.app.core.config import LLMProviderName, get_settings


def build_llm_provider(*, read_only: bool = False) -> LLMProvider:
    """The configured provider, refused if the run mode does not allow it.

    read_only is for callers that write no results, such as Ask: they cannot
    overwrite anything, so the run mode does not apply to them.
    """

    settings = get_settings()

    if settings.llm_provider == LLMProviderName.MOCK:
        return MockProvider()

    if settings.llm_provider == LLMProviderName.CLAUDE:
        provider: ClaudeProvider = ClaudeProvider()
    elif settings.llm_provider == LLMProviderName.DEEPINFRA:
        provider = DeepInfraProvider()
    else:
        raise ValueError(f"Unsupported LLM_PROVIDER: {settings.llm_provider}")

    if not read_only:
        check_run_mode(
            run_mode=settings.llm_run_mode,
            model=provider.model,
            database_url=os.environ.get("DATABASE_URL"),
        )

    return provider
