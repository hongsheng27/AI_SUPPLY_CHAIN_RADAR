from backend.app.ai.providers.base import LLMProvider
from backend.app.ai.providers.claude_provider import ClaudeProvider
from backend.app.ai.providers.deepinfra_provider import DeepInfraProvider
from backend.app.ai.providers.mock_provider import MockProvider
from backend.app.core.config import LLMProviderName, get_settings


def build_llm_provider() -> LLMProvider:
    settings = get_settings()

    if settings.llm_provider == LLMProviderName.MOCK:
        return MockProvider()

    if settings.llm_provider == LLMProviderName.CLAUDE:
        return ClaudeProvider()

    if settings.llm_provider == LLMProviderName.DEEPINFRA:
        return DeepInfraProvider()

    raise ValueError(f"Unsupported LLM_PROVIDER: {settings.llm_provider}")

