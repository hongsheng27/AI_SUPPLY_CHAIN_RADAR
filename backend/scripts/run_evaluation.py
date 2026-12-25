import argparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.ai.prompts.extract_signal import (
    build_extract_signal_prompt_template,
)
from backend.app.ai.providers.factory import build_llm_provider
from backend.app.core.database import SessionLocal
from backend.app.models.evaluation import EvaluationCase, EvaluationRun
from backend.app.models.prompt_version import PromptVersion
from backend.app.models.source_document import SourceDocument
from backend.app.schemas.evaluation import EvaluationRunCreate
from backend.app.services.evaluation.evaluation_service import (
    calculate_evaluation_metrics,
    collect_false_positive_signals,
    evaluate_group_with_provider,
    group_evaluation_cases,
    persist_group_evaluation,
)

COUNT_KEYS = {
    "total_cases",
    "passed_cases",
    "partial_cases",
    "failed_cases",
}


def validate_prompt_version(
    db: Session,
    prompt_version_id: int,
) -> PromptVersion:
    prompt_version = db.get(PromptVersion, prompt_version_id)

    if prompt_version is None:
        raise RuntimeError(f"PromptVersion {prompt_version_id} not found.")

    if prompt_version.task_type != "signal_extraction":
        raise RuntimeError(
            f"PromptVersion {prompt_version_id} has task_type "
            f"{prompt_version.task_type!r}; "
            "expected 'signal_extraction'."
        )

    current_template = build_extract_signal_prompt_template()

    if prompt_version.prompt_text != current_template:
        raise RuntimeError(
            f"PromptVersion {prompt_version_id} does not match "
            "the current signal extraction prompt template. "
            "Create a new PromptVersion."
        )

    return prompt_version


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run extraction evaluation over all golden cases."
    )
    parser.add_argument(
        "--prompt-version-id",
        type=int,
        default=None,
        help="Optional PromptVersion ID used by this evaluation run.",
    )
    args = parser.parse_args()

    provider = build_llm_provider()
    provider_name = provider.__class__.__name__
    model_name = getattr(provider, "model", None) or provider_name
    model_parameters = {
        "temperature": getattr(provider, "temperature", None),
        "max_tokens": getattr(provider, "max_tokens", None),
    }

    with SessionLocal() as db:
        try:
            if args.prompt_version_id is not None:
                validate_prompt_version(
                    db,
                    args.prompt_version_id,
                )
            cases = list(db.scalars(select(EvaluationCase).order_by(EvaluationCase.id)))

            if not cases:
                raise RuntimeError("No EvaluationCase rows found.")

            run_data = EvaluationRunCreate(
                prompt_version_id=args.prompt_version_id,
                model_provider=provider_name,
                model_name=model_name,
            )
            evaluation_run = EvaluationRun(
                **run_data.model_dump(mode="json"),
            )
            db.add(evaluation_run)
            db.flush()

            grouped_cases = group_evaluation_cases(cases)
            group_results = []

            for (
                source_document_id,
                _input_text,
            ), case_group in grouped_cases.items():
                if source_document_id is None:
                    raise RuntimeError(
                        "EvaluationCase must reference a SourceDocument."
                    )

                source_document = db.get(
                    SourceDocument,
                    source_document_id,
                )

                if source_document is None:
                    raise RuntimeError(
                        f"SourceDocument {source_document_id} not found."
                    )

                group_result = evaluate_group_with_provider(
                    db=db,
                    cases=case_group,
                    source_document=source_document,
                    provider=provider,
                )
                group_results.append(group_result)

                persist_group_evaluation(
                    db=db,
                    evaluation_run_id=evaluation_run.id,
                    group=group_result,
                )

            metrics = calculate_evaluation_metrics(group_results)
            false_positive_signals = collect_false_positive_signals(
                group_results,
            )
            evaluation_run.total_cases = int(metrics["total_cases"])
            evaluation_run.passed_cases = int(metrics["passed_cases"])
            evaluation_run.partial_cases = int(metrics["partial_cases"])
            evaluation_run.failed_cases = int(metrics["failed_cases"])
            evaluation_run.metrics = {
                key: value for key, value in metrics.items() if key not in COUNT_KEYS
            }
            evaluation_run.metrics["false_positive_signals"] = false_positive_signals
            evaluation_run.metrics["model_parameters"] = model_parameters
            stored_metrics = dict(evaluation_run.metrics or {})
            db.commit()

            run_id = evaluation_run.id

        except Exception:
            db.rollback()
            raise

    print(f"EvaluationRun id={run_id}")
    print(f"provider={provider_name}")
    print(f"model={model_name}")
    print(f"groups={len(grouped_cases)}")
    print(f"total_cases={metrics['total_cases']}")
    print(f"passed_cases={metrics['passed_cases']}")
    print(f"partial_cases={metrics['partial_cases']}")
    print(f"failed_cases={metrics['failed_cases']}")
    print(f"metrics={stored_metrics}")


if __name__ == "__main__":
    main()
