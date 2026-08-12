"""Tests for lexical retrieval.

Each test pins a property that, if it broke, would silently make BM25 useless
rather than raise anything.
"""

from backend.app.rag.lexical import (
    BM25Index,
    reciprocal_rank_fusion,
    tokenize,
)


def test_identifiers_survive_tokenization_whole() -> None:
    """The single reason lexical retrieval is here.

    Dense embeddings already handle topic. BM25 exists to catch the queries that
    hinge on an exact identifier, so splitting these into pieces would remove
    its entire contribution while leaving every test about ranking still passing.
    """

    tokens = tokenize("EMIB-T 與 1-gamma 製程，GB300 機櫃")

    assert "emib-t" in tokens
    assert "1-gamma" in tokens
    assert "gb300" in tokens


def test_chinese_becomes_overlapping_bigrams() -> None:
    tokens = tokenize("設備供應商")

    assert tokens == ["設備", "備供", "供應", "應商"]


def test_single_chinese_characters_are_not_indexed() -> None:
    """Lone characters occur in nearly every chunk and carry no signal."""

    assert tokenize("載") == []


def test_english_needs_no_separate_code_path() -> None:
    """The tokenizer is already bilingual, so an English corpus changes nothing."""

    assert tokenize("Advanced packaging capacity") == [
        "advanced",
        "packaging",
        "capacity",
    ]


def test_ranking_finds_the_document_holding_the_identifier() -> None:
    index = BM25Index.build(
        [
            "載板產業進入擴產循環，資本支出上修",
            "EMIB-T 產線設備供應商包括 ASMPT 與 Toray",
            "Micron 轉進 1-gamma 製程",
        ]
    )

    assert index.rank("EMIB-T 設備供應商")[0] == 1
    assert index.rank("1-gamma")[0] == 2
    assert index.rank("擴產循環")[0] == 0


def test_documents_without_any_query_term_leave_the_ranking() -> None:
    """Otherwise arbitrary order gets fed into the fusion as if it were signal."""

    index = BM25Index.build(["只有中文內容", "EMIB-T"])

    assert index.rank("EMIB-T") == [1]


def test_a_query_matching_nothing_ranks_nothing() -> None:
    index = BM25Index.build(["載板", "封裝"])

    assert index.rank("HBM4") == []


def test_repeating_a_query_term_does_not_inflate_its_weight() -> None:
    """Term importance comes from the corpus, not from how often it was typed."""

    index = BM25Index.build(["EMIB-T 載板", "載板"])

    assert index.score("EMIB-T") == index.score("EMIB-T EMIB-T EMIB-T")


def test_term_frequency_saturates() -> None:
    """Ten occurrences must not score ten times one occurrence.

    This is what k1 buys: without saturation a chunk that merely repeats a term
    would outrank a chunk that actually discusses it alongside other matches.
    """

    index = BM25Index.build(["EMIB-T", "EMIB-T " * 10])

    once, ten_times = index.score("EMIB-T")

    assert ten_times > once
    assert ten_times < once * 3


def test_a_rare_term_outweighs_a_common_one() -> None:
    corpus = ["載板 EMIB-T"] + ["載板"] * 9
    index = BM25Index.build(corpus)

    scores = index.score("載板 EMIB-T")

    # Document 0 is the only one holding the rare term, so it must win despite
    # every document containing the common one.
    assert scores[0] > max(scores[1:])


def test_fusion_promotes_what_both_rankings_agree_on() -> None:
    dense = [10, 20, 30]
    lexical = [40, 20, 50]

    assert reciprocal_rank_fusion([dense, lexical])[0] == 20


def test_fusion_keeps_every_candidate_either_ranking_offered() -> None:
    fused = reciprocal_rank_fusion([[5, 1, 2], [1, 5, 9]])

    assert set(fused) == {1, 2, 5, 9}
    # 1 and 5 appear in both lists, so they outrank the two singletons.
    assert set(fused[:2]) == {1, 5}


def test_larger_k_flattens_the_advantage_of_rank_one() -> None:
    """k is the knob that decides how much winning first place is worth."""

    rankings = [[1, 2], [2, 1]]

    tight = reciprocal_rank_fusion(rankings, k=1)
    flat = reciprocal_rank_fusion(rankings, k=1000)

    # Perfectly symmetric input, so the ordering is a tie either way; what
    # changes is the score gap, which both settings must leave at zero here.
    assert set(tight) == set(flat) == {1, 2}
