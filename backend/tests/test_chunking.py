from backend.app.rag.chunking import build_indexed_text


def test_the_title_is_prefixed_to_what_gets_searched() -> None:
    assert build_indexed_text("載板產業", "EMIB-T 產線") == "載板產業\n\nEMIB-T 產線"


def test_content_is_returned_untouched_when_there_is_no_title() -> None:
    """A source without a title must still be indexable."""

    assert build_indexed_text(None, "EMIB-T 產線") == "EMIB-T 產線"
    assert build_indexed_text("   ", "EMIB-T 產線") == "EMIB-T 產線"


def test_the_content_itself_is_never_altered() -> None:
    """Citations quote content; anything added here would not be in the source."""

    content = "  EMIB-T 產線\n\n第二段  "

    assert content in build_indexed_text("載板產業", content)
