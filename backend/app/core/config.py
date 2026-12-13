import os
from enum import StrEnum


class LLMProviderName(StrEnum):
    MOCK = "mock"
    CLAUDE = "claude"
    DEEPINFRA = "deepinfra"


class EmbeddingProviderName(StrEnum):
    MOCK = "mock"
    VOYAGE = "voyage"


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


def get_settings() -> Settings:
    return Settings()
