from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models import (
    Company,
    ExtractedSignal,
    InvestmentThesis,
    SourceDocument,
    SupplyChainNode,
    ThesisAssumption,
    WeeklyReport,
)
from backend.app.schemas.workspace import (
    DashboardSourceItem,
    DashboardSummaryResponse,
)
from backend.app.services.common.read_service_helpers import (
    list_traceable_signals,
)
from backend.app.services.documents.source_document_service import (
    list_source_documents,
)
from backend.app.services.evaluation.evaluation_read_service import (
    list_evaluation_runs,
)
from backend.app.services.signals.extraction_run_service import (
    current_extraction_run_ids,
)
from backend.app.services.theses.thesis_service import (
    current_impacts_by_assumption,
    find_missing_assumptions,
)


def _count(db: Session, model: type) -> int:
    return int(db.scalar(select(func.count()).select_from(model)) or 0)


def _count_current_signals(db: Session) -> int:
    """Signals in the generation on display, the only ones any page lists."""

    return int(
        db.scalar(
            select(func.count(ExtractedSignal.id)).where(
                ExtractedSignal.extraction_run_id.in_(current_extraction_run_ids())
            )
        )
        or 0
    )


def get_dashboard_summary(
    db: Session,
) -> DashboardSummaryResponse:
    source_list = list_source_documents(db)
    evaluation_runs = list_evaluation_runs(db)
    assumptions = db.scalars(select(ThesisAssumption)).all()
    missing_assumptions = find_missing_assumptions(
        assumptions,
        current_impacts_by_assumption(db),
    )
    latest_report = db.scalar(
        select(WeeklyReport).order_by(
            WeeklyReport.end_date.desc(),
            WeeklyReport.id.desc(),
        )
    )

    return DashboardSummaryResponse(
        source_count=_count(db, SourceDocument),
        signal_count=_count_current_signals(db),
        company_count=_count(db, Company),
        node_count=_count(db, SupplyChainNode),
        thesis_count=_count(db, InvestmentThesis),
        missing_assumption_count=len(missing_assumptions),
        latest_sources=[
            DashboardSourceItem(**item.model_dump()) for item in source_list.items[:5]
        ],
        capacity_constraint_signals=list_traceable_signals(
            db,
            signal_type="capacity_constraint",
            limit=5,
        ),
        latest_evaluation_run=(
            evaluation_runs.items[0] if evaluation_runs.items else None
        ),
        latest_weekly_report_id=(latest_report.id if latest_report else None),
        latest_weekly_report_title=(latest_report.title if latest_report else None),
    )
