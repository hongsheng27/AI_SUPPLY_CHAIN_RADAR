from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.extracted_signal import (
    ConfidenceLevel,
    EvidenceDirectness,
    EvidenceLevel,
    Salience,
    Sentiment,
    SignalType,
    TimeHorizon,
)
from backend.app.schemas.source_document import (
    DocumentLanguage,
    SourceRegion,
    SourceType,
)


class RunStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SearchIndexStatus(StrEnum):
    NOT_INDEXED = "not_indexed"
    PARTIAL = "partial"
    INDEXED = "indexed"


class SourceSearchIndexRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: SearchIndexStatus
    chunk_count: int = Field(ge=0)
    embedded_chunk_count: int = Field(ge=0)


class IndexSourceResponse(SourceSearchIndexRead):
    source_id: int = Field(gt=0)
    created_chunk_count: int = Field(ge=0)
    newly_embedded_chunk_count: int = Field(ge=0)
    embedding_provider: str = Field(min_length=1)
    embedding_model: str = Field(min_length=1)


class SourceExtractionRunRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int = Field(gt=0)
    source_document_id: int = Field(gt=0)
    prompt_version_id: int | None = Field(default=None, gt=0)
    model_provider: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    input_token_count: int | None = Field(default=None, ge=0)
    output_token_count: int | None = Field(default=None, ge=0)
    status: RunStatus
    error_message: str | None = None
    created_at: datetime


class SourceSignalRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int = Field(gt=0)
    source_document_id: int = Field(gt=0)
    extraction_run_id: int | None = Field(default=None, gt=0)
    company_id: int | None = Field(default=None, gt=0)
    company_name: str | None = None
    company_ticker: str | None = None
    extracted_company: str | None = None
    node_id: int | None = Field(default=None, gt=0)
    node_name: str | None = None
    extracted_node: str | None = None

    signal_type: SignalType
    sentiment: Sentiment
    summary: str = Field(min_length=1)
    confidence_level: ConfidenceLevel | None = None
    evidence_level: EvidenceLevel
    evidence_directness: EvidenceDirectness
    salience: Salience
    time_horizon: TimeHorizon
    evidence_text: str | None = None


class SourceDetailResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int = Field(gt=0)
    title: str = Field(min_length=1)
    source_name: str | None = None
    source_type: SourceType
    url: str | None = None
    published_at: date | None = None
    retrieved_at: date | None = None
    language: DocumentLanguage
    region: SourceRegion
    raw_text: str | None = Field(default=None, min_length=1)
    search_index: SourceSearchIndexRead

    extraction_runs: list[SourceExtractionRunRead] = Field(
        default_factory=list,
    )
    signals: list[SourceSignalRead] = Field(
        default_factory=list,
    )
