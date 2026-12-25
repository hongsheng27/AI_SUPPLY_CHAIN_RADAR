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
from backend.app.schemas.source_batch import (
    BatchExtractSourcesRequest,
    BatchExtractSourcesResponse,
    BatchIndexSourcesRequest,
    BatchIndexSourcesResponse,
)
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
from backend.app.services.documents.batch_index_service import run_batch_source_indexing
from backend.app.services.documents.batch_source_selection_service import (
    SourceDocumentsNotFoundError,
)
from backend.app.services.documents.source_document_service import (
    backfill_missing_source_metadata,
    get_or_create_source_document,
    get_source_detail,
    list_source_documents,
)
from backend.app.services.documents.source_index_service import (
    index_source_document,
)
from backend.app.services.signals.batch_extraction_service import (
    run_batch_source_extraction,
)
from backend.app.services.signals.extraction_run_service import (
    ExtractionRunFailedError,
    run_source_extraction,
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
    source_input = SourceDocumentCreate(
        title=payload.title,
        source_name=payload.source_name,
        source_type=payload.source_type,
        url=payload.url,
        published_at=payload.published_at,
        retrieved_at=payload.retrieved_at,
        language=payload.language,
        region=payload.region,
        raw_text=payload.raw_text,
    )
    source_document, created = get_or_create_source_document(
        db,
        source_input,
    )
    metadata_updated = False

    if not created:
        metadata_updated = backfill_missing_source_metadata(
            source_document,
            source_input,
        )

    if created or metadata_updated:
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise

    if not created:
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


@router.post(
    "/extract-all",
    response_model=BatchExtractSourcesResponse,
)
def extract_all_sources(
    _confirmation: Annotated[
        None,
        Depends(require_explicit_provider_action),
    ],
    db: Annotated[Session, Depends(get_db)],
    provider: Annotated[
        LLMProvider,
        Depends(get_llm_provider),
    ],
    payload: BatchExtractSourcesRequest | None = None,
) -> BatchExtractSourcesResponse:
    try:
        return run_batch_source_extraction(
            db=db,
            provider=provider,
            source_ids=(payload.source_ids if payload is not None else None),
        )
    except SourceDocumentsNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "message": "One or more source documents were not found.",
                "source_ids": exc.source_ids,
            },
        ) from exc


@router.post(
    "/index-all",
    response_model=BatchIndexSourcesResponse,
)
def index_all_sources(
    _confirmation: Annotated[
        None,
        Depends(require_explicit_provider_action),
    ],
    db: Annotated[Session, Depends(get_db)],
    provider: Annotated[
        EmbeddingProvider,
        Depends(get_embedding_provider),
    ],
    payload: BatchIndexSourcesRequest | None = None,
) -> BatchIndexSourcesResponse:
    try:
        return run_batch_source_indexing(
            db=db,
            provider=provider,
            source_ids=(payload.source_ids if payload is not None else None),
        )
    except SourceDocumentsNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "message": "One or more source documents were not found.",
                "source_ids": exc.source_ids,
            },
        ) from exc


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
    try:
        outcome = run_source_extraction(
            db=db,
            source=source,
            provider=provider,
        )
    except ExtractionRunFailedError as error:
        # Refused before a run existed, or a run that started and failed.
        raise HTTPException(
            status_code=(
                status.HTTP_409_CONFLICT
                if error.run_id is None
                else status.HTTP_502_BAD_GATEWAY
            ),
            detail=str(error),
        ) from error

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
