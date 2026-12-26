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


@pytest.mark.parametrize("anchor", ["# Packaging", "---\n\n# Packaging"])
def test_the_first_unit_takes_the_marks_a_document_opens_with(anchor: str) -> None:
    """They hold no words, so an anchor that skips them has not skipped any text."""

    text = "\n---\n\n# Packaging\n\nCapacity is short."
    [only] = resolve_segments(text, [{"anchor": anchor, "subject": None}])

    assert only.text(text) == text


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


def test_an_anchor_is_found_by_its_words_alone() -> None:
    """What the model gets wrong around the words cannot move where a unit begins.

    The document's own characters are stored, which later reads check against.
    """

    text = "# Packaging\n\nIt's slow to expand.\n\n## Memory\n\nStacks are tall."
    resolved = resolve_segments(
        text,
        [
            {"anchor": "## Packaging It\u2019s slow", "subject": None},
            {"anchor": "Memory\nStacks are tall.", "subject": None},
        ],
    )

    assert [segment.text(text) for segment in resolved] == [
        "# Packaging\n\nIt's slow to expand.\n\n",
        "## Memory\n\nStacks are tall.",
    ]
    assert [segment.anchor for segment in resolved] == [
        "# Packaging\n\nIt's slow",
        "## Memory\n\nStacks are tall",
    ]


def test_a_unit_that_begins_inside_a_line_leaves_the_line_before_it_whole() -> None:
    text = "Packaging is short. Memory is short too."
    resolved = resolve_segments(
        text,
        [
            {"anchor": "Packaging is", "subject": None},
            {"anchor": "Memory is", "subject": None},
        ],
    )

    assert resolved[0].text(text) == "Packaging is short. "
    assert resolved[1].text(text) == "Memory is short too."


def test_an_empty_segmentation_is_refused() -> None:
    with pytest.raises(SegmentationError, match="no segments"):
        resolve_segments(TEXT, [])


@pytest.mark.parametrize("entry", [{"anchor": "  "}, {"anchor": 1}, {}, "第一段"])
def test_a_segment_without_an_anchor_is_refused(entry: object) -> None:
    with pytest.raises(SegmentationError, match="no anchor"):
        resolve_segments(TEXT, [entry])
