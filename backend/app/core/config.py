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


class Switch(StrEnum):
    ON = "on"
    OFF = "off"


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
        # Whether a mapping run gets its agent phase (week-10.md §2.8). Off
        # until the user turns it on: an agent run calls the model.
        self.thesis_agent = (
            Switch(os.environ.get("THESIS_AGENT", Switch.OFF)) == Switch.ON
        )


def get_settings() -> Settings:
    return Settings()
