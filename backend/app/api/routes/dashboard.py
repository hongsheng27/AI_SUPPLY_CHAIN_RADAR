from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_db
from backend.app.schemas.workspace import DashboardSummaryResponse
from backend.app.services.reports.dashboard_service import get_dashboard_summary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardSummaryResponse)
def get_dashboard(
    db: Annotated[Session, Depends(get_db)],
) -> DashboardSummaryResponse:
    return get_dashboard_summary(db)
