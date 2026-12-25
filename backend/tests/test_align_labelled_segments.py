"""The pure parts of R3's alignment: line starts, carving, and the worksheet reader.

Made-up text only; nothing here reads the corpus or a database.
"""

import pytest

from backend.scripts.align_labelled_segments import (
    anchor_at,
    carve,
    is_exactly_one_segment,
    is_line_start,
    next_unit_start,
    place_in_order,
    snap_to_line_starts,
)
from backend.scripts.seed_holdout_cases import (
    collapse_identical,
    parse_segment_texts,
)

# Lines start at 0, 6, 12 and 18.
TEXT = "alpha\nbravo\ncharl\ndelta\n"


def test_a_line_start_is_the_top_or_just_after_a_newline() -> None:
    assert [is_line_start(TEXT, offset) for offset in (0, 6, 3, 8)] == [
        True,
        True,
        False,
        False,
    ]


def test_snapping_moves_starts_back_and_merges_starts_on_one_line() -> None:
    assert snap_to_line_starts(TEXT, [0, 8, 10, 14]) == [0, 6, 12]


def test_the_next_unit_starts_past_the_whitespace_that_ends_one() -> None:
    assert next_unit_start(TEXT, 5) == 6
    assert next_unit_start(TEXT, 23) == len(TEXT)


def test_a_unit_sharing_its_segment_is_carved_out() -> None:
    # One segment holds lines 2-4; the label is line 3 alone.
    starts = [0, 6]
    assert not is_exactly_one_segment(TEXT, starts, 12, 17)

    carved = carve(TEXT, starts, 12, 17)

    assert carved == [0, 6, 12, 18]
    assert is_exactly_one_segment(TEXT, carved, 12, 17)


def test_a_unit_split_across_segments_is_merged() -> None:
    # The label is lines 2-3, but a boundary falls between them.
    starts = [0, 6, 12, 18]
    assert not is_exactly_one_segment(TEXT, starts, 6, 17)

    carved = carve(TEXT, starts, 6, 17)

    assert carved == [0, 6, 18]
    assert is_exactly_one_segment(TEXT, carved, 6, 17)


def test_a_unit_that_is_already_one_segment_is_left_alone() -> None:
    starts = [0, 6, 12]

    assert is_exactly_one_segment(TEXT, starts, 6, 11)
    assert carve(TEXT, starts, 6, 11) == starts


def test_the_last_unit_adds_no_boundary_at_the_end() -> None:
    assert carve(TEXT, [0], 18, 23) == [0, 18]


def test_an_anchor_stops_at_the_end_of_its_line() -> None:
    assert anchor_at(TEXT, 6) == "bravo"
    assert anchor_at("x" * 40, 0) == "x" * 30


def test_quoted_text_is_placed_by_the_worksheet_order() -> None:
    labels = ["S01", "S02"]

    assert place_in_order(TEXT, ["bravo", "delta"], labels) == [6, 18]

    with pytest.raises(ValueError, match="not in the document"):
        place_in_order(TEXT, ["bravo", "echo"], labels)

    # Each occurs once, so the order is not needed and not enforced.
    assert place_in_order(TEXT, ["delta", "bravo"], labels) == [18, 6]

    with pytest.raises(ValueError, match="fits the worksheet's order"):
        place_in_order("a\nb\na\n", ["b", "a", "b"], ["S1", "S2", "S3"])


def test_a_repeated_passage_is_placed_only_when_the_order_decides_it() -> None:
    # "a" and "b" both appear twice, as in a document that repeats itself.
    repeated = "a\nb\nx\na\nb\n"

    # "b" after "a" after "x": only the second copies fit.
    assert place_in_order(repeated, ["x", "a", "b"], ["S1", "S2", "S3"]) == [4, 6, 8]

    # "a" then "b" fits either copy, so which was labelled is unknown.
    with pytest.raises(ValueError, match="does not decide"):
        place_in_order(repeated, ["a", "b"], ["S1", "S2"])


def test_the_worksheet_reader_keeps_each_quoted_segment_by_label() -> None:
    worksheet = """# heading
### S01   d8 段4   11 字
文字

```text
first line
second
```

> 無
---
### S02   d9 段12   5 字
```
bravo
```
"""

    assert parse_segment_texts(worksheet) == {
        "S01": (8, 4, "first line\nsecond"),
        "S02": (9, 12, "bravo"),
    }


def test_two_names_for_one_company_become_one_case() -> None:
    def row(company: str, company_id: int, label: str = "S17") -> dict:
        return {
            "label": label,
            "company": company,
            "company_id": company_id,
            "node_id": 4,
            "signal_type": "capacity_expansion",
        }

    collapsed = collapse_identical(
        [row("日月光", 2), row("矽品", 2), row("日月光", 2, label="S18")]
    )

    assert [(r["label"], r["written_as"]) for r in collapsed] == [
        ("S17", ["日月光", "矽品"]),
        ("S18", ["日月光"]),
    ]
