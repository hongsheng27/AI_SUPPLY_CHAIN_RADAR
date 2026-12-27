from datetime import date
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SourceType(StrEnum):
    NEWS = "news"
    FINANCIAL_REPORT = "financial_report"
    EARNINGS_CALL = "earnings_call"
    INVESTOR_PRESENTATION = "investor_presentation"
    MONTHLY_REVENUE = "monthly_revenue"
    INDUSTRY_REPORT = "industry_report"
    SEC_FILING = "sec_filing"
    COMPANY_PRESS_RELEASE = "company_press_release"
    MANUAL_NOTE = "manual_note"
    OTHER = "other"
    UNKNOWN = "unknown"


class DocumentLanguage(StrEnum):
    ZH_TW = "zh_tw"
    ZH_CN = "zh_cn"
    EN = "en"
    JA = "ja"
    OTHER = "other"
    UNKNOWN = "unknown"


class SourceRegion(StrEnum):
    TAIWAN = "taiwan"
    US = "us"
    CHINA = "china"
    GLOBAL = "global"
    OTHER = "other"
    UNKNOWN = "unknown"


class SourceDocumentCreate(BaseModel):
    title: str = Field(min_length=1)
    source_name: str | None = None
    source_type: SourceType
    url: str | None = None
    published_at: date | None = None
    retrieved_at: date | None = None
    language: DocumentLanguage = DocumentLanguage.UNKNOWN
    region: SourceRegion = SourceRegion.UNKNOWN
    raw_text: str = Field(min_length=1)

    @field_validator("raw_text")
    @classmethod
    def use_plain_line_breaks(cls, raw_text: str) -> str:
        """A browser sends pasted text with \\r\\n, and a model quotes it with \\n.

        A quote has to be found in this text character by character, so one that
        runs over a line break would always be rejected.
        """

        return raw_text.replace("\r\n", "\n").replace("\r", "\n")


class SourceListItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int = Field(gt=0)
    title: str = Field(min_length=1)
    source_type: SourceType
    url: str | None = None
    published_at: date | None = None
    signal_count: int = Field(ge=0)
    extraction_run_count: int = Field(ge=0)


class SourceListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[SourceListItem] = Field(default_factory=list)
    total: int = Field(ge=0)
