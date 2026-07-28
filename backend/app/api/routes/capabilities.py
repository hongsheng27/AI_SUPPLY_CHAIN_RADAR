from fastapi import APIRouter

from backend.app.core.config import (
    EmbeddingProviderName,
    LLMProviderName,
    get_settings,
)
from backend.app.schemas.workspace import ProviderCapabilitiesResponse

router = APIRouter(tags=["system"])


@router.get(
    "/capabilities",
    response_model=ProviderCapabilitiesResponse,
)
def get_provider_capabilities() -> ProviderCapabilitiesResponse:
    settings = get_settings()
    return ProviderCapabilitiesResponse(
        llm_provider=settings.llm_provider,
        embedding_provider=settings.embedding_provider,
        real_llm_enabled=(
            settings.llm_provider != LLMProviderName.MOCK
        ),
        real_embedding_enabled=(
            settings.embedding_provider != EmbeddingProviderName.MOCK
        ),
    )
