from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BatchOperationStatus(StrEnum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


class BatchExtractionItemStatus(StrEnum):
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


class BatchIndexItemStatus(StrEnum):
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


class BatchSourceSelectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_ids: list[Annotated[int, Field(gt=0)]] | None = Field(
        default=None,
        min_length=1,
    )

    @field_validator("source_ids")
    @classmethod
    def reject_duplicate_source_ids(
        cls,
        source_ids: list[int] | None,
    ) -> list[int] | None:
        if source_ids is not None and len(source_ids) != len(set(source_ids)):
            raise ValueError("source_ids must not contain duplicates.")

        return source_ids


class BatchExtractSourcesRequest(BatchSourceSelectionRequest):
    pass


class BatchIndexSourcesRequest(BatchSourceSelectionRequest):
    pass


class BatchExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: int = Field(gt=0)
    title: str = Field(min_length=1)
    status: BatchExtractionItemStatus
    extraction_run_id: int | None = Field(default=None, gt=0)
    persisted_signal_count: int = Field(ge=0)
    rejected_signal_count: int = Field(ge=0)
    error_message: str | None = None


class BatchExtractSourcesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: BatchOperationStatus
    total: int = Field(ge=0)
    succeeded: int = Field(ge=0)
    failed: int = Field(ge=0)
    skipped: int = Field(ge=0)
    results: list[BatchExtractionResult] = Field(default_factory=list)


class BatchIndexResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: int = Field(gt=0)
    title: str = Field(min_length=1)
    status: BatchIndexItemStatus
    chunk_count: int = Field(ge=0)
    embedded_chunk_count: int = Field(ge=0)
    created_chunk_count: int = Field(ge=0)
    newly_embedded_chunk_count: int = Field(ge=0)
    embedding_provider: str | None = None
    embedding_model: str | None = None
    error_message: str | None = None


class BatchIndexSourcesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: BatchOperationStatus
    total: int = Field(ge=0)
    succeeded: int = Field(ge=0)
    failed: int = Field(ge=0)
    skipped: int = Field(ge=0)
    results: list[BatchIndexResult] = Field(default_factory=list)
