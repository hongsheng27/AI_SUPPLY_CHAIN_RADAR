"""The registered test of week 12's links: the rule, the cost limit and the sheet."""

from pathlib import Path

import pytest

from backend.app.core.database import ROOT_DIR
from backend.app.models import ExtractedSignal
from backend.scripts import compare_graph_links as test
from backend.scripts.compare_graph_links import (
    MEANING,
    NEW_LINKS,
    NO_DIRECTION,
    OLD_LINKS,
    ONLY_MEANING,
    ONLY_NEW,
    PricedTrace,
    TestRefusedError,
    check_settings,
    draw_rows,
    filled,
    links_hash,
    planned_pairs,
    render_sheet,
    rule,
    sheet_groups,
    weighted_lead,
    within_limit,
)
from backend.scripts.seed_supply_chain_graph import NODES


def test_the_registration_names_what_the_script_runs() -> None:
    registration = (ROOT_DIR / test.REGISTRATION).read_text(encoding="utf-8")

    assert links_hash() == test.LINKS_SHA256
    assert test.LINKS_SHA256 in registration
    assert {item.node for item in test.ASSUMPTIONS} <= {node["name"] for node in NODES}
    for item in test.ASSUMPTIONS:
        assert item.description in registration
        assert item.chinese in registration


@pytest.mark.parametrize(
    ("ours", "theirs", "result"),
    [
        # 88 against 80 is exactly 10% more, ahead on all, also without the best.
        ([11] * 8, [10] * 8, "passed"),
        # 87 against 80 falls short of 10%.
        ([11] * 7 + [10], [10] * 8, "unclear"),
        # Ahead on 4 of 8 only.
        ([20] * 4 + [10] * 4, [10] * 8, "unclear"),
        # Far ahead in total, but one assumption carries all of it.
        ([60, 11, 11, 11, 11, 5, 5, 5], [10] * 8, "unclear"),
        ([10] * 8, [10] * 8, "lost"),
        ([9] * 8, [10] * 8, "lost"),
    ],
)
def test_the_registered_rule(ours: list[int], theirs: list[int], result: str) -> None:
    assert rule(ours, theirs) == result


def test_a_short_list_is_filled_with_the_closest_signals_left() -> None:
    scores = {1: 0.1, 2: 0.9, 3: 0.5, 4: 0.9}

    assert filled([3], scores, 3) == [3, 2, 4]
    assert filled([3, 1], scores, 2) == [3, 1]


def test_a_pair_two_ways_found_is_judged_once_and_assumptions_take_turns() -> None:
    plan = {
        1: {MEANING: [7, 8], OLD_LINKS: [7], NEW_LINKS: [9]},
        2: {MEANING: [7], OLD_LINKS: [7], NEW_LINKS: [7]},
    }

    assert planned_pairs(plan) == [(1, 7), (2, 7), (1, 8), (1, 9)]


def test_no_new_pair_is_handed_out_once_the_limit_is_reached(tmp_path: Path) -> None:
    path = tmp_path / "trace.jsonl"
    trace = PricedTrace(path, trace_id="test")
    pairs = within_limit([(1, 1), (1, 2), (1, 3)], trace, limit=0.5)

    assert next(pairs) == (1, 1)
    trace.record("llm_call", ok=True, est_cost_usd=0.3)
    assert next(pairs) == (1, 2)
    trace.record("llm_call", ok=True, est_cost_usd=0.3)
    assert next(pairs, None) is None

    # A run that is started again counts what the first one spent.
    again = PricedTrace(path, trace_id="test")
    assert again.spent == pytest.approx(0.6)


def test_a_call_without_a_price_stops_the_run(tmp_path: Path) -> None:
    trace = PricedTrace(tmp_path / "trace.jsonl", trace_id="test")
    trace.record("llm_call", ok=True, est_cost_usd=None)

    assert list(within_limit([(1, 1)], trace)) == []


@pytest.mark.parametrize("database", ["ai_radar", "ai_radar_en", "ai_radar_dev"])
def test_the_real_databases_are_refused(database: str) -> None:
    with pytest.raises(TestRefusedError, match="real database"):
        check_settings({"database": database})


def test_the_sheet_draws_each_group_and_tells_neither_verdict_nor_origin() -> None:
    plan = {
        1: {
            MEANING: list(range(1, 41)),
            OLD_LINKS: list(range(1, 41)),
            NEW_LINKS: list(range(21, 61)),
        }
    }
    # 1-20 meaning only, 21-40 both, 41-60 new links only; every fourth is neutral.
    verdicts = {
        (1, signal): "neutral" if signal % 4 == 0 else "support"
        for signal in range(1, 61)
    }

    groups = sheet_groups(plan, verdicts)
    assert {name: len(pairs) for name, pairs in groups.items()} == {
        ONLY_NEW: 15,
        ONLY_MEANING: 15,
        NO_DIRECTION: 15,
    }

    rows = draw_rows(groups, verdicts)
    assert len(rows) == 40
    assert rows == draw_rows(groups, verdicts)
    names = [row["group"] for row in rows]
    assert names != sorted(names)

    signals = {signal: ExtractedSignal(summary="A fact.") for signal in range(1, 61)}
    sheet = render_sheet("sample", rows, signals)
    body = sheet.split("## Row 01", 1)[1]
    assert body.count("\nlabel:\n") == 40
    for word in ("support", "neutral", "meaning", "links", "only_"):
        assert word not in body


def test_a_lead_counts_only_as_far_as_the_person_agrees() -> None:
    population = {ONLY_NEW: 60, ONLY_MEANING: 40, NO_DIRECTION: 100}

    kept = {ONLY_NEW: (10, 15), ONLY_MEANING: (10, 15), NO_DIRECTION: (5, 10)}
    assert weighted_lead(population, kept) == pytest.approx(40 / 3)

    gone = {ONLY_NEW: (5, 15), ONLY_MEANING: (10, 15), NO_DIRECTION: (5, 10)}
    assert weighted_lead(population, gone) < 0
