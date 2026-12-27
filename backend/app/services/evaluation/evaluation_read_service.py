import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from backend.app.models import (
    Company,
    EvaluationCase,
    EvaluationResult,
    EvaluationRun,
    PromptVersion,
    SourceDocument,
    SupplyChainNode,
)
from backend.app.schemas.workspace import (
    EvaluationResultRead,
    EvaluationRunDetailResponse,
    EvaluationRunListItem,
    EvaluationRunListResponse,
)

LIMITATION_NOTE = (
    "Runs 7 and 8 are five-case end-to-end baselines. Their scores include "
    "exact company/node resolution limits and are not pure LLM-quality or "
    "statistical claims."
)


def _run_item(
    run: EvaluationRun,
    prompt: PromptVersion | None,
) -> EvaluationRunListItem:
    return EvaluationRunListItem(
        id=run.id,
        prompt_version_id=run.prompt_version_id,
        prompt_name=prompt.name if prompt else None,
        prompt_version=prompt.version if prompt else None,
        model_provider=run.model_provider,
        model_name=run.model_name,
        total_cases=run.total_cases,
        passed_cases=run.passed_cases,
        partial_cases=run.partial_cases,
        failed_cases=run.failed_cases,
        metrics=run.metrics,
        created_at=run.created_at,
    )


def list_evaluation_runs(
    db: Session,
) -> EvaluationRunListResponse:
    rows = db.execute(
        select(EvaluationRun, PromptVersion)
        .outerjoin(
            PromptVersion,
            PromptVersion.id == EvaluationRun.prompt_version_id,
        )
        .order_by(EvaluationRun.id.desc())
    ).all()
    items = [_run_item(run, prompt) for run, prompt in rows]
    labeled_case_count = int(
        db.scalar(select(func.count()).select_from(EvaluationCase)) or 0
    )
    return EvaluationRunListResponse(
        items=items,
        total=len(items),
        labeled_case_count=labeled_case_count,
        limitation_note=LIMITATION_NOTE,
    )


def _field_matches(notes: str | None) -> dict[str, bool] | None:
    if notes is None:
        return None
    try:
        parsed = json.loads(notes)
    except (TypeError, json.JSONDecodeError):
        return None
    field_matches = parsed.get("field_matches")
    return field_matches if isinstance(field_matches, dict) else None


def get_evaluation_run_detail(
    db: Session,
    run_id: int,
) -> EvaluationRunDetailResponse | None:
    run_row = db.execute(
        select(EvaluationRun, PromptVersion)
        .outerjoin(
            PromptVersion,
            PromptVersion.id == EvaluationRun.prompt_version_id,
        )
        .where(EvaluationRun.id == run_id)
    ).one_or_none()
    if run_row is None:
        return None
    run, prompt = run_row

    expected_company = aliased(Company)
    actual_company = aliased(Company)
    expected_node = aliased(SupplyChainNode)
    actual_node = aliased(SupplyChainNode)
    rows = db.execute(
        select(
            EvaluationResult,
            EvaluationCase,
            SourceDocument.title,
            expected_company.name,
            actual_company.name,
            expected_node.name,
            actual_node.name,
        )
        .join(
            EvaluationCase,
            EvaluationCase.id == EvaluationResult.evaluation_case_id,
        )
        .outerjoin(
            SourceDocument,
            SourceDocument.id == EvaluationCase.source_document_id,
        )
        .outerjoin(
            expected_company,
            expected_company.id == EvaluationCase.expected_company_id,
        )
        .outerjoin(
            actual_company,
            actual_company.id == EvaluationResult.actual_company_id,
        )
        .outerjoin(
            expected_node,
            expected_node.id == EvaluationCase.expected_node_id,
        )
        .outerjoin(
            actual_node,
            actual_node.id == EvaluationResult.actual_node_id,
        )
        .where(EvaluationResult.evaluation_run_id == run_id)
        .order_by(EvaluationCase.id)
    ).all()

    results = [
        EvaluationResultRead(
            id=result.id,
            evaluation_case_id=case.id,
            source_document_id=case.source_document_id,
            source_title=source_title,
            input_text=case.input_text,
            expected_company_id=case.expected_company_id,
            expected_company_name=expected_company_name,
            actual_company_id=result.actual_company_id,
            actual_company_name=actual_company_name,
            expected_node_id=case.expected_node_id,
            expected_node_name=expected_node_name,
            actual_node_id=result.actual_node_id,
            actual_node_name=actual_node_name,
            expected_signal_type=case.expected_signal_type,
            actual_signal_type=result.actual_signal_type,
            expected_sentiment=case.expected_sentiment,
            actual_sentiment=result.actual_sentiment,
            expected_evidence_level=case.expected_evidence_level,
            actual_evidence_level=result.actual_evidence_level,
            expected_evidence_directness=case.expected_evidence_directness,
            actual_evidence_directness=result.actual_evidence_directness,
            expected_salience=case.expected_salience,
            actual_salience=result.actual_salience,
            result=result.result,
            field_matches=_field_matches(result.notes),
            notes=result.notes,
        )
        for (
            result,
            case,
            source_title,
            expected_company_name,
            actual_company_name,
            expected_node_name,
            actual_node_name,
        ) in rows
    ]

    return EvaluationRunDetailResponse(
        **_run_item(run, prompt).model_dump(),
        results=results,
        limitation_note=LIMITATION_NOTE,
    )
