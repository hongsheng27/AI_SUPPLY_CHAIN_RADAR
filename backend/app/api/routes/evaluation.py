from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_db
from backend.app.schemas.workspace import (
    EvaluationRunDetailResponse,
    EvaluationRunListResponse,
)
from backend.app.services.evaluation.evaluation_read_service import (
    get_evaluation_run_detail,
    list_evaluation_runs,
)

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


@router.get("", response_model=EvaluationRunListResponse)
def get_evaluation_runs(
    db: Annotated[Session, Depends(get_db)],
) -> EvaluationRunListResponse:
    return list_evaluation_runs(db)


@router.get(
    "/{run_id}",
    response_model=EvaluationRunDetailResponse,
)
def get_evaluation_run(
    run_id: Annotated[int, Path(gt=0)],
    db: Annotated[Session, Depends(get_db)],
) -> EvaluationRunDetailResponse:
    detail = get_evaluation_run_detail(db, run_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evaluation run not found.",
        )
    return detail
