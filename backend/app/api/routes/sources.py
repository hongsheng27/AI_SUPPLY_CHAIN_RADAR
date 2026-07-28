from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    Response,
    status,
)
from sqlalchemy.orm import Session

from backend.app.ai.providers.base import LLMProvider
from backend.app.api.dependencies import (
    get_db,
    get_embedding_provider,
    get_llm_provider,
    require_explicit_provider_action,
)
from backend.app.models import SourceDocument
from backend.app.rag.embeddings import EmbeddingProvider
from backend.app.schemas.source_create import (
    ManualSourceCreateRequest,
    ManualSourceCreateResponse,
)
from backend.app.schemas.source_detail import (
    IndexSourceResponse,
    SourceDetailResponse,
)
from backend.app.schemas.source_document import (
    SourceDocumentCreate,
    SourceListResponse,
)
from backend.app.schemas.workspace import ExtractSourceResponse
from backend.app.services.extraction_run_service import (
    run_source_extraction,
)
from backend.app.services.source_document_service import (
    get_or_create_source_document,
    get_source_detail,
    list_source_documents,
)
from backend.app.services.source_index_service import (
    index_source_document,
)

router = APIRouter(
    prefix="/sources",
    tags=["sources"],
)


@router.get(
    "",
    response_model=SourceListResponse,
)
def get_sources(
    db: Annotated[Session, Depends(get_db)],
) -> SourceListResponse:
    return list_source_documents(db)


@router.post(
    "",
    response_model=ManualSourceCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_manual_source(
    payload: ManualSourceCreateRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> ManualSourceCreateResponse:
    source_document, created = get_or_create_source_document(
        db,
        SourceDocumentCreate(
            title=payload.title,
            source_type=payload.source_type,
            url=payload.url,
            published_at=None,
            raw_text=payload.raw_text,
        ),
    )

    if created:
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise
    else:
        response.status_code = status.HTTP_200_OK

    source_detail = get_source_detail(
        db,
        source_document.id,
    )

    if source_detail is None:
        raise RuntimeError(
            "Created source document could not be reloaded.",
        )

    return ManualSourceCreateResponse(
        created=created,
        source=source_detail,
    )


@router.get(
    "/{source_id}",
    response_model=SourceDetailResponse,
)
def get_source(
    source_id: Annotated[int, Path(gt=0)],
    db: Annotated[Session, Depends(get_db)],
) -> SourceDetailResponse:
    source_detail = get_source_detail(db, source_id)

    if source_detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source document not found.",
        )

    return source_detail


@router.post(
    "/{source_id}/extract",
    response_model=ExtractSourceResponse,
)
def extract_source(
    source_id: Annotated[int, Path(gt=0)],
    _confirmation: Annotated[
        None,
        Depends(require_explicit_provider_action),
    ],
    db: Annotated[Session, Depends(get_db)],
    provider: Annotated[
        LLMProvider,
        Depends(get_llm_provider),
    ],
) -> ExtractSourceResponse:
    source = db.get(SourceDocument, source_id)
    if source is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source document not found.",
        )
    outcome = run_source_extraction(
        db=db,
        source=source,
        provider=provider,
    )
    return ExtractSourceResponse(
        source_id=source.id,
        extraction_run_id=outcome.run.id,
        status=outcome.run.status,
        persisted_signal_count=outcome.persisted_signal_count,
        rejected_signal_count=outcome.rejected_signal_count,
    )


@router.post(
    "/{source_id}/index",
    response_model=IndexSourceResponse,
)
def index_source(
    source_id: Annotated[int, Path(gt=0)],
    _confirmation: Annotated[
        None,
        Depends(require_explicit_provider_action),
    ],
    db: Annotated[Session, Depends(get_db)],
    provider: Annotated[
        EmbeddingProvider,
        Depends(get_embedding_provider),
    ],
) -> IndexSourceResponse:
    source = db.get(SourceDocument, source_id)
    if source is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source document not found.",
        )

    outcome = index_source_document(
        db=db,
        source=source,
        provider=provider,
    )

    return IndexSourceResponse(
        source_id=source.id,
        status=outcome.status.status,
        chunk_count=outcome.status.chunk_count,
        embedded_chunk_count=outcome.status.embedded_chunk_count,
        created_chunk_count=outcome.created_chunk_count,
        newly_embedded_chunk_count=(
            outcome.newly_embedded_chunk_count
        ),
        embedding_provider=outcome.embedding_provider,
        embedding_model=outcome.embedding_model,
    )
