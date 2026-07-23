from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field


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


class SourceDocumentCreate(BaseModel):
    title: str = Field(min_length=1)
    source_type: SourceType
    url: str | None = None
    published_at: date | None = None
    raw_text: str = Field(min_length=1)
