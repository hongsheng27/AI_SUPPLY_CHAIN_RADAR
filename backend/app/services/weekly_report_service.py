from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import (
    SourceDocument,
    ThesisAssumption,
    ThesisImpact,
    WeeklyReport,
)
from backend.app.schemas.workspace import (
    WeeklyReportListResponse,
    WeeklyReportRead,
)
from backend.app.services.read_service_helpers import (
    list_traceable_signals,
)


def _report_read(report: WeeklyReport) -> WeeklyReportRead:
    return WeeklyReportRead(
        id=report.id,
        title=report.title,
        start_date=report.start_date,
        end_date=report.end_date,
        summary=report.summary,
        content=report.content,
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


def list_weekly_reports(
    db: Session,
) -> WeeklyReportListResponse:
    reports = db.scalars(
        select(WeeklyReport).order_by(
            WeeklyReport.end_date.desc(),
            WeeklyReport.id.desc(),
        )
    ).all()
    return WeeklyReportListResponse(
        items=[_report_read(report) for report in reports],
        total=len(reports),
    )


def get_weekly_report(
    db: Session,
    report_id: int,
) -> WeeklyReportRead | None:
    report = db.get(WeeklyReport, report_id)
    return _report_read(report) if report else None


def generate_weekly_report(
    db: Session,
    *,
    start_date: date,
    end_date: date,
) -> WeeklyReportRead:
    sources = db.scalars(
        select(SourceDocument).order_by(SourceDocument.id.desc())
    ).all()
    high_salience = list_traceable_signals(db, limit=50)
    high_salience = [signal for signal in high_salience if signal.salience == "high"]
    constraints = [
        signal
        for signal in high_salience
        if signal.signal_type == "capacity_constraint"
    ]

    assumptions = db.scalars(
        select(ThesisAssumption).order_by(ThesisAssumption.id)
    ).all()
    impacts = db.scalars(select(ThesisImpact).order_by(ThesisImpact.id)).all()
    impacts_by_assumption: dict[int, list[ThesisImpact]] = {}
    for impact in impacts:
        if impact.assumption_id is None:
            continue
        impacts_by_assumption.setdefault(impact.assumption_id, []).append(impact)
    missing_assumptions = [
        assumption
        for assumption in assumptions
        if not impacts_by_assumption.get(assumption.id)
    ]

    lines = [
        f"# Evidence snapshot: {start_date.isoformat()} to {end_date.isoformat()}",
        "",
        (
            "> Deterministic current-corpus snapshot. The legacy SourceDocument "
            "schema does not expose created_at, so this report does not claim "
            "that listed sources were newly ingested during this date range."
        ),
        "",
        "## Corpus",
        "",
        f"- Persisted sources: {len(sources)}",
        f"- High-salience signals: {len(high_salience)}",
        f"- Capacity-constraint signals: {len(constraints)}",
        f"- Assumptions missing evidence: {len(missing_assumptions)}",
        "",
        "## High-salience signals",
        "",
    ]
    if high_salience:
        for signal in high_salience:
            lines.append(
                f"- [{signal.signal_type}] {signal.summary} "
                f"(SourceDocument #{signal.source_document_id}: "
                f"{signal.source_title})"
            )
    else:
        lines.append("- No persisted high-salience signals.")

    lines.extend(["", "## Capacity constraints", ""])
    if constraints:
        for signal in constraints:
            lines.append(
                f"- {signal.summary} (SourceDocument #{signal.source_document_id})"
            )
    else:
        lines.append("- No persisted capacity-constraint signals.")

    lines.extend(["", "## Per-assumption evidence", ""])
    if assumptions:
        for assumption in assumptions:
            assumption_impacts = impacts_by_assumption.get(
                assumption.id,
                [],
            )
            if not assumption_impacts:
                lines.append(
                    f"- Assumption #{assumption.id}: missing evidence — "
                    f"{assumption.description}"
                )
                continue
            impact_labels = ", ".join(impact.impact for impact in assumption_impacts)
            lines.append(
                f"- Assumption #{assumption.id}: {impact_labels} — "
                f"{assumption.description}"
            )
    else:
        lines.append("- No tracked thesis assumptions.")

    lines.extend(["", "## Source list", ""])
    if sources:
        for source in sources:
            lines.append(f"- SourceDocument #{source.id}: {source.title}")
    else:
        lines.append("- No persisted sources.")

    title = f"Weekly evidence snapshot · {end_date.isoformat()}"
    summary = (
        f"{len(sources)} sources, {len(high_salience)} high-salience signals, "
        f"and {len(missing_assumptions)} assumptions missing evidence."
    )
    report = WeeklyReport(
        title=title,
        start_date=start_date,
        end_date=end_date,
        summary=summary,
        content="\n".join(lines),
    )
    db.add(report)
    db.flush()
    db.commit()
    db.refresh(report)
    return _report_read(report)
