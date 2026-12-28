"""The registered test of the graph's links on Ask: the questions and the rule."""

import re
from fractions import Fraction

import pytest

from backend.app.core.database import ROOT_DIR
from backend.scripts import compare_ask_links as test
from backend.scripts.ask_links_eval_set import ASK_LINK_CASES, DROPPED
from backend.scripts.compare_ask_links import (
    OLD_RELATIONS,
    Comparison,
    cases_hash,
    check_registered,
    compare,
    recall,
    sign_test,
)
from backend.scripts.compare_graph_links import (
    OLD_LINK_COUNT,
    TestRefusedError,
    links_hash,
)
from backend.scripts.retrieval_eval_set_en import ENGLISH_DOCUMENT_IDS, HOLDOUT_CASES_EN
from backend.scripts.seed_supply_chain_graph import RELATIONS


def test_the_registration_names_what_the_script_runs() -> None:
    registration = (ROOT_DIR / test.REGISTRATION).read_text(encoding="utf-8")

    assert cases_hash() == test.CASES_SHA256
    assert links_hash(OLD_RELATIONS) == test.OLD_LINKS_SHA256
    for registered in (test.CASES_SHA256, test.OLD_LINKS_SHA256, test.LINKS_SHA256):
        assert registered in registration
    check_registered("a_copy")


def test_the_old_links_join_steps_that_are_still_joined() -> None:
    pairs = {frozenset(relation[:2]) for relation in OLD_RELATIONS}

    assert len(OLD_RELATIONS) == len(pairs) == OLD_LINK_COUNT
    assert pairs < {frozenset(relation[:2]) for relation in RELATIONS}


def test_every_question_is_new_and_expects_documents_the_corpus_holds() -> None:
    ids = [case.id for case in ASK_LINK_CASES] + [case.id for case in DROPPED]

    assert len(ids) == len(set(ids)) == 44
    for case in ASK_LINK_CASES:
        assert case.expected
        assert len(case.expected) == len(case.documents)
        assert case.expected <= ENGLISH_DOCUMENT_IDS
        assert all(reason for _, reason in case.documents)
        assert not re.search(r"[㐀-鿿]", case.question)
    assert not {case.question for case in ASK_LINK_CASES} & {
        case.query for case in HOLDOUT_CASES_EN
    }


@pytest.mark.parametrize("database", ["ai_radar", "ai_radar_en", "ai_radar_dev"])
def test_the_real_databases_are_refused(database: str) -> None:
    with pytest.raises(TestRefusedError, match="real database"):
        check_registered(database)


@pytest.mark.parametrize(
    ("better", "worse", "p"),
    [
        (0, 0, Fraction(1)),
        (3, 3, Fraction(1)),
        (5, 0, Fraction(1, 16)),
        (6, 0, Fraction(1, 32)),
        (0, 6, Fraction(1, 32)),
        (8, 1, Fraction(20, 512)),
    ],
)
def test_the_sign_test_is_exact_and_two_sided(
    better: int, worse: int, p: Fraction
) -> None:
    assert sign_test(better, worse) == p


@pytest.mark.parametrize(
    ("better", "worse", "lead", "verdict"),
    [
        (6, 0, Fraction(5, 100), "passed"),
        # One question short of a clear sign test.
        (5, 0, Fraction(20, 100), "unclear"),
        # Better on enough questions, by too little.
        (6, 0, Fraction(4, 100), "unclear"),
        # The mean leads while far more questions got worse.
        (1, 9, Fraction(6, 100), "unclear"),
        (6, 0, Fraction(0), "lost"),
        (0, 6, Fraction(-1, 10), "lost"),
    ],
)
def test_the_registered_rule(
    better: int, worse: int, lead: Fraction, verdict: str
) -> None:
    result = Comparison(better, worse, 0, lead, sign_test(better, worse))

    assert result.verdict == verdict


def test_two_versions_are_compared_question_by_question() -> None:
    ours = [recall([1, 2, 9], [1, 2]), recall([5], [5, 6]), recall([], [7])]
    theirs = [recall([1], [1, 2]), recall([6, 5], [5, 6]), recall([3], [7])]

    result = compare(ours, theirs)

    assert (result.better, result.worse, result.same) == (1, 1, 1)
    assert result.lead == 0
