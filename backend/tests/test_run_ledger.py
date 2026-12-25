"""The ledger's models against the JSON that runs store (run_ledger).

The models are a way to read the stored ledgers, not a new format: loading one
and writing it back has to give the same JSON. Checked on runs the product
opened and judged here, with and without an agent phase, and on a whole ledger
written out by hand. The provider is the mock, so nothing is billed.
"""

import copy
import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.models import PipelineRun
from backend.app.services.theses.run_ledger import (
    AGENT_STRATEGY,
    AgentPlan,
    RunLedger,
    StrategyPlan,
    read_ledger,
    write_ledger,
)
from backend.tests import test_evidence_mapping_agent as agent_world
from backend.tests.ledger_builders import make_ledger, make_plan
from backend.tests.test_evidence_mapping_agent import (
    AgentJudge,
    ledger,
    map_evidence,
    register_agent_prompt,
    seeded_for_agents,
)
from backend.tests.test_evidence_mapping_judging import (
    FailingJudge,
    opened_run,
    register_judge_prompt,
    step,
)
from backend.tests.test_evidence_mapping_open import CountingJudge, seed

# The agent tests' fixtures, by the names the tests here ask for.
engine = agent_world.engine
db = agent_world.db
client = agent_world.client
judge = agent_world.judge
searches = agent_world.searches
trace_dir = agent_world.trace_dir
agent_on = agent_world.agent_on


# A whole ledger as it is stored, with every key a run can have. Written out
# rather than built from the models, so that a change to them that would change
# what stored runs look like fails here.
STORED: dict[str, Any] = {
    "thesis_id": 4,
    "before_states": {"12": "missing_evidence", "3": "supported_by_current_evidence"},
    "strategies": {
        "retrieval_v2": {"semantic_top_k": 30, "cap": 80},
        "agent_v1": {"max_turns": 8, "wall_clock_seconds": 120, "mixed_k": 2},
    },
    "model": "a-judge",
    "thinking_budget": 2048,
    "prompt_version_ids": {"thesis_impact": 5, "thesis_agent": None},
    "signal_pool": {"count": 4, "fingerprint": [4, 9, 120]},
    "embeddings": {"model": "an-embedder", "texts_embedded": 2},
    "assumptions": {
        "12": {
            "retrieval_v2": {
                "channel_counts": {"node": 0, "semantic": 3},
                "candidate_ids": [9, 7],
                "dropped": [8],
                "judged": 1,
                "skipped_existing": 0,
                "failed": 1,
                "failed_ids": [7],
            },
            "agent_v1": {
                "channel_counts": {"agent": 1},
                "candidate_ids": [6],
                "dropped": [],
                "judged": 1,
                "skipped_existing": 0,
                "failed": 0,
                "mode": "fill_gap",
                "look_for": "either",
                "stop_reason": "submitted",
                "exhausted": None,
                "error": None,
                "turns": 3,
                "tool_calls": 2,
                "tool_errors": 0,
                "usage": {"input_tokens": 10, "output_tokens": 2},
                "outcome": "nominated",
                "nominated_ids": [6, 99],
                "rejected": [{"signal_id": 99, "reason": "unknown"}],
                "whys": {"6": "it fits", "99": "it also fits"},
                "passages_without_signal": [101],
                "searched": "power supply",
                "looked_with": {
                    "signal_pool": [4, 9, 120],
                    "chunks": [5, 5, 900],
                    "prompt_version_id": 6,
                    "model": "a-judge",
                    "budget": {"max_turns": 8, "mixed_k": 2},
                    "mode": "fill_gap",
                    "look_for": "either",
                    "assumption": "0123456789abcdef",
                },
            },
        },
        "3": {
            "retrieval_v2": {
                "channel_counts": {"node": 1, "semantic": 1},
                "candidate_ids": [9],
                "dropped": [],
                "judged": 0,
                "skipped_existing": 1,
                "failed": 0,
            }
        },
    },
    "totals": {"planned": 3, "judged": 2, "skipped_existing": 1, "failed": 1},
    "trace_file": "outputs/traces/a_database/run-1.jsonl",
    "agent": {
        "modes": ["fill_gap", "seek_counter"],
        "chunk_fingerprint": [5, 5, 900],
        "round_one_states": {"12": "missing_evidence", "3": "mixed_evidence"},
        "queue": [{"assumption_id": 12, "mode": "fill_gap", "look_for": "either"}],
        "skipped": {"3": "no_trigger"},
    },
    "after_states": {"12": "mixed_evidence", "3": "supported_by_current_evidence"},
}


def load(stored: dict[str, Any]) -> RunLedger:
    return read_ledger(PipelineRun(run_metadata=stored))


def assert_same_after_a_load_and_a_save(stored: dict[str, Any]) -> None:
    run = PipelineRun(run_metadata=copy.deepcopy(stored))
    write_ledger(run, read_ledger(run))

    # As text, so that 1, 1.0 and true are different values.
    assert json.dumps(run.run_metadata, sort_keys=True) == json.dumps(
        stored, sort_keys=True
    )


# --- the same JSON ----------------------------------------------------------------


def test_a_run_the_product_judged_stays_the_same_json(db: Session) -> None:
    seeded = seed(db)
    hbm = str(seeded.hbm_assumption)
    judge = FailingJudge(fails_on="DRAM prices")

    run_id = opened_run(db, seeded)
    opened = ledger(db, run_id)
    register_judge_prompt(db)
    step(db, seeded, run_id, judge, max_pairs=2)
    half_judged = ledger(db, run_id)
    step(db, seeded, run_id, judge)
    closed = ledger(db, run_id)

    # The three differ in which optional keys they have.
    assert "failed_ids" not in opened["assumptions"][hbm]["retrieval_v1"]
    assert "failed_ids" in half_judged["assumptions"][hbm]["retrieval_v1"]
    assert ("after_states" in half_judged, "after_states" in closed) == (False, True)
    assert "agent" not in closed
    for stored in (opened, half_judged, closed):
        assert_same_after_a_load_and_a_save(stored)


def test_a_run_with_an_agent_phase_stays_the_same_json(
    client: TestClient, db: Session, judge: AgentJudge, searches: list[Any]
) -> None:
    seeded = seeded_for_agents(db, judge, "power")
    register_agent_prompt(db)

    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    ledgers = [ledger(db, run_id)]
    for _ in range(3):
        map_evidence(client, seeded.thesis_id, run_id)
        ledgers.append(ledger(db, run_id))
    opened, planned, agent_ran, closed = ledgers

    # The four are the phase before it is planned, with an agent queued, with
    # its plan written, and closed.
    assert opened["agent"]["queue"] is None
    assert len(planned["agent"]["queue"]) == 1
    assert AGENT_STRATEGY in agent_ran["assumptions"][str(seeded.power_assumption)]
    assert "after_states" in closed
    for stored in ledgers:
        assert_same_after_a_load_and_a_save(stored)


@pytest.mark.parametrize(
    "missing",
    [
        (),
        ("agent",),
        ("agent", "thinking_budget"),
        ("agent", "thinking_budget", "after_states"),
    ],
)
def test_a_ledger_from_before_a_key_existed_loads_and_stays_without_it(
    missing: tuple[str, ...],
) -> None:
    stored = {key: value for key, value in STORED.items() if key not in missing}

    loaded = load(stored)

    assert [getattr(loaded, key) for key in missing] == [None] * len(missing)
    assert_same_after_a_load_and_a_save(stored)


def test_a_key_the_models_do_not_know_is_kept_in_every_part() -> None:
    stored = copy.deepcopy(STORED)
    agents_plan = stored["assumptions"]["12"]["agent_v1"]
    parts = [
        stored,
        stored["signal_pool"],
        stored["embeddings"],
        stored["totals"],
        stored["agent"],
        stored["agent"]["queue"][0],
        stored["assumptions"]["12"]["retrieval_v2"],
        agents_plan,
        agents_plan["rejected"][0],
        agents_plan["looked_with"],
    ]
    for part in parts:
        part["added_later"] = {"by": ["another version", None, 1.5]}

    assert_same_after_a_load_and_a_save(stored)


def test_a_run_goes_on_without_losing_a_key_it_does_not_know(db: Session) -> None:
    seeded = seed(db)
    hbm = str(seeded.hbm_assumption)
    run_id = opened_run(db, seeded)
    register_judge_prompt(db)
    with_note = copy.deepcopy(ledger(db, run_id))
    with_note["note"] = "kept"
    with_note["assumptions"][hbm]["retrieval_v1"]["note"] = "kept too"
    db.get(PipelineRun, run_id).run_metadata = with_note
    db.commit()

    assert step(db, seeded, run_id, CountingJudge()).closed

    closed = ledger(db, run_id)
    assert closed["totals"]["judged"] == 3
    assert closed["note"] == "kept"
    assert closed["assumptions"][hbm]["retrieval_v1"]["note"] == "kept too"


# --- reading and changing -----------------------------------------------------------


def test_each_plan_loads_as_its_own_kind_with_ids_as_numbers() -> None:
    plans = load(STORED).assumptions[12]

    assert type(plans["retrieval_v2"]) is StrategyPlan
    assert type(plans[AGENT_STRATEGY]) is AgentPlan
    assert plans[AGENT_STRATEGY].whys == {6: "it fits", 99: "it also fits"}


def test_a_ledger_missing_what_every_run_writes_is_refused() -> None:
    stored = {key: value for key, value in STORED.items() if key != "totals"}

    with pytest.raises(ValidationError, match="totals"):
        load(stored)


def test_a_change_is_saved_only_once_it_is_written_back(db: Session) -> None:
    run = PipelineRun(run_type="thesis_evidence_mapping", status="running")
    write_ledger(run, make_ledger())
    db.add(run)
    db.commit()

    changed = read_ledger(run)
    changed.totals.planned = 5
    db.commit()
    assert read_ledger(run).totals.planned == 0

    write_ledger(run, changed)
    db.commit()
    assert read_ledger(run).totals.planned == 5


def test_an_outcome_is_counted_in_its_plan_and_in_the_totals() -> None:
    changed = make_ledger(
        assumptions={
            3: {"retrieval_v2": make_plan(candidate_ids=[7, 8, 9])},
            4: {"retrieval_v2": make_plan(candidate_ids=[7])},
        },
        totals={"planned": 4, "judged": 0, "skipped_existing": 0, "failed": 0},
    )

    for signal_id, outcome in ((7, "judged"), (8, "failed"), (9, "failed")):
        changed.record_outcome(
            assumption_id=3,
            strategy="retrieval_v2",
            signal_id=signal_id,
            outcome=outcome,
        )

    run = PipelineRun()
    write_ledger(run, changed)
    counted = run.run_metadata["assumptions"]["3"]["retrieval_v2"]
    untouched = run.run_metadata["assumptions"]["4"]["retrieval_v2"]
    assert (counted["judged"], counted["failed"]) == (1, 2)
    assert counted["failed_ids"] == [8, 9]
    assert (untouched["judged"], "failed_ids" in untouched) == (0, False)
    assert run.run_metadata["totals"] == {
        "planned": 4,
        "judged": 1,
        "skipped_existing": 0,
        "failed": 2,
    }
