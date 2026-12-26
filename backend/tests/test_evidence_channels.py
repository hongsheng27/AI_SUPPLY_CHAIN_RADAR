"""Where each judgment came from, and where round two stands (10.31,
week-10.md §2.6 階段三).

The thesis page labels each judgment with the strategy that proposed it, read
back from the runs' ledgers; each step's answer says where the agent round
is. Runs in the agent tests' world, with their fixtures: the mock provider
judges every pair support and replays one turn script per agent, so nothing
is billed.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.models import InvestmentThesis, PipelineRun
from backend.app.services.theses.agent_stage import AGENT_STRATEGY
from backend.app.services.theses.evidence_mapping_service import RUN_TYPE
from backend.app.services.theses.mapping_run_read_service import pair_channels
from backend.app.services.theses.run_ledger import StrategyPlan, write_ledger
from backend.tests import test_evidence_mapping_agent as agent_world
from backend.tests.ledger_builders import make_ledger, make_plan
from backend.tests.test_evidence_mapping_agent import (
    AgentJudge,
    map_evidence,
    register_agent_prompt,
    seeded_for_agents,
)

# The agent tests' fixtures, by the names the tests here ask for.
engine = agent_world.engine
db = agent_world.db
client = agent_world.client
judge = agent_world.judge
searches = agent_world.searches
trace_dir = agent_world.trace_dir
agent_on = agent_world.agent_on

RETRIEVAL = "retrieval_v2"


def labels(client: TestClient, thesis_id: int) -> dict[int, dict[int, Any]]:
    """found_by of every listed judgment: assumption id -> signal id -> label."""

    response = client.get(f"/theses/{thesis_id}")
    assert response.status_code == 200, response.text
    return {
        assumption["id"]: {
            impact["signal_id"]: impact["found_by"] for impact in assumption["impacts"]
        }
        for assumption in response.json()["assumptions"]
    }


# --- found_by on the thesis page ---------------------------------------------------


def test_the_thesis_page_labels_what_the_agent_found(
    client: TestClient, db: Session, judge: AgentJudge, searches: list[Any]
) -> None:
    seeded = seeded_for_agents(db, judge, "power")
    register_agent_prompt(db)
    signal = seeded.signals
    # The seed's one judgment was mapped before any run: no ledger lists it.
    assert labels(client, seeded.thesis_id) == {
        seeded.hbm_assumption: {signal["hbm"]: None},
        seeded.power_assumption: {},
    }

    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]
    for _ in range(3):
        map_evidence(client, seeded.thesis_id, run_id)
    found = labels(client, seeded.thesis_id)

    power = found[seeded.power_assumption]
    assert (power[signal["pcb"]], power[signal["dram"]]) == (
        AGENT_STRATEGY,
        AGENT_STRATEGY,
    )
    # Everything else round one planned, the seed's judgment included: the run
    # planned it again and skipped it as judged before.
    others = [
        label
        for assumption_id, by_signal in found.items()
        for signal_id, label in by_signal.items()
        if not (
            assumption_id == seeded.power_assumption
            and signal_id in (signal["pcb"], signal["dram"])
        )
    ]
    assert others and set(others) == {RETRIEVAL}


def test_with_no_run_a_judgment_has_no_label(
    client: TestClient, db: Session, judge: AgentJudge
) -> None:
    seeded = seeded_for_agents(db, judge)

    assert labels(client, seeded.thesis_id)[seeded.hbm_assumption] == {
        seeded.signals["hbm"]: None
    }


def add_run(
    db: Session,
    thesis_id: int,
    status: str,
    assumptions: dict[int, dict[str, StrategyPlan]],
) -> None:
    run = PipelineRun(run_type=RUN_TYPE, status=status)
    write_ledger(run, make_ledger(thesis_id=thesis_id, assumptions=assumptions))
    db.add(run)
    db.commit()


def test_an_agents_plan_wins_and_otherwise_the_oldest_run_does(db: Session) -> None:
    thesis = InvestmentThesis(title="t", status="confirmed")
    other = InvestmentThesis(title="other", status="confirmed")
    db.add_all([thesis, other])
    db.commit()
    # Oldest first. A run cut short counts too: it may have judged some pairs.
    add_run(
        db,
        thesis.id,
        "failed",
        {
            7: {
                RETRIEVAL: make_plan(candidate_ids=[1, 2], dropped=[9]),
                AGENT_STRATEGY: make_plan(candidate_ids=[5]),
            }
        },
    )
    add_run(
        db,
        thesis.id,
        "success",
        {
            7: {
                "retrieval_v2": make_plan(candidate_ids=[1, 3, 5]),
                AGENT_STRATEGY: make_plan(candidate_ids=[2, 4]),
            },
            8: {RETRIEVAL: make_plan(candidate_ids=[1])},
        },
    )
    # Another thesis's agent says nothing about this one.
    add_run(
        db, other.id, "success", {7: {AGENT_STRATEGY: make_plan(candidate_ids=[1])}}
    )

    assert pair_channels(db, thesis.id) == {
        (7, 1): RETRIEVAL,
        # An agent nominated it in the newer run, after the older run planned it.
        (7, 2): AGENT_STRATEGY,
        (7, 3): "retrieval_v2",
        (7, 4): AGENT_STRATEGY,
        # An agent nominated it first; a later run's plan does not undo that.
        (7, 5): AGENT_STRATEGY,
        (8, 1): RETRIEVAL,
    }


# --- round two's progress in each step's answer ------------------------------------


def test_each_step_says_where_round_two_stands(
    client: TestClient, db: Session, judge: AgentJudge, searches: list[Any]
) -> None:
    seeded = seeded_for_agents(db, judge, "hbm", "power")
    register_agent_prompt(db)

    opened = map_evidence(client, seeded.thesis_id).json()
    steps = [
        map_evidence(client, seeded.thesis_id, opened["run_id"]).json()
        for _ in range(5)
    ]

    assert opened["agent"] == {"planned": False, "ran": 0, "queued": 0}
    assert [(step["phase"], step["agent"]) for step in steps] == [
        ("agent", {"planned": True, "ran": 0, "queued": 2}),
        ("judging", {"planned": True, "ran": 1, "queued": 1}),
        ("agent", {"planned": True, "ran": 1, "queued": 1}),
        ("judging", {"planned": True, "ran": 2, "queued": 0}),
        ("done", {"planned": True, "ran": 2, "queued": 0}),
    ]


def test_a_run_with_nothing_to_look_into_says_so(
    client: TestClient, db: Session, judge: AgentJudge
) -> None:
    seeded = seeded_for_agents(db, judge)
    run_id = map_evidence(client, seeded.thesis_id).json()["run_id"]

    body = map_evidence(client, seeded.thesis_id, run_id).json()

    assert body["phase"] == "done"
    assert body["agent"] == {"planned": True, "ran": 0, "queued": 0}


def test_without_the_agent_phase_no_step_reports_one(
    client: TestClient, db: Session, judge: AgentJudge, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("THESIS_AGENT", "off")
    seeded = seeded_for_agents(db, judge, "hbm", "power")

    opened = map_evidence(client, seeded.thesis_id).json()
    body = map_evidence(client, seeded.thesis_id, opened["run_id"]).json()

    assert (opened["agent"], body["phase"], body["agent"]) == (None, "done", None)
