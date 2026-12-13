from collections.abc import Generator
from typing import Annotated

from fastapi import Header, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.ai.providers.base import LLMProvider
from backend.app.ai.providers.factory import build_llm_provider
from backend.app.ai.providers.run_guard import RunModeError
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
    try:
        return build_llm_provider()
    except RunModeError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error


def get_read_only_llm_provider() -> LLMProvider:
    """For routes that write no results, such as Ask: the run mode does not apply."""

    return build_llm_provider(read_only=True)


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
