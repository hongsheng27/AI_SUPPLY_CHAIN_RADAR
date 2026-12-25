from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_db
from backend.app.schemas.workspace import (
    CompanyDetailResponse,
    CompanyListResponse,
)
from backend.app.services.graph.graph_read_service import (
    get_company_detail,
    list_companies,
)

router = APIRouter(prefix="/companies", tags=["companies"])


@router.get("", response_model=CompanyListResponse)
def get_companies(
    db: Annotated[Session, Depends(get_db)],
) -> CompanyListResponse:
    return list_companies(db)


@router.get("/{company_id}", response_model=CompanyDetailResponse)
def get_company(
    company_id: Annotated[int, Path(gt=0)],
    db: Annotated[Session, Depends(get_db)],
) -> CompanyDetailResponse:
    detail = get_company_detail(db, company_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found.",
        )
    return detail
