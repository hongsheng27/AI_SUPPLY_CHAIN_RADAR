from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.ai.providers.base import LLMProvider
from backend.app.api.dependencies import (
    get_db,
    get_embedding_provider,
    get_read_only_llm_provider,
    require_explicit_provider_action,
)
from backend.app.rag.embeddings import EmbeddingProvider
from backend.app.schemas.workspace import (
    AskActionResponse,
    AskRequest,
)
from backend.app.services.ask.ask_service import answer_question

router = APIRouter(prefix="/ask", tags=["ask"])


@router.post("", response_model=AskActionResponse)
def ask_with_evidence(
    payload: AskRequest,
    _confirmation: Annotated[
        None,
        Depends(require_explicit_provider_action),
    ],
    db: Annotated[Session, Depends(get_db)],
    embedding_provider: Annotated[
        EmbeddingProvider,
        Depends(get_embedding_provider),
    ],
    llm_provider: Annotated[
        LLMProvider,
        Depends(get_read_only_llm_provider),
    ],
) -> AskActionResponse:
    result = answer_question(
        db=db,
        question=payload.question,
        embedding_provider=embedding_provider,
        llm_provider=llm_provider,
        top_k=payload.top_k,
    )
    return AskActionResponse(
        provider_mode=llm_provider.__class__.__name__,
        result=result,
    )
