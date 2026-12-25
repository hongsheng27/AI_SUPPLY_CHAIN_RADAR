import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from backend.app.ai.providers.base import LLMProvider
from backend.app.api.dependencies import (
    get_db,
    get_embedding_provider,
    get_llm_provider,
    require_explicit_provider_action,
)
from backend.app.core.config import get_settings
from backend.app.models.thesis import InvestmentThesis
from backend.app.rag.embeddings import EmbeddingProvider
from backend.app.schemas.evidence_mapping import (
    MapEvidenceRequest,
    MapEvidenceResponse,
    MappingRunListResponse,
)
from backend.app.schemas.thesis_write import (
    ThesisConfirmRequest,
    ThesisCreateRequest,
    ThesisDecomposeResponse,
)
from backend.app.schemas.workspace import (
    ThesisDetailResponse,
    ThesisListResponse,
)
from backend.app.services.graph.entity_resolution import CompanyResolver
from backend.app.services.theses.agent_stage import (
    AgentSettings,
    advance_mapping_run,
    enable_agent_phase,
)
from backend.app.services.theses.agent_tools import hybrid_search
from backend.app.services.theses.candidate_generation import (
    RetrievalV2Strategy,
    SignalEmbeddingCache,
)
from backend.app.services.theses.evidence_mapping_service import (
    JudgeUnavailableError,
    MappingRefusedError,
    RunNotFoundError,
    StepRefusedError,
    changed_assumptions,
    open_mapping_run,
)
from backend.app.services.theses.mapping_run_read_service import (
    agent_progress,
    list_mapping_runs,
)
from backend.app.services.theses.run_ledger import read_ledger
from backend.app.services.theses.thesis_decomposition_service import (
    DecompositionOutputError,
    DecompositionRefusedError,
    decompose_thesis,
)
from backend.app.services.theses.thesis_read_service import (
    get_thesis_detail,
    list_theses,
)
from backend.app.services.theses.thesis_workflow_service import (
    ThesisTransitionError,
    archive_thesis,
    confirm_thesis,
    create_draft_thesis,
)

router = APIRouter(prefix="/theses", tags=["theses"])


@router.get("", response_model=ThesisListResponse)
def get_theses(
    db: Annotated[Session, Depends(get_db)],
) -> ThesisListResponse:
    return list_theses(db)


@router.get("/{thesis_id}", response_model=ThesisDetailResponse)
def get_thesis(
    thesis_id: Annotated[int, Path(gt=0)],
    db: Annotated[Session, Depends(get_db)],
) -> ThesisDetailResponse:
    detail = get_thesis_detail(db, thesis_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Investment thesis not found.",
        )
    return detail


# The write routes (week-10.md §2.4). Each one changes the thesis through a service
# that flushes, then commits here, and answers with the same detail the GET
# returns, so the page can render the result without a second request.


def find_thesis(db: Session, thesis_id: int) -> InvestmentThesis:
    thesis = db.get(InvestmentThesis, thesis_id)

    if thesis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Investment thesis not found.",
        )

    return thesis


def read_detail(db: Session, thesis_id: int) -> ThesisDetailResponse:
    detail = get_thesis_detail(db, thesis_id)

    # Written in this same request, and no route deletes a thesis.
    if detail is None:
        raise RuntimeError(f"Thesis {thesis_id} is missing after it was written.")

    return detail


def conflict(error: Exception) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error))


@router.post(
    "",
    response_model=ThesisDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_thesis(
    payload: ThesisCreateRequest,
    db: Annotated[Session, Depends(get_db)],
) -> ThesisDetailResponse:
    thesis = create_draft_thesis(db, raw_narrative=payload.raw_narrative)
    db.commit()

    return read_detail(db, thesis.id)


@router.post("/{thesis_id}/decompose", response_model=ThesisDecomposeResponse)
def post_decompose(
    thesis_id: Annotated[int, Path(gt=0)],
    _confirmation: Annotated[
        None,
        Depends(require_explicit_provider_action),
    ],
    db: Annotated[Session, Depends(get_db)],
    # The guarded provider, as extraction uses: the assumptions written here are
    # what evidence mapping runs on, so a trial model must not write them into
    # the official database. Ask, which writes nothing, is the exception.
    provider: Annotated[LLMProvider, Depends(get_llm_provider)],
) -> ThesisDecomposeResponse:
    thesis = find_thesis(db, thesis_id)

    try:
        outcome = decompose_thesis(db=db, thesis=thesis, provider=provider)
    except DecompositionRefusedError as error:
        raise conflict(error) from error
    except DecompositionOutputError as error:
        # The model answered, but not in a usable shape. Nothing was written, so
        # the page can offer to decompose again.
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error),
        ) from error

    db.commit()

    return ThesisDecomposeResponse(
        thesis=read_detail(db, thesis_id),
        unmatched_node_names=outcome.unmatched_node_names,
    )


@router.post("/{thesis_id}/confirm", response_model=ThesisDetailResponse)
def post_confirm(
    thesis_id: Annotated[int, Path(gt=0)],
    db: Annotated[Session, Depends(get_db)],
    payload: ThesisConfirmRequest | None = None,
) -> ThesisDetailResponse:
    thesis = find_thesis(db, thesis_id)

    try:
        confirm_thesis(
            db,
            thesis,
            title=payload.title if payload is not None else None,
        )
    except ThesisTransitionError as error:
        raise conflict(error) from error

    db.commit()

    return read_detail(db, thesis_id)


@router.post("/{thesis_id}/archive", response_model=ThesisDetailResponse)
def post_archive(
    thesis_id: Annotated[int, Path(gt=0)],
    db: Annotated[Session, Depends(get_db)],
) -> ThesisDetailResponse:
    thesis = find_thesis(db, thesis_id)

    try:
        archive_thesis(db, thesis)
    except ThesisTransitionError as error:
        raise conflict(error) from error

    db.commit()

    return read_detail(db, thesis_id)


# The theses that have a mapping step running in this process; the API runs as
# one process, so this sees every step. A step reads the pairs its run owes
# when it starts, so a second step sent while the first is judging, from a
# reloaded page or another tab, would judge the same pairs and pay twice; two
# opening steps could each find no open run and open one apiece.
_theses_stepping: set[int] = set()
_theses_stepping_lock = threading.Lock()


@contextmanager
def one_step_at_a_time(thesis_id: int) -> Iterator[None]:
    with _theses_stepping_lock:
        if thesis_id in _theses_stepping:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "A mapping step for this thesis is still running. Wait for it "
                    "to finish, reload the page, then continue the run."
                ),
            )
        _theses_stepping.add(thesis_id)

    try:
        yield
    finally:
        with _theses_stepping_lock:
            _theses_stepping.discard(thesis_id)


@router.post("/{thesis_id}/map-evidence", response_model=MapEvidenceResponse)
def post_map_evidence(
    thesis_id: Annotated[int, Path(gt=0)],
    _confirmation: Annotated[
        None,
        Depends(require_explicit_provider_action),
    ],
    db: Annotated[Session, Depends(get_db)],
    # Guarded as decompose is: a run writes the judgments every page reads, so a
    # trial model must not write them into the official database. Asked for at
    # the opening step too, so a refused run mode stops it before anything is
    # planned or paid for.
    provider: Annotated[LLMProvider, Depends(get_llm_provider)],
    embedding_provider: Annotated[
        EmbeddingProvider,
        Depends(get_embedding_provider),
    ],
    payload: MapEvidenceRequest | None = None,
) -> MapEvidenceResponse:
    """One step of a mapping run (week-10.md §2.5). Without run_id, open one."""

    thesis = find_thesis(db, thesis_id)
    request = payload or MapEvidenceRequest()

    with one_step_at_a_time(thesis.id):
        if request.run_id is not None:
            try:
                step = advance_mapping_run(
                    db=db,
                    thesis=thesis,
                    run_id=request.run_id,
                    provider=provider,
                    # Used only by an agent step's search_passages.
                    search=hybrid_search(db, embedding_provider),
                    max_pairs=request.max_pairs,
                    workers=get_settings().thesis_judge_workers,
                )
            except RunNotFoundError as error:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=str(error),
                ) from error
            except StepRefusedError as error:
                raise conflict(error) from error
            except JudgeUnavailableError as error:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=str(error),
                ) from error

            ledger = read_ledger(step.run)
            totals = ledger.totals
            return MapEvidenceResponse(
                run_id=step.run.id,
                phase=step.phase,
                done=totals.judged + totals.failed,
                total=totals.planned,
                failed=totals.failed,
                changed_assumptions=(
                    changed_assumptions(db, step.run) if step.phase == "done" else None
                ),
                agent=agent_progress(ledger),
            )

        strategy = RetrievalV2Strategy(
            resolver=CompanyResolver(db),
            embeddings=SignalEmbeddingCache(embedding_provider, db=db),
        )

        try:
            opened = open_mapping_run(
                db=db,
                thesis=thesis,
                strategy=strategy,
                provider=provider,
            )
        except MappingRefusedError as error:
            raise conflict(error) from error

        # Off unless THESIS_AGENT=on: an agent run calls the model (§2.8).
        if get_settings().thesis_agent:
            enable_agent_phase(db, opened.run, AgentSettings())

        db.commit()

        return MapEvidenceResponse(
            run_id=opened.run.id,
            phase="judging",
            done=0,
            total=opened.total_pairs,
            failed=0,
            agent=agent_progress(read_ledger(opened.run)),
        )


@router.get("/{thesis_id}/runs", response_model=MappingRunListResponse)
def get_thesis_runs(
    thesis_id: Annotated[int, Path(gt=0)],
    db: Annotated[Session, Depends(get_db)],
) -> MappingRunListResponse:
    """The thesis's mapping runs, newest first; read only (week-10.md §2.4)."""

    find_thesis(db, thesis_id)

    return list_mapping_runs(db, thesis_id)
