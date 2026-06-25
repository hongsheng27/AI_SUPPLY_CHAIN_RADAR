import os
from enum import StrEnum


class LLMProviderName(StrEnum):
    MOCK = "mock"
    CLAUDE = "claude"


class Settings:
    def __init__(self) -> None:
        self.llm_provider = LLMProviderName(
            os.environ.get("LLM_PROVIDER", LLMProviderName.MOCK)
        )


def get_settings() -> Settings:
    return Settings()

