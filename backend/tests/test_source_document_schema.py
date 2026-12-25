import pytest
from pydantic import ValidationError

from backend.app.schemas.source_document import (
    DocumentLanguage,
    SourceDocumentCreate,
    SourceRegion,
    SourceType,
)


def test_source_document_create_accepts_anchor_report_metadata() -> None:
    source = SourceDocumentCreate(
        title="揚博(2493)：營運簡評",
        source_name="定錨產業筆記",
        source_type="industry_report",
        url="https://investanchors.com/user/vip_contents/17817557871586",
        published_at="2026-06-18",
        retrieved_at="2026-07-08",
        language="zh_tw",
        region="taiwan",
        raw_text="真實報告內容",
    )

    assert source.source_type is SourceType.INDUSTRY_REPORT
    assert source.language is DocumentLanguage.ZH_TW
    assert source.region is SourceRegion.TAIWAN
    assert source.retrieved_at.isoformat() == "2026-07-08"


@pytest.mark.parametrize(
    ("field_name", "invalid_value"),
    [
        ("language", "traditional_chinese"),
        ("region", "tw"),
    ],
)
def test_source_document_create_rejects_invalid_metadata_enums(
    field_name: str,
    invalid_value: str,
) -> None:
    payload = {
        "title": "Test report",
        "source_type": "industry_report",
        "raw_text": "Test report content",
        field_name: invalid_value,
    }

    with pytest.raises(ValidationError):
        SourceDocumentCreate.model_validate(payload)


def test_text_pasted_in_a_browser_keeps_plain_line_breaks() -> None:
    source = SourceDocumentCreate(
        title="Pasted report",
        source_type="industry_report",
        raw_text="A heading\r\n\r\nThe text under it.\rA last line.",
    )

    assert source.raw_text == "A heading\n\nThe text under it.\nA last line."
