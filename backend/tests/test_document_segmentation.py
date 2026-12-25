"""Resolving proposed anchors into spans, and refusing when they do not hold.

A partly-resolved segmentation is worse than none: extraction would silently skip
whatever fell outside it, and the gap would look like the model failing to find
signals rather than never being shown the text.
"""

import pytest

from backend.app.services.documents.document_segmentation_service import (
    SegmentationError,
    resolve_segments,
)

TEXT = "第一段開頭文字。\n\n第二段開頭文字。\n\n第三段開頭文字。"


def test_spans_run_from_each_anchor_to_the_next() -> None:
    resolved = resolve_segments(
        TEXT,
        [
            {"anchor": "第一段開頭", "subject": "A"},
            {"anchor": "第二段開頭", "subject": None},
            {"anchor": "第三段開頭", "subject": "B"},
        ],
    )

    assert [segment.start_offset for segment in resolved] == [0, 10, 20]
    assert resolved[-1].end_offset == len(TEXT)
    assert resolved[0].text(TEXT) == "第一段開頭文字。\n\n"
    assert [segment.subject for segment in resolved] == ["A", None, "B"]


def test_an_anchor_the_model_rewrote_is_refused() -> None:
    """Paraphrasing means nobody knows where the unit was meant to begin."""

    with pytest.raises(SegmentationError, match="rewrote it rather than quoting"):
        resolve_segments(TEXT, [{"anchor": "第一段的開頭", "subject": None}])


def test_anchors_out_of_order_are_refused() -> None:
    """Distinguished from a rewritten anchor, since the fixes differ."""

    with pytest.raises(SegmentationError, match="out of document order"):
        resolve_segments(
            TEXT,
            [
                {"anchor": "第二段開頭", "subject": None},
                {"anchor": "第一段開頭", "subject": None},
            ],
        )


def test_a_first_anchor_past_the_start_is_refused() -> None:
    """Text before it would belong to no segment and never be read."""

    with pytest.raises(SegmentationError, match="belong to no segment"):
        resolve_segments(TEXT, [{"anchor": "第二段開頭", "subject": None}])


def test_a_repeated_anchor_resolves_to_its_own_occurrence() -> None:
    """One document here repeats 45% of its blocks, so this is not hypothetical."""

    repeated = "標題A\n\n內容\n\n標題A\n\n內容"
    resolved = resolve_segments(
        repeated,
        [
            {"anchor": "標題A", "subject": None},
            {"anchor": "標題A", "subject": None},
        ],
    )

    assert [segment.start_offset for segment in resolved] == [0, 9]


def test_an_anchor_that_runs_past_a_heading_may_lose_its_line_break() -> None:
    """White space cannot move where a unit begins, so it is not a rewrite.

    The document's own characters are stored, which later reads check against.
    """

    text = "Packaging\n\nCapacity is slow to expand.\n\nMemory\n\nStacks are tall."
    resolved = resolve_segments(
        text,
        [
            {"anchor": "Packaging Capacity is slow", "subject": None},
            {"anchor": "Memory\nStacks are tall.", "subject": None},
        ],
    )

    assert [segment.start_offset for segment in resolved] == [0, 40]
    assert [segment.anchor for segment in resolved] == [
        "Packaging\n\nCapacity is slow",
        "Memory\n\nStacks are tall.",
    ]


def test_an_empty_segmentation_is_refused() -> None:
    with pytest.raises(SegmentationError, match="no segments"):
        resolve_segments(TEXT, [])


@pytest.mark.parametrize("entry", [{"anchor": "  "}, {"anchor": 1}, {}, "第一段"])
def test_a_segment_without_an_anchor_is_refused(entry: object) -> None:
    with pytest.raises(SegmentationError, match="no anchor"):
        resolve_segments(TEXT, [entry])
