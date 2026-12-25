from dataclasses import replace
from types import SimpleNamespace

import pytest

from backend.scripts.build_baseline_variant import VARIANT, rows_from_chunks
from backend.scripts.retrieval_eval_set import RETRIEVAL_CASES
from backend.scripts.retrieval_eval_set_en import (
    ENGLISH_DOCUMENT_IDS,
    HOLDOUT_CASES_EN,
    UNCHANGED,
    check_cases,
)
from backend.scripts.run_retrieval_eval import load_cases

CHINESE_HOLDOUT = [case for case in RETRIEVAL_CASES if case.split == "holdout"]


def with_case(index: int, **changes):
    cases = list(HOLDOUT_CASES_EN)
    cases[index] = replace(cases[index], **changes)
    return cases


def test_the_english_set_translates_every_chinese_holdout_question():
    assert [case.id for case in HOLDOUT_CASES_EN] == [
        case.id for case in CHINESE_HOLDOUT
    ]
    assert all(case.split == "holdout" for case in HOLDOUT_CASES_EN)
    assert all(case.provenance == "corpus_blind" for case in HOLDOUT_CASES_EN)


def test_every_expected_document_is_in_the_english_corpus():
    expected = {doc for case in HOLDOUT_CASES_EN for doc in case.expected_document_ids}

    assert expected <= ENGLISH_DOCUMENT_IDS
    assert 7 not in expected


def test_a_question_still_in_chinese_is_refused():
    with pytest.raises(ValueError, match="Chinese"):
        check_cases(with_case(0, query="台積電的 CoWoS 卡在哪裡？"), RETRIEVAL_CASES)


def test_a_document_outside_the_english_corpus_is_refused():
    with pytest.raises(ValueError, match="not in the English corpus"):
        check_cases(with_case(0, expected_document_ids=(12, 7)), RETRIEVAL_CASES)


def test_dropping_a_document_the_corpus_still_holds_is_refused():
    # H01 expected (12, 24) in Chinese; both are still in the English corpus.
    with pytest.raises(ValueError, match="dropped"):
        check_cases(with_case(0, expected_document_ids=(12,)), RETRIEVAL_CASES)


def test_a_label_change_must_say_why():
    with pytest.raises(ValueError, match="without saying why"):
        check_cases(
            with_case(0, expected_document_ids=(12, 24, 25), rationale=UNCHANGED),
            RETRIEVAL_CASES,
        )


def test_english_questions_exist_only_for_the_holdout_split():
    assert len(load_cases("en", "holdout")) == 30
    assert load_cases("zh", "holdout") == CHINESE_HOLDOUT

    with pytest.raises(SystemExit):
        load_cases("en", "dev")


def test_the_baseline_variant_keeps_chunk_boundaries_and_drops_the_title():
    chunks = [
        SimpleNamespace(
            source_document_id=8,
            chunk_index=0,
            content="Body text only.",
            indexed_text="Weekly report\n\nBody text only.",
        )
    ]

    assert rows_from_chunks(chunks) == [
        {
            "variant_name": VARIANT,
            "source_document_id": 8,
            "chunk_index": 0,
            "content": "Body text only.",
        }
    ]
