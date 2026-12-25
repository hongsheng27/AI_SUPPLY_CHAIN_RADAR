"""The decomposition service: one forced tool call and the gates around it.

The provider is scripted, so each test sets what the model returned and can check
whether a call was made at all: a refused thesis must cost nothing.
"""

from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from backend.app.ai.providers.base import LLMProvider
from backend.app.ai.providers.mock_provider import MockProvider
from backend.app.core.database import Base
from backend.app.models.supply_chain_node import SupplyChainNode
from backend.app.models.thesis import (
    InvestmentThesis,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.services.theses.thesis_decomposition_service import (
    DecompositionOutputError,
    DecompositionRefusedError,
    decompose_thesis,
    derive_thesis_node_id,
)

NARRATIVE = "AI capex keeps CoWoS tight, and HBM supply has to keep up with it."
PLACEHOLDER_TITLE = "AI capex keeps CoWoS tight"
NODE_NAMES = ["CSP Capex", "CoWoS / Advanced Packaging", "HBM"]


def make_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            SupplyChainNode.__table__,
            InvestmentThesis.__table__,
            ThesisAssumption.__table__,
            ThesisImpact.__table__,
        ],
    )

    return Session(engine)


def add_nodes(db: Session) -> dict[str, int]:
    nodes = [SupplyChainNode(name=name) for name in NODE_NAMES]
    db.add_all(nodes)
    db.flush()

    return {node.name: node.id for node in nodes}


def add_thesis(
    db: Session,
    *,
    status: str = "draft",
    narrative: str | None = NARRATIVE,
) -> InvestmentThesis:
    thesis = InvestmentThesis(
        title=PLACEHOLDER_TITLE,
        raw_narrative=narrative,
        status=status,
    )
    db.add(thesis)
    db.flush()

    return thesis


def add_assumption(db: Session, thesis: InvestmentThesis, description: str) -> int:
    assumption = ThesisAssumption(thesis_id=thesis.id, description=description)
    db.add(assumption)
    db.flush()

    return assumption.id


def add_judgment(db: Session, thesis: InvestmentThesis) -> None:
    # The signal id names no signal: SQLite does not enforce the key, and the
    # service only asks whether a judgment points at the thesis.
    db.add(
        ThesisImpact(
            thesis_id=thesis.id,
            signal_id=1,
            impact="support",
            impact_weight="high",
        )
    )
    db.flush()


def stored(db: Session, thesis: InvestmentThesis) -> list[ThesisAssumption]:
    return list(
        db.scalars(
            select(ThesisAssumption)
            .where(ThesisAssumption.thesis_id == thesis.id)
            .order_by(ThesisAssumption.id)
        )
    )


def item(description: str, node: str | None, importance: str = "medium") -> dict:
    return {
        "description": description,
        "related_node_name": node,
        "importance": importance,
    }


ONE_ASSUMPTION = {"title": "New title", "assumptions": [item("new", None)]}


class ScriptedProvider(LLMProvider):
    """Returns a fixed tool input, records each call, and can act during one."""

    def __init__(
        self,
        output: dict[str, Any],
        during_call: Callable[[], None] | None = None,
    ) -> None:
        self.output = output
        self.during_call = during_call
        self.calls: list[dict[str, Any]] = []

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict[str, Any],
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict[str, Any]:
        self.calls.append({"prompt": prompt, "tool": tool, "tool_name": tool_name})

        if self.during_call is not None:
            self.during_call()

        return self.output


def test_the_mock_decomposition_is_written_in_order_with_its_nodes() -> None:
    with make_session() as db:
        node_ids = add_nodes(db)
        thesis = add_thesis(db)

        outcome = decompose_thesis(db=db, thesis=thesis, provider=MockProvider())

        assumptions = stored(db, thesis)
        assert outcome.assumptions == assumptions
        assert [a.importance for a in assumptions] == ["high", "high", "medium", "low"]
        assert [a.related_node_id for a in assumptions] == [
            node_ids["CSP Capex"],
            node_ids["CoWoS / Advanced Packaging"],
            node_ids["HBM"],
            None,
        ]
        assert outcome.unmatched_node_names == []
        assert thesis.title == "AI capex keeps advanced packaging tight"
        # Each node is named once and two assumptions are high: the first named wins.
        assert thesis.related_node_id == node_ids["CSP Capex"]


def test_the_call_forces_the_decomposition_tool_on_the_narrative() -> None:
    with make_session() as db:
        thesis = add_thesis(db)
        provider = ScriptedProvider(ONE_ASSUMPTION)

        decompose_thesis(db=db, thesis=thesis, provider=provider)

        assert len(provider.calls) == 1
        call = provider.calls[0]
        assert call["tool_name"] == call["tool"]["name"] == "decompose_thesis"
        assert f"<narrative>\n{NARRATIVE}\n</narrative>" in call["prompt"]


@pytest.mark.parametrize("status", ["confirmed", "archived"])
def test_only_a_draft_is_decomposed_and_a_refusal_costs_no_call(status: str) -> None:
    with make_session() as db:
        thesis = add_thesis(db, status=status)
        provider = ScriptedProvider(ONE_ASSUMPTION)

        with pytest.raises(DecompositionRefusedError, match="only a draft"):
            decompose_thesis(db=db, thesis=thesis, provider=provider)

        assert provider.calls == []


def test_a_thesis_without_a_narrative_is_refused_before_the_call() -> None:
    with make_session() as db:
        thesis = add_thesis(db, narrative="   ")
        provider = ScriptedProvider(ONE_ASSUMPTION)

        with pytest.raises(DecompositionRefusedError, match="no narrative"):
            decompose_thesis(db=db, thesis=thesis, provider=provider)

        assert provider.calls == []


def test_a_thesis_with_judgments_is_refused_before_the_call() -> None:
    """Replacing the assumptions would orphan the judgments, so nothing changes."""

    with make_session() as db:
        thesis = add_thesis(db)
        add_assumption(db, thesis, "old")
        add_judgment(db, thesis)
        provider = ScriptedProvider(ONE_ASSUMPTION)

        with pytest.raises(DecompositionRefusedError, match="judgments"):
            decompose_thesis(db=db, thesis=thesis, provider=provider)

        assert provider.calls == []
        assert [a.description for a in stored(db, thesis)] == ["old"]


def confirm_elsewhere(db: Session, thesis: InvestmentThesis) -> None:
    # A plain table update, as another request would commit: the session's own
    # copy of the thesis still says draft until it is read again.
    table = InvestmentThesis.__table__
    db.execute(table.update().where(table.c.id == thesis.id).values(status="confirmed"))


@pytest.mark.parametrize(
    ("lands_during_call", "refusal"),
    [(confirm_elsewhere, "only a draft"), (add_judgment, "judgments")],
)
def test_a_change_during_the_call_is_seen_before_writing(
    lands_during_call: Callable[[Session, InvestmentThesis], None],
    refusal: str,
) -> None:
    """The call takes seconds; a confirm or a judgment in that time wins."""

    with make_session() as db:
        thesis = add_thesis(db)
        add_assumption(db, thesis, "old")
        provider = ScriptedProvider(
            ONE_ASSUMPTION,
            during_call=lambda: lands_during_call(db, thesis),
        )

        with pytest.raises(DecompositionRefusedError, match=refusal):
            decompose_thesis(db=db, thesis=thesis, provider=provider)

        assert len(provider.calls) == 1
        assert [a.description for a in stored(db, thesis)] == ["old"]
        assert thesis.title == PLACEHOLDER_TITLE


@pytest.mark.parametrize(
    "output",
    [
        {"title": "t", "assumptions": [item(f"a{n}", None) for n in range(7)]},
        {**ONE_ASSUMPTION, "verdict": "the thesis holds"},
        {"title": "t", "assumptions": [item("a", None, importance="critical")]},
    ],
    ids=["seven assumptions", "a verdict field", "importance critical"],
)
def test_output_that_fails_validation_writes_nothing(output: dict) -> None:
    with make_session() as db:
        thesis = add_thesis(db)
        add_assumption(db, thesis, "old")

        with pytest.raises(DecompositionOutputError, match="failed validation"):
            decompose_thesis(db=db, thesis=thesis, provider=ScriptedProvider(output))

        assert [a.description for a in stored(db, thesis)] == ["old"]
        assert thesis.title == PLACEHOLDER_TITLE


def test_a_name_with_no_node_is_saved_as_null_and_reported_once() -> None:
    with make_session() as db:
        node_ids = add_nodes(db)
        thesis = add_thesis(db)
        output = {
            "title": "t",
            "assumptions": [
                item("off the list", "Memory", "high"),
                item("on the list", "HBM"),
                item("off the list again", "Memory", "low"),
            ],
        }

        outcome = decompose_thesis(
            db=db, thesis=thesis, provider=ScriptedProvider(output)
        )

        assert [a.related_node_id for a in stored(db, thesis)] == [
            None,
            node_ids["HBM"],
            None,
        ]
        assert outcome.unmatched_node_names == ["Memory"]
        # The high assumption has no node, so it decides nothing about the thesis's.
        assert thesis.related_node_id == node_ids["HBM"]


def test_decomposing_again_replaces_only_this_thesis_assumptions() -> None:
    with make_session() as db:
        thesis = add_thesis(db)
        add_assumption(db, thesis, "old 1")
        add_assumption(db, thesis, "old 2")
        other = add_thesis(db)
        add_assumption(db, other, "another thesis")

        decompose_thesis(
            db=db, thesis=thesis, provider=ScriptedProvider(ONE_ASSUMPTION)
        )

        assert [a.description for a in stored(db, thesis)] == ["new"]
        assert [a.description for a in stored(db, other)] == ["another thesis"]
        assert thesis.title == "New title"


def named(node_id: int | None, importance: str = "medium") -> ThesisAssumption:
    return ThesisAssumption(
        description="a", related_node_id=node_id, importance=importance
    )


def test_the_thesis_node_is_the_one_most_assumptions_name() -> None:
    assert derive_thesis_node_id([named(1, "high"), named(2), named(2, "low")]) == 2


def test_a_tie_goes_to_the_more_important_assumption_then_the_first_named() -> None:
    assert derive_thesis_node_id([named(1, "medium"), named(2, "high")]) == 2
    assert derive_thesis_node_id([named(1, "high"), named(2, "high")]) == 1


def test_no_node_named_gives_the_thesis_no_node() -> None:
    assert derive_thesis_node_id([named(None, "high"), named(None)]) is None
