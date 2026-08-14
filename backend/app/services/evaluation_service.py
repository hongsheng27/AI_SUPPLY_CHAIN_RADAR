import json
from dataclasses import dataclass

from sqlalchemy.orm import Session

from backend.app.ai.providers.base import LLMProvider
from backend.app.models.evaluation import EvaluationCase, EvaluationResult
from backend.app.models.source_document import SourceDocument
from backend.app.schemas.evaluation import (
    EvaluationResultCreate,
    EvaluationResultStatus,
)
from backend.app.schemas.extracted_signal import ExtractedSignalCreate
from backend.app.services.dedupe import dedupe_signals
from backend.app.services.extraction_service import extract_signals_from_source
from backend.app.services.graph_mapping import map_signal_to_graph
from backend.app.services.grounding import filter_grounded_signals

CaseGroupKey = tuple[int | None, str]


@dataclass(frozen=True)
class MappedActualSignal:
    company_id: int | None
    node_id: int | None
    signal: ExtractedSignalCreate


@dataclass(frozen=True)
class CaseEvaluation:
    case: EvaluationCase
    actual_index: int | None
    field_matches: dict[str, bool] | None
    result: EvaluationResultStatus


@dataclass(frozen=True)
class GroupEvaluation:
    case_evaluations: list[CaseEvaluation]
    actual_signals: list[MappedActualSignal]
    used_indexes: set[int]
    rejected_signal_count: int


EVALUATED_FIELDS = (
    "company",
    "node",
    "signal_type",
    "sentiment",
    "evidence_level",
    "evidence_directness",
    "salience",
)


def group_evaluation_cases(
    cases: list[EvaluationCase],
) -> dict[CaseGroupKey, list[EvaluationCase]]:
    groups: dict[CaseGroupKey, list[EvaluationCase]] = {}

    for case in cases:
        key = case.source_document_id, case.input_text
        if key not in groups:
            groups[key] = []
        groups[key].append(case)

    return groups


def find_exact_match(
    case: EvaluationCase,
    actual_signals: list[MappedActualSignal],
    used_indexes: set[int],
) -> int | None:
    for index, actual in enumerate(actual_signals):
        if index in used_indexes:
            continue
        if (
            actual.company_id == case.expected_company_id
            and actual.node_id == case.expected_node_id
            and actual.signal.signal_type.value == case.expected_signal_type
        ):
            return index

    return None


def find_company_node_match(
    case: EvaluationCase,
    actual_signals: list[MappedActualSignal],
    used_indexes: set[int],
) -> int | None:
    for index, actual in enumerate(actual_signals):
        if index in used_indexes:
            continue

        if (
            actual.company_id == case.expected_company_id
            and actual.node_id == case.expected_node_id
        ):
            return index

    return None


# The four annotation fields a case may leave unlabelled. company, node and
# signal_type are excluded on purpose: a NULL expected_company_id means "the text
# names no company", which is a judgement, not a missing one.
OPTIONAL_FIELDS = ("sentiment", "evidence_level", "evidence_directness", "salience")


def compare_signal_fields(
    case: EvaluationCase,
    actual: MappedActualSignal,
) -> dict[str, bool | None]:
    """Field-by-field comparison. None means the case did not label the field.

    Unlabelled is distinct from wrong. The held-out set annotates only company,
    node and signal_type, because that triple is what a labeller can decide from
    the source text alone in the time available. Comparing the model's sentiment
    against a NULL expectation would score it against no opinion and report the
    result as a failure -- 19 cases could never reach exact match, and the number
    would look like a model that got everything wrong.
    """

    matches: dict[str, bool | None] = {
        "company": actual.company_id == case.expected_company_id,
        "node": actual.node_id == case.expected_node_id,
        "signal_type": (actual.signal.signal_type.value == case.expected_signal_type),
        "sentiment": (actual.signal.sentiment.value == case.expected_sentiment),
        "evidence_level": (
            actual.signal.evidence_level.value == case.expected_evidence_level
        ),
        "evidence_directness": (
            actual.signal.evidence_directness.value == case.expected_evidence_directness
        ),
        "salience": (actual.signal.salience.value == case.expected_salience),
    }

    for field in OPTIONAL_FIELDS:
        if getattr(case, f"expected_{field}") is None:
            matches[field] = None

    return matches


def classify_field_matches(
    field_matches: dict[str, bool | None],
) -> EvaluationResultStatus:
    labelled = [value for value in field_matches.values() if value is not None]

    if all(labelled):
        return EvaluationResultStatus.PASS

    if field_matches["company"] and field_matches["node"]:
        return EvaluationResultStatus.PARTIAL

    return EvaluationResultStatus.FAIL


def evaluate_case_group(
    cases: list[EvaluationCase],
    actual_signals: list[MappedActualSignal],
) -> tuple[list[CaseEvaluation], set[int]]:
    used_indexes: set[int] = set()
    matched_indexes: dict[int, int] = {}

    # 第一輪：所有 cases 優先尋找 exact match。
    for case_index, case in enumerate(cases):
        actual_index = find_exact_match(
            case=case,
            actual_signals=actual_signals,
            used_indexes=used_indexes,
        )

        if actual_index is None:
            continue

        matched_indexes[case_index] = actual_index
        used_indexes.add(actual_index)

    # 第二輪：尚未配對的 cases 才使用 fallback match。
    for case_index, case in enumerate(cases):
        if case_index in matched_indexes:
            continue

        actual_index = find_company_node_match(
            case=case,
            actual_signals=actual_signals,
            used_indexes=used_indexes,
        )

        if actual_index is None:
            continue

        matched_indexes[case_index] = actual_index
        used_indexes.add(actual_index)

    evaluations: list[CaseEvaluation] = []

    # 將配對結果轉成 pass / partial / fail。
    for case_index, case in enumerate(cases):
        actual_index = matched_indexes.get(case_index)

        if actual_index is None:
            evaluations.append(
                CaseEvaluation(
                    case=case,
                    actual_index=None,
                    field_matches=None,
                    result=EvaluationResultStatus.FAIL,
                )
            )
            continue

        field_matches = compare_signal_fields(
            case=case,
            actual=actual_signals[actual_index],
        )

        evaluations.append(
            CaseEvaluation(
                case=case,
                actual_index=actual_index,
                field_matches=field_matches,
                result=classify_field_matches(field_matches),
            )
        )

    return evaluations, used_indexes


def map_actual_signals(
    db: Session,
    signals: list[ExtractedSignalCreate],
) -> list[MappedActualSignal]:
    mapped_signals: list[MappedActualSignal] = []

    for signal in signals:
        company, node = map_signal_to_graph(
            db=db,
            signal=signal,
        )

        mapped_signals.append(
            MappedActualSignal(
                company_id=company.id if company is not None else None,
                node_id=node.id if node is not None else None,
                signal=signal,
            )
        )

    return mapped_signals


def evaluate_group_with_provider(
    db: Session,
    cases: list[EvaluationCase],
    source_document: SourceDocument,
    provider: LLMProvider,
) -> GroupEvaluation:
    if not cases:
        raise ValueError("Evaluation group must contain at least one case.")

    input_text = cases[0].input_text
    source_document_id = cases[0].source_document_id

    for case in cases:
        if (
            case.input_text != input_text
            or case.source_document_id != source_document_id
        ):
            raise ValueError(
                "All cases in one evaluation group must share "
                "source_document_id and input_text."
            )

    extraction_result = extract_signals_from_source(
        source_text=input_text,
        source_metadata={
            "title": source_document.title,
            "source_type": source_document.source_type,
            "url": source_document.url,
            "published_at": source_document.published_at,
        },
        provider=provider,
    )

    grounded_signals, rejected_signals = filter_grounded_signals(
        source_text=input_text,
        signals=extraction_result.signals,
    )

    deduped_signals = dedupe_signals(grounded_signals)

    actual_signals = map_actual_signals(
        db=db,
        signals=deduped_signals,
    )

    case_evaluations, used_indexes = evaluate_case_group(
        cases=cases,
        actual_signals=actual_signals,
    )

    return GroupEvaluation(
        case_evaluations=case_evaluations,
        actual_signals=actual_signals,
        used_indexes=used_indexes,
        rejected_signal_count=len(rejected_signals),
    )


def persist_group_evaluation(
    db: Session,
    evaluation_run_id: int,
    group: GroupEvaluation,
) -> list[EvaluationResult]:
    result_rows: list[EvaluationResult] = []

    for evaluation in group.case_evaluations:
        actual = (
            group.actual_signals[evaluation.actual_index]
            if evaluation.actual_index is not None
            else None
        )

        if evaluation.field_matches is None:
            notes = "No matching actual signal."
        else:
            notes = json.dumps(
                {"field_matches": evaluation.field_matches},
                ensure_ascii=False,
                sort_keys=True,
            )

        result_data = EvaluationResultCreate(
            evaluation_case_id=evaluation.case.id,
            evaluation_run_id=evaluation_run_id,
            actual_company_id=(actual.company_id if actual is not None else None),
            actual_node_id=(actual.node_id if actual is not None else None),
            actual_signal_type=(
                actual.signal.signal_type if actual is not None else None
            ),
            actual_sentiment=(actual.signal.sentiment if actual is not None else None),
            actual_evidence_level=(
                actual.signal.evidence_level if actual is not None else None
            ),
            actual_evidence_directness=(
                actual.signal.evidence_directness if actual is not None else None
            ),
            actual_salience=(actual.signal.salience if actual is not None else None),
            result=evaluation.result,
            notes=notes,
        )

        result_row = EvaluationResult(
            **result_data.model_dump(mode="json"),
        )
        db.add(result_row)
        result_rows.append(result_row)

    db.flush()

    return result_rows


def collect_false_positive_signals(
    groups: list[GroupEvaluation],
) -> list[dict]:
    false_positive_signals = []

    for group in groups:
        case_ids = [evaluation.case.id for evaluation in group.case_evaluations]
        source_document_id = group.case_evaluations[0].case.source_document_id

        for index, actual in enumerate(group.actual_signals):
            if index in group.used_indexes:
                continue

            false_positive_signals.append(
                {
                    "case_ids": case_ids,
                    "source_document_id": source_document_id,
                    "company_id": actual.company_id,
                    "node_id": actual.node_id,
                    "signal": actual.signal.model_dump(mode="json"),
                }
            )

    return false_positive_signals


def calculate_evaluation_metrics(
    groups: list[GroupEvaluation],
) -> dict[str, int | float]:
    evaluations = []
    for group in groups:
        for evaluation in group.case_evaluations:
            evaluations.append(evaluation)
    total_cases = len(evaluations)

    metrics: dict[str, int | float] = {
        "total_cases": total_cases,
        "passed_cases": sum(
            evaluation.result == EvaluationResultStatus.PASS
            for evaluation in evaluations
        ),
        "partial_cases": sum(
            evaluation.result == EvaluationResultStatus.PARTIAL
            for evaluation in evaluations
        ),
        "failed_cases": sum(
            evaluation.result == EvaluationResultStatus.FAIL
            for evaluation in evaluations
        ),
        "false_positive_count": sum(
            len(group.actual_signals) - len(group.used_indexes) for group in groups
        ),
        "rejected_signal_count": sum(group.rejected_signal_count for group in groups),
    }

    produced = sum(len(group.actual_signals) for group in groups)
    rejected = metrics["rejected_signal_count"]
    attempted = produced + rejected

    # Seven fields all correct. The headline, and the strictest reading.
    metrics["exact_match_rate"] = (
        metrics["passed_cases"] / total_cases if total_cases else 0.0
    )
    # Matched an extracted signal at all, whatever the labels said. Separates "the
    # model never found this" from "it found it and labelled a field wrong", which
    # exact match alone cannot distinguish -- both land as a failure.
    #
    # The distinction is not academic: entity resolution once moved coverage from
    # 53% to 78% while exact match did not move at all, because the signals were
    # already being found and simply could not be attached to a company. Judged on
    # exact match alone that work looked worthless.
    metrics["citation_coverage"] = (
        (metrics["passed_cases"] + metrics["partial_cases"]) / total_cases
        if total_cases
        else 0.0
    )
    # company, node and signal_type all correct, ignoring the annotation fields.
    #
    # Added because citation_coverage degrades where several cases in one group share
    # a company and node: partial only requires those two, so any signal on that node
    # covers any of those cases and producing more of them raises the number. Half
    # the dev/test cases sit in such a group. It cost a real decision -- v1.8 read as
    # 5pp worse on coverage purely because it stopped producing one signal no label
    # wanted, which had been propping up a partial on a case never answered
    # correctly. Requiring signal_type removes the free pass while staying looser
    # than exact match, which the held-out labels cannot reach at all.
    metrics["triple_match_rate"] = (
        sum(
            bool(evaluation.field_matches)
            and bool(evaluation.field_matches["company"])
            and bool(evaluation.field_matches["node"])
            and bool(evaluation.field_matches["signal_type"])
            for evaluation in evaluations
        )
        / total_cases
        if total_cases
        else 0.0
    )
    # Of everything the model produced, the share whose evidence really is a
    # verbatim substring of the source. This is the auto-reject the product claims,
    # measured as a rate rather than the bare count it was before.
    metrics["grounding_pass_rate"] = produced / attempted if attempted else 0.0
    metrics["produced_signal_count"] = produced

    for field in EVALUATED_FIELDS:
        correct_count = sum(
            evaluation.field_matches is not None
            and bool(evaluation.field_matches[field])
            for evaluation in evaluations
        )
        # Every case that labelled this field, including cases the model never
        # matched -- those score zero rather than dropping out. Read from the case
        # rather than from field_matches, which is None for exactly those cases.
        labelled_count = sum(
            field not in OPTIONAL_FIELDS
            or getattr(evaluation.case, f"expected_{field}") is not None
            for evaluation in evaluations
        )

        # Denominated on every case that labelled the field, not on matched ones, so
        # a field's accuracy can never exceed citation_coverage: a case the model
        # never found scores zero on all of them. Reading a low field accuracy
        # therefore means either the label disagrees or the signal was never found,
        # and the two are told apart by comparing against coverage.
        metrics[f"{field}_accuracy"] = (
            correct_count / labelled_count if labelled_count > 0 else 0.0
        )
        metrics[f"{field}_labelled_count"] = labelled_count

    return metrics
