from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_db
from backend.app.schemas.workspace import (
    ThesisDetailResponse,
    ThesisListResponse,
)
from backend.app.services.thesis_read_service import (
    get_thesis_detail,
    list_theses,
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
