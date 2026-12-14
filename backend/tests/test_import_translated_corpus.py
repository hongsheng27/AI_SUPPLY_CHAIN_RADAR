import pytest

from backend.scripts.import_corpus_documents import REPEATED_DOCUMENT_ID
from backend.scripts.import_translated_corpus import (
    ENGLISH_FILES,
    REMOVED_DOCUMENT_IDS,
    alignment_problem,
    carry_starts,
    english_text,
    line_starts,
)

CHINESE = "第一行標題\n\n第二段內容較長一些\n第三段\n"
ENGLISH = "First heading\n\nThe second paragraph is a little longer\nThird\n"


def test_line_starts_marks_the_start_of_every_line():
    assert line_starts("ab\n\ncd") == [0, 3, 4]


def test_aligned_texts_have_no_problem():
    assert alignment_problem(CHINESE, ENGLISH) is None


def test_a_missing_line_is_refused():
    english = ENGLISH.replace("Third\n", "")

    assert "Chinese lines" in alignment_problem(CHINESE, english)


def test_a_blank_line_in_the_wrong_place_is_refused():
    english = "First heading\nThe second paragraph\n\nThird\n"

    assert "blank lines differ" in alignment_problem(CHINESE, english)


def test_each_segment_keeps_its_line():
    chinese_starts = [0, CHINESE.index("第二段"), CHINESE.index("第三段")]

    assert carry_starts(CHINESE, ENGLISH, chinese_starts) == [
        0,
        ENGLISH.index("The second"),
        ENGLISH.index("Third"),
    ]


def test_a_start_inside_a_line_is_refused():
    with pytest.raises(ValueError, match="not at a line start"):
        carry_starts(CHINESE, ENGLISH, [0, CHINESE.index("內容")])


def test_the_repeated_document_loses_its_repeat(tmp_path):
    opening = "".join(f"Line {n} of the talk\n" for n in range(15))
    name = ENGLISH_FILES[REPEATED_DOCUMENT_ID]
    (tmp_path / f"{name}.txt").write_text(opening + opening, encoding="utf-8")

    assert english_text(REPEATED_DOCUMENT_ID, tmp_path) == opening


def test_other_documents_are_read_whole(tmp_path):
    name = ENGLISH_FILES[20]
    (tmp_path / f"{name}.txt").write_text("Only once\n\n", encoding="utf-8")

    assert english_text(20, tmp_path) == "Only once"


def test_every_kept_document_has_an_english_file_and_the_removed_ones_do_not():
    assert len(ENGLISH_FILES) == 26
    assert not set(ENGLISH_FILES) & set(REMOVED_DOCUMENT_IDS)
