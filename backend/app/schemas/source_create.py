from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.source_detail import SourceDetailResponse
from backend.app.schemas.source_document import SourceType


class ManualSourceCreateRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    title: str = Field(min_length=1)
    source_type: SourceType
    url: str | None = Field(default=None, min_length=1)
    raw_text: str = Field(min_length=1)


class ManualSourceCreateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    created: bool
    source: SourceDetailResponse
