from enum import StrEnum

from pydantic import BaseModel, Field

from backend.app.schemas.extracted_signal import (
    EvidenceDirectness,
    EvidenceLevel,
    Salience,
    Sentiment,
    SignalType,
)


class EvaluationResultStatus(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    PARTIAL = "partial"
    NOT_EVALUATED = "not_evaluated"


class EvaluationSplit(StrEnum):
    DEV = "dev"
    TEST = "test"


class EvaluationCaseCreate(BaseModel):
    case_set: str = Field(default="legacy", min_length=1)
    split: EvaluationSplit = EvaluationSplit.DEV
    source_document_id: int | None = None
    input_text: str = Field(min_length=1)

    expected_company_id: int | None = None
    expected_node_id: int | None = None
    expected_signal_type: SignalType | None = None
    expected_sentiment: Sentiment | None = None
    expected_evidence_level: EvidenceLevel | None = None
    expected_evidence_directness: EvidenceDirectness | None = None
    expected_salience: Salience | None = None

    notes: str | None = None


class EvaluationRunCreate(BaseModel):
    prompt_version_id: int | None = None
    model_provider: str = Field(min_length=1)
    model_name: str = Field(min_length=1)


class EvaluationResultCreate(BaseModel):
    evaluation_case_id: int
    evaluation_run_id: int

    actual_company_id: int | None = None
    actual_node_id: int | None = None
    actual_signal_type: SignalType | None = None
    actual_sentiment: Sentiment | None = None
    actual_evidence_level: EvidenceLevel | None = None
    actual_evidence_directness: EvidenceDirectness | None = None
    actual_salience: Salience | None = None

    result: EvaluationResultStatus = EvaluationResultStatus.NOT_EVALUATED
    notes: str | None = None
