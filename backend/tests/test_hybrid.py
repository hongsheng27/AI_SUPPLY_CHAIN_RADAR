"""Regression tests for two defects that produced plausible numbers, not errors.

Both were found from an anomaly in an evaluation result rather than from a
failure, which is why each is pinned here.
"""

import pytest

from backend.app.rag.hybrid import (
    fuse_chunk_rankings,
    fuse_to_documents,
    shared_chunk_count,
)


def test_top_k_counts_chunks_so_configurations_stay_comparable() -> None:
    """Returning top_k documents instead raises recall without retrieving better.

    Dense retrieval takes five chunks and deduplicates, which lands on about
    three documents. Fusion collecting until five documents were found scored
    higher for that reason alone.
    """

    document_of = {1: 100, 2: 100, 3: 100, 4: 200, 5: 300, 6: 400, 7: 500}

    documents = fuse_to_documents([[1, 2, 3, 4, 5], [1, 2, 3, 6, 7]], document_of, 5)

    # Five chunks, three of them from one document. Collecting until top_k
    # documents were found would have returned five instead, and the count is
    # the whole point -- which three is a tie-break detail.
    assert len(documents) == 3
    assert documents[0] == 100


def test_a_chunk_both_retrievers_returned_accumulates() -> None:
    """The property RRF exists for, and the one the id-space defect removed.

    `shared` is second in both rankings and tops neither. It has to win, or
    fusion is only interleaving.
    """

    document_of = {1: 100, 2: 200, 3: 300, 4: 400}

    documents = fuse_to_documents([[1, 2], [3, 2]], document_of, 1)

    assert documents == [200]


def test_ranking_a_chunk_with_no_document_is_refused() -> None:
    """How a caller mapping the two sides into different id spaces gets caught."""

    with pytest.raises(KeyError, match="different id spaces"):
        fuse_to_documents([[1], [-1]], {1: 100}, 5)


def test_a_non_positive_top_k_is_refused() -> None:
    with pytest.raises(ValueError, match="top_k"):
        fuse_to_documents([[1]], {1: 100}, 0)


def test_disjoint_rankings_report_nothing_in_common() -> None:
    """The signal that fusion has nothing to fuse.

    Reported per evaluation run, because averaging zero over every query is what
    the earlier defect would have looked like.
    """

    assert shared_chunk_count([[1, 2, 3], [4, 5, 6]]) == 0
    assert shared_chunk_count([[1, 2, 3], [3, 4, 1]]) == 2
    assert shared_chunk_count([[1, 2, 3]]) == 0


def test_fusion_returns_chunks_so_the_product_can_show_them() -> None:
    """The evaluation resolves documents; the answer path needs the chunks.

    Both go through the same fusion, so a recall figure describes the ranking the
    product serves rather than a parallel implementation of it.
    """

    # 3 is the only chunk both sides returned; 1 tops the dense side alone.
    assert fuse_chunk_rankings([[1, 2, 3], [3, 4, 5]], 2) == [3, 1]
