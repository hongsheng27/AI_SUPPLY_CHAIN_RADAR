from collections.abc import Generator
from typing import Annotated

from fastapi import Header, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.ai.providers.base import LLMProvider
from backend.app.ai.providers.factory import build_llm_provider
from backend.app.core.database import SessionLocal
from backend.app.rag.embeddings import (
    EmbeddingProvider,
    build_embedding_provider,
)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


def get_llm_provider() -> LLMProvider:
    return build_llm_provider()


def get_embedding_provider() -> EmbeddingProvider:
    return build_embedding_provider()


def require_explicit_provider_action(
    confirmation: Annotated[
        str | None,
        Header(alias="X-Confirm-Provider-Action"),
    ] = None,
) -> None:
    if confirmation != "true":
        raise HTTPException(
            status_code=status.HTTP_428_PRECONDITION_REQUIRED,
            detail="Explicit provider action confirmation is required.",
        )
