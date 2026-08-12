"""Each test pins a property whose failure would be silent."""

import pytest

from backend.app.rag.lexical import (
    RRF_K,
    TOKENIZERS,
    BM25Index,
    load_stopwords,
    reciprocal_rank_fusion,
    register_domain_words,
    tokenize,
)


@pytest.mark.parametrize("mode", TOKENIZERS)
def test_identifiers_survive_tokenization_whole(mode: str) -> None:
    """Splitting these removes BM25's entire contribution, silently.

    Every tokenizer has to hold this, so the choice between them is never a
    choice about whether part numbers stay findable.
    """

    tokens = tokenize("EMIB-T 與 1-gamma 製程，GB300 機櫃", mode)

    assert "emib-t" in tokens
    assert "1-gamma" in tokens
    assert "gb300" in tokens


def test_chinese_becomes_overlapping_bigrams() -> None:
    tokens = tokenize("設備供應商")

    assert tokens == ["設備", "備供", "供應", "應商"]


def test_an_unknown_tokenizer_is_refused() -> None:
    """Silently falling back would attribute one tokenizer's score to another."""

    with pytest.raises(ValueError, match="Unknown tokenizer"):
        tokenize("載板", "wordpiece")


def test_the_stopword_list_is_read_from_the_generated_file() -> None:
    """Hard-coding it here is what would let an observed failure into the list."""

    stopwords = load_stopwords()

    assert "還是" in stopwords
    assert len(stopwords) > 500


def test_filtering_removes_function_words_and_keeps_technical_ones() -> None:
    """有 is a stopword; 有機 is a substrate material.

    A rule filtering any term containing a function word would delete the
    material, so the list is consulted for whole terms only.
    """

    tokens = tokenize("還是有機載板", "bigram_filtered")

    assert "還是" not in tokens
    assert "有機" in tokens


def test_segmentation_removes_terms_that_straddle_a_word_boundary() -> None:
    """電這 spans 台達電 and 這兩家, and matches chunks by coincidence.

    No stopword list can catch it, because it is not a word in any list. That is
    the one thing segmentation buys over filtered bigrams.
    """

    register_domain_words(["台達電"])

    assert "電這" in tokenize("台達電這兩家", "bigram")
    assert "電這" not in tokenize("台達電這兩家", "jieba")


def test_a_registered_name_is_not_split() -> None:
    register_domain_words(["奇鋐"])

    assert "奇鋐" in tokenize("奇鋐的水冷方案", "jieba")


def test_an_index_tokenizes_its_queries_the_way_it_was_built() -> None:
    """Mixing the two leaves every query term missing from every document."""

    index = BM25Index.build(["EMIB-T 載板產能"], mode="jieba")

    assert index.mode == "jieba"
    assert index.rank("載板產能") == [0]


def test_single_chinese_characters_are_not_indexed() -> None:
    assert tokenize("載") == []


def test_english_needs_no_separate_code_path() -> None:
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
    index = BM25Index.build(["只有中文內容", "EMIB-T"])

    assert index.rank("EMIB-T") == [1]


def test_a_query_matching_nothing_ranks_nothing() -> None:
    index = BM25Index.build(["載板", "封裝"])

    assert index.rank("HBM4") == []


def test_repeating_a_query_term_does_not_inflate_its_weight() -> None:
    index = BM25Index.build(["EMIB-T 載板", "載板"])

    assert index.score("EMIB-T") == index.score("EMIB-T EMIB-T EMIB-T")


def test_term_frequency_saturates() -> None:
    """What k1 buys: repetition must not outrank substance."""

    index = BM25Index.build(["EMIB-T", "EMIB-T " * 10])

    once, ten_times = index.score("EMIB-T")

    assert ten_times > once
    assert ten_times < once * 3


def test_a_rare_term_outweighs_a_common_one() -> None:
    corpus = ["載板 EMIB-T"] + ["載板"] * 9
    index = BM25Index.build(corpus)

    scores = index.score("載板 EMIB-T")

    assert scores[0] > max(scores[1:])


def test_fusion_promotes_what_both_rankings_agree_on() -> None:
    dense = [10, 20, 30]
    lexical = [40, 20, 50]

    assert reciprocal_rank_fusion([dense, lexical])[0] == 20


def test_fusion_keeps_every_candidate_either_ranking_offered() -> None:
    fused = reciprocal_rank_fusion([[5, 1, 2], [1, 5, 9]])

    assert set(fused) == {1, 2, 5, 9}
    assert set(fused[:2]) == {1, 5}


def test_larger_k_trades_rank_one_for_agreement() -> None:
    """`first` tops one ranking; `agreed` is third in both.

    Small k rewards the single strong placement, large k rewards appearing in
    both. The default of 60 sits on the agreement side, which is why fusion
    surfaces documents neither retriever ranked first.
    """

    rankings = [["first", "x", "agreed"], ["y", "z", "agreed"]]

    assert reciprocal_rank_fusion(rankings, k=0.1)[0] == "first"
    assert reciprocal_rank_fusion(rankings, k=RRF_K)[0] == "agreed"
