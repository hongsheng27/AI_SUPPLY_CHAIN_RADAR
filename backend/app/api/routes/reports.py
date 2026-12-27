from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_db
from backend.app.schemas.workspace import (
    WeeklyReportCreateRequest,
    WeeklyReportListResponse,
    WeeklyReportRead,
)
from backend.app.services.reports.weekly_report_service import (
    generate_weekly_report,
    get_weekly_report,
    list_weekly_reports,
)

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("", response_model=WeeklyReportListResponse)
def get_reports(
    db: Annotated[Session, Depends(get_db)],
) -> WeeklyReportListResponse:
    return list_weekly_reports(db)


@router.post(
    "",
    response_model=WeeklyReportRead,
    status_code=status.HTTP_201_CREATED,
)
def create_report(
    payload: WeeklyReportCreateRequest,
    db: Annotated[Session, Depends(get_db)],
) -> WeeklyReportRead:
    return generate_weekly_report(
        db,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )


@router.get("/{report_id}", response_model=WeeklyReportRead)
def get_report(
    report_id: Annotated[int, Path(gt=0)],
    db: Annotated[Session, Depends(get_db)],
) -> WeeklyReportRead:
    report = get_weekly_report(db, report_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Weekly report not found.",
        )
    return report
