import os
from enum import StrEnum


class LLMProviderName(StrEnum):
    MOCK = "mock"
    CLAUDE = "claude"
    DEEPINFRA = "deepinfra"


class EmbeddingProviderName(StrEnum):
    MOCK = "mock"
    VOYAGE = "voyage"


class LLMRunMode(StrEnum):
    DEV = "dev"
    FINAL = "final"


class Settings:
    def __init__(self) -> None:
        self.llm_provider = LLMProviderName(
            os.environ.get("LLM_PROVIDER", LLMProviderName.MOCK)
        )
        self.embedding_provider = EmbeddingProviderName(
            os.environ.get(
                "EMBEDDING_PROVIDER",
                EmbeddingProviderName.MOCK,
            )
        )
        self.llm_run_mode = LLMRunMode(os.environ.get("LLM_RUN_MODE", LLMRunMode.DEV))


def get_settings() -> Settings:
    return Settings()
