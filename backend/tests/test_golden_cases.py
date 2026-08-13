"""The golden case set, checked without touching a database.

This file is the only copy of the labels, so what used to be cross-checked
against a second document is pinned here instead.
"""

import pytest

from backend.scripts.seed_golden_cases import (
    GOLDEN_GROUPS,
    GoldenGroup,
    GoldenSignal,
    check_split_composition,
)


def all_signals(split: str | None = None) -> list[GoldenSignal]:
    return [
        signal
        for group in GOLDEN_GROUPS
        if split is None or group.split == split
        for signal in group.signals
    ]


def test_the_set_is_the_size_the_resume_claims() -> None:
    assert len(all_signals()) == 20
    assert len(GOLDEN_GROUPS) == 9


def test_the_two_sides_are_the_same_size() -> None:
    """Ten each, so one case is worth ten points on either side."""

    assert len(all_signals("dev")) == 10
    assert len(all_signals("test")) == 10


def test_six_cases_expect_no_company() -> None:
    """A paragraph naming no company must not be answered with a guess.

    These are the cases where the correct answer is nothing, so they are the ones
    that measure whether the model knows not to guess.
    """

    assert sum(signal.company is None for signal in all_signals()) == 6


def test_no_paragraph_is_labelled_twice() -> None:
    """Two groups on one paragraph would double-count it and could straddle."""

    groups = [(group.source_document_id, group.paragraph_index) for group in GOLDEN_GROUPS]

    assert len(set(groups)) == len(groups)


def test_every_case_records_why() -> None:
    """A label with no stated reasoning cannot be re-checked, only believed."""

    assert all(signal.notes.strip() for signal in all_signals())
    assert all(group.anchor.strip() for group in GOLDEN_GROUPS)


def test_the_real_split_passes_its_own_composition_check() -> None:
    check_split_composition()


def test_a_split_missing_a_behaviour_is_refused() -> None:
    """Both sides need company-null cases, or the metric cannot attribute a change.

    If only dev has them, a prompt that stops guessing companies improves dev and
    leaves test flat, and the held-out number credits nothing.
    """

    only_named = GoldenSignal(
        company="Intel",
        node="Advanced Node",
        signal_type="capacity_constraint",
        sentiment="negative",
        evidence_level="tertiary",
        evidence_directness="indirect",
        salience="high",
        notes="fixture",
    )
    unnamed = GoldenSignal(**{**only_named.__dict__, "company": None})

    lopsided = (
        GoldenGroup(20, 30, "anchor", "dev", (only_named, unnamed)),
        GoldenGroup(22, 22, "anchor", "test", (only_named,)),
    )

    with pytest.raises(ValueError, match="company=None"):
        check_split_composition(lopsided)
