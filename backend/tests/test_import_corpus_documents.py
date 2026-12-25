"""R3's document import: dates, trimming, and the list of files it expects."""

from pathlib import Path

import pytest

from backend.scripts.import_corpus_documents import (
    NEW_DOCUMENT_TITLES,
    load_new_documents,
    published_at_from_title,
    read_corpus_text,
    repeated_tail_start,
)


def test_a_weekly_report_takes_its_date_from_its_title() -> None:
    assert published_at_from_title("台股產業週報 2026-6-7") == "2026-06-07"
    assert published_at_from_title("台股產業週報 2026-7-12") == "2026-07-12"


def test_a_title_without_a_date_is_left_without_one() -> None:
    assert published_at_from_title(NEW_DOCUMENT_TITLES[0]) is None


def test_only_trailing_whitespace_is_trimmed(tmp_path: Path) -> None:
    path = tmp_path / "doc.txt"
    path.write_text("\n  first\nsecond  \n\n", encoding="utf-8")

    # Leading text stays, so line numbers still match the translation in R5.
    assert read_corpus_text(path) == "\n  first\nsecond"


def test_eight_documents_are_expected_and_a_missing_one_is_refused(
    tmp_path: Path,
) -> None:
    assert len(NEW_DOCUMENT_TITLES) == 8
    assert len(set(NEW_DOCUMENT_TITLES)) == 8

    for title in NEW_DOCUMENT_TITLES[:-1]:
        (tmp_path / f"{title}.txt").write_text("text\n", encoding="utf-8")

    with pytest.raises(FileNotFoundError, match="missing from the corpus folder"):
        load_new_documents(tmp_path)

    (tmp_path / f"{NEW_DOCUMENT_TITLES[-1]}.txt").write_text("text\n", encoding="utf-8")
    documents = load_new_documents(tmp_path)

    assert [document.raw_text for document in documents] == ["text"] * 8
    assert sum(document.published_at is not None for document in documents) == 6


def test_a_tail_that_repeats_the_opening_exactly_is_found() -> None:
    opening = "x" * 150 + "\n" + "y" * 100
    # The repeat begins mid-line, as it does in document 16.
    text = opening + "\nend" + opening[:230]

    assert repeated_tail_start(text) == len(opening) + 4
    assert text[: repeated_tail_start(text)] == opening + "\nend"


def test_a_document_that_only_quotes_its_opening_is_left_alone() -> None:
    opening = "x" * 150 + "\n" + "y" * 100

    assert repeated_tail_start(opening) is None
    assert repeated_tail_start(opening + "\n" + opening[:220] + " and more") is None
