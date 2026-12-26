"""The agent's tools (10.28): three read-only tools and submit's check.

Everything runs on an in-memory database. The passage search is a fake,
because the real one needs pgvector; the model, in the last test, is 10.26's
MockProvider replaying a turn script. Nothing is billed.

The small world below has one document re-extracted (its old signal is not
current), one document whose newest run is a mock (that run's signal is not
current either), one signal judged for this assumption and one judged only for
another.
"""

import json
from collections.abc import Generator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session

from backend.app.ai.providers.mock_provider import MockProvider, scripted_turn
from backend.app.ai.providers.turns import ToolCall
from backend.app.core.database import Base
from backend.app.models import (
    Company,
    CompanyAlias,
    CompanyNodeExposure,
    ExtractedSignal,
    ExtractionRun,
    InvestmentThesis,
    SourceDocument,
    SupplyChainNode,
    SupplyChainNodeRelation,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.rag.retrieval import RetrievedChunk
from backend.app.schemas.extracted_signal import SignalType
from backend.app.services.common.run_trace import RunTrace
from backend.app.services.theses import agent_tools
from backend.app.services.theses.agent_runtime import SUBMIT_TOOL, AgentTask, run_agent
from backend.app.services.theses.agent_tools import (
    DROP_REASONS,
    EXCERPT_CHARS,
    SEARCHED_CHARS,
    SUMMARY_CHARS,
    WHY_CHARS,
    CheckedSubmission,
    DroppedId,
    ThesisAgentTools,
    ToolInputError,
)

TABLES = [
    Company.__table__,
    CompanyAlias.__table__,
    CompanyNodeExposure.__table__,
    SupplyChainNode.__table__,
    SupplyChainNodeRelation.__table__,
    SourceDocument.__table__,
    ExtractionRun.__table__,
    ExtractedSignal.__table__,
    InvestmentThesis.__table__,
    ThesisAssumption.__table__,
    ThesisImpact.__table__,
]

COWOS = "CoWoS / Advanced Packaging"
LONG_SUMMARY = "TSMC is adding CoWoS capacity. " * 12


@pytest.fixture
def db() -> Generator[Session, None, None]:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(bind=engine, tables=TABLES)

    with Session(engine) as session:
        yield session

    engine.dispose()


@dataclass
class World:
    thesis_id: int
    assumption_id: int
    # Current, unjudged, on CoWoS, from TSMC; its summary is long.
    s1: int
    # Current, on CoWoS, from TSMC; judged for this assumption.
    s2: int
    # Current, unjudged, on ABF, from Unimicron.
    s3: int
    # Current, on CoWoS, no company; judged only for the other assumption.
    s4: int
    # Replaced by a later extraction of the same document.
    s_old: int
    # From a mock run, which never counts as current.
    s_mock: int


def add(db: Session, row: Any) -> Any:
    db.add(row)
    db.flush()
    return row


def add_signal(
    db: Session,
    run: ExtractionRun,
    *,
    node: SupplyChainNode,
    company: Company | None = None,
    signal_type: str = "capacity_expansion",
    summary: str = "a signal",
) -> int:
    signal = add(
        db,
        ExtractedSignal(
            source_document_id=run.source_document_id,
            extraction_run_id=run.id,
            node_id=node.id,
            company_id=company.id if company else None,
            company=company.name if company else None,
            supply_chain_node=node.name,
            signal_type=signal_type,
            sentiment="positive",
            summary=summary,
            confidence_level="high",
            evidence_level="secondary",
            evidence_directness="direct",
            salience="high",
            time_horizon="medium_term",
        ),
    )
    return signal.id


@pytest.fixture
def world(db: Session) -> World:
    cowos = add(db, SupplyChainNode(name=COWOS))
    abf = add(db, SupplyChainNode(name="ABF Substrate"))
    accelerator = add(db, SupplyChainNode(name="AI Accelerator"))
    # Both links leave CoWoS. The type says that ABF is its supplier and the
    # accelerator its customer.
    add(
        db,
        SupplyChainNodeRelation(
            from_node_id=cowos.id, to_node_id=abf.id, relation_type="depends_on"
        ),
    )
    add(
        db,
        SupplyChainNodeRelation(
            from_node_id=cowos.id,
            to_node_id=accelerator.id,
            relation_type="supplier_to",
        ),
    )

    tsmc = add(db, Company(name="TSMC", ticker="2330"))
    add(
        db,
        CompanyAlias(
            company_id=tsmc.id, alias="台積電", normalized_alias="台積電", source="test"
        ),
    )
    unimicron = add(db, Company(name="Unimicron", ticker="3037"))
    add(
        db,
        CompanyNodeExposure(
            company_id=tsmc.id, node_id=cowos.id, exposure_type="exposed_to"
        ),
    )
    add(
        db,
        CompanyNodeExposure(
            company_id=unimicron.id, node_id=abf.id, exposure_type="exposed_to"
        ),
    )

    note = add(
        db,
        SourceDocument(
            title="Packaging note",
            source_type="note",
            raw_text="x",
            published_at="2026-11-02",
        ),
    )
    other = add(
        db, SourceDocument(title="Supply check", source_type="note", raw_text="x")
    )

    def run(
        document: SourceDocument, provider: str = "ClaudeProvider"
    ) -> ExtractionRun:
        return add(
            db,
            ExtractionRun(
                source_document_id=document.id,
                model_provider=provider,
                model_name="m",
                status="success",
            ),
        )

    note_old, note_new = run(note), run(note)
    other_real = run(other)
    other_mock = run(other, provider="MockProvider")

    world = World(
        thesis_id=0,
        assumption_id=0,
        s1=add_signal(db, note_new, node=cowos, company=tsmc, summary=LONG_SUMMARY),
        s2=add_signal(
            db, note_new, node=cowos, company=tsmc, signal_type="demand_increase"
        ),
        s3=add_signal(
            db, note_new, node=abf, company=unimicron, signal_type="supply_shortage"
        ),
        s4=add_signal(db, other_real, node=cowos, signal_type="capacity_constraint"),
        s_old=add_signal(db, note_old, node=cowos, company=tsmc),
        s_mock=add_signal(db, other_mock, node=cowos),
    )

    thesis = add(db, InvestmentThesis(title="CoWoS stays tight"))
    this = add(
        db,
        ThesisAssumption(thesis_id=thesis.id, description="CoWoS capacity stays short"),
    )
    other_assumption = add(
        db, ThesisAssumption(thesis_id=thesis.id, description="ABF prices rise")
    )
    for assumption, signal_id in ((this, world.s2), (other_assumption, world.s4)):
        add(
            db,
            ThesisImpact(
                thesis_id=thesis.id,
                assumption_id=assumption.id,
                signal_id=signal_id,
                impact="support",
                impact_weight="medium",
            ),
        )

    world.thesis_id = thesis.id
    world.assumption_id = this.id
    return world


def chunk(chunk_id: int, content: str = "CoWoS lead times stretch.") -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        source_document_id=1,
        source_title="Packaging note",
        source_url=None,
        published_at="2026-11-02",
        chunk_index=0,
        content=content,
        score=0.5,
    )


@dataclass
class FakeSearch:
    """Stands in for the hybrid search. It returns every chunk it holds,
    whatever top_k says, so the tools' own cut is what gets tested."""

    chunks: list[RetrievedChunk] = field(
        default_factory=lambda: [chunk(101), chunk(102)]
    )
    calls: list[tuple[str, int]] = field(default_factory=list)

    def __call__(self, query: str, top_k: int) -> Sequence[RetrievedChunk]:
        self.calls.append((query, top_k))
        return self.chunks


def make_tools(db: Session, world: World, **kwargs: Any) -> ThesisAgentTools:
    kwargs.setdefault("search", FakeSearch())
    return ThesisAgentTools(
        db, thesis_id=world.thesis_id, assumption_id=world.assumption_id, **kwargs
    )


def call(tools: ThesisAgentTools, name: str, **tool_input: Any) -> dict[str, Any]:
    return json.loads(tools.dispatch(ToolCall(id="c1", name=name, input=tool_input)))


def ids(result: dict[str, Any]) -> list[int]:
    return [signal["signal_id"] for signal in result["signals"]]


# --- specs ---------------------------------------------------------------------


def test_specs_offer_the_four_tools_with_their_caps_in_the_schemas(
    db: Session, world: World
) -> None:
    specs = make_tools(db, world, max_nominations=4).specs()
    by_name = {spec["name"]: spec["input_schema"]["properties"] for spec in specs}

    assert list(by_name) == [
        "search_passages",
        "find_signals",
        "graph_neighbors",
        SUBMIT_TOOL,
    ]
    assert by_name["search_passages"]["top_k"]["maximum"] == 8
    assert by_name["find_signals"]["limit"]["maximum"] == 20
    assert by_name["find_signals"]["signal_type"]["enum"] == [
        t.value for t in SignalType
    ]
    assert by_name[SUBMIT_TOOL]["passages_without_signal"]["maxItems"] == 5

    # Each run gets its own copy: building the next run's specs leaves this
    # run's cap as it was.
    next_specs = make_tools(db, world).specs()
    assert by_name[SUBMIT_TOOL]["nominations"]["maxItems"] == 4
    assert next_specs[-1]["input_schema"]["properties"]["nominations"]["maxItems"] == 15


# --- search_passages -----------------------------------------------------------


def test_search_passages_returns_short_excerpts_and_holds_top_k_to_its_cap(
    db: Session, world: World
) -> None:
    long_text = "Lead times   stretch.\n" * 40
    search = FakeSearch(chunks=[chunk(100 + n, long_text) for n in range(12)])
    tools = make_tools(db, world, search=search)

    result = call(tools, "search_passages", query="  CoWoS lead times ", top_k=50)

    assert search.calls == [("CoWoS lead times", 8)]
    assert [passage["chunk_id"] for passage in result["passages"]] == list(
        range(100, 108)
    )
    first = result["passages"][0]
    assert set(first) == {
        "chunk_id",
        "source_document_id",
        "title",
        "published_at",
        "excerpt",
    }
    assert len(first["excerpt"]) == EXCERPT_CHARS
    assert first["excerpt"].startswith("Lead times stretch. Lead")
    assert first["excerpt"].endswith("…")


def test_search_passages_defaults_to_five_and_raises_a_low_top_k_to_one(
    db: Session, world: World
) -> None:
    search = FakeSearch()
    tools = make_tools(db, world, search=search)

    call(tools, "search_passages", query="CoWoS")
    call(tools, "search_passages", query="CoWoS", top_k=0)

    assert search.calls == [("CoWoS", 5), ("CoWoS", 1)]


def test_search_passages_reads_a_quoted_top_k(db: Session, world: World) -> None:
    search = FakeSearch()

    call(make_tools(db, world, search=search), "search_passages", query="x", top_k="2")

    assert search.calls == [("x", 2)]


@pytest.mark.parametrize("tool_input", [{}, {"query": "   "}, {"query": 7}])
def test_search_passages_needs_a_query(
    db: Session, world: World, tool_input: dict[str, Any]
) -> None:
    with pytest.raises(ToolInputError, match="query"):
        make_tools(db, world).dispatch(
            ToolCall(id="c1", name="search_passages", input=tool_input)
        )


# --- find_signals --------------------------------------------------------------


def test_find_signals_shows_the_current_generation_unjudged_first(
    db: Session, world: World
) -> None:
    result = call(make_tools(db, world), "find_signals", node=COWOS)

    # s_old was replaced and s_mock came from a mock run: neither is current.
    assert ids(result) == [world.s1, world.s4, world.s2]
    assert result["total"] == 3
    assert result["matched"] == {"node": COWOS}
    judged = {
        signal["signal_id"]: signal["already_judged"] for signal in result["signals"]
    }
    # s4 was judged, but for another assumption.
    assert judged == {world.s1: False, world.s4: False, world.s2: True}


def test_find_signals_returns_the_fields_of_section_2_8_with_a_short_summary(
    db: Session, world: World
) -> None:
    first = call(make_tools(db, world), "find_signals", node=COWOS)["signals"][0]

    assert first == {
        "signal_id": world.s1,
        "company": "TSMC",
        "node": COWOS,
        "type": "capacity_expansion",
        "sentiment": "positive",
        "summary": first["summary"],
        "time_horizon": "medium_term",
        "source_document_id": first["source_document_id"],
        "source": "Packaging note",
        "published_at": "2026-11-02",
        "already_judged": False,
    }
    assert len(first["summary"]) == SUMMARY_CHARS
    assert first["summary"].endswith("…")


def test_find_signals_resolves_a_company_by_its_alias(
    db: Session, world: World
) -> None:
    result = call(make_tools(db, world), "find_signals", company="台積電")

    assert result["matched"] == {"company": "TSMC"}
    assert ids(result) == [world.s1, world.s2]


def test_find_signals_applies_every_filter_given(db: Session, world: World) -> None:
    tools = make_tools(db, world)
    note_id = call(tools, "find_signals", company="TSMC")["signals"][0][
        "source_document_id"
    ]

    assert ids(call(tools, "find_signals", signal_type="supply_shortage")) == [world.s3]
    assert ids(call(tools, "find_signals", node=COWOS, source_document_id=note_id)) == [
        world.s1,
        world.s2,
    ]
    assert ids(
        call(
            tools,
            "find_signals",
            node=COWOS,
            signal_type="demand_increase",
            company="TSMC",
        )
    ) == [world.s2]


def test_find_signals_reports_the_total_when_the_limit_cuts(
    db: Session, world: World
) -> None:
    result = call(make_tools(db, world), "find_signals", node=COWOS, limit=0)

    assert ids(result) == [world.s1]
    assert result["total"] == 3


def test_find_signals_pages_on_when_the_same_filters_come_again(
    db: Session, world: World
) -> None:
    tools = make_tools(db, world)

    pages = [ids(call(tools, "find_signals", node=COWOS, limit=1)) for _ in range(3)]

    # Unjudged signals not shown yet come first, so the second call moves on.
    # Once every unjudged one has been shown, they come round again before
    # the judged s2: being judged still counts first.
    assert pages == [[world.s1], [world.s4], [world.s1]]
    assert ids(call(tools, "find_signals", node=COWOS)) == [
        world.s1,
        world.s4,
        world.s2,
    ]


def test_find_signals_reads_quoted_numbers_as_numbers(
    db: Session, world: World
) -> None:
    note_id = call(make_tools(db, world), "find_signals", company="TSMC")["signals"][0][
        "source_document_id"
    ]
    tools = make_tools(db, world)

    result = call(
        tools, "find_signals", node=COWOS, source_document_id=f" {note_id} ", limit="1"
    )

    assert ids(result) == [world.s1]
    assert result["total"] == 2
    # A quoted count out of range is pulled back in like any other.
    assert len(ids(call(tools, "find_signals", node=COWOS, limit="-3"))) == 1


@pytest.mark.parametrize(
    ("tool_input", "note"),
    [
        ({"company": "Intel"}, "No company in the graph is called 'Intel'"),
        ({"node": "cowos"}, "No node is named exactly 'cowos'"),
        ({"company": "TSMC", "node": "HBM"}, "No node is named exactly 'HBM'"),
    ],
)
def test_find_signals_answers_a_name_it_cannot_resolve_with_a_note(
    db: Session, world: World, tool_input: dict[str, Any], note: str
) -> None:
    result = call(make_tools(db, world), "find_signals", **tool_input)

    assert result["signals"] == []
    assert result["total"] == 0
    assert result["note"].startswith(note)


@pytest.mark.parametrize(
    ("tool_input", "message"),
    [
        ({}, "at least one"),
        ({"limit": 5}, "at least one"),
        ({"signal_type": "boom"}, "signal_type is one of"),
        ({"source_document_id": "1.5"}, "source_document_id must be an integer"),
        ({"source_document_id": "1_000"}, "source_document_id must be an integer"),
        ({"source_document_id": "１２"}, "source_document_id must be an integer"),
        ({"source_document_id": True}, "source_document_id must be an integer"),
        ({"company": ["TSMC"]}, "company must be a string"),
    ],
)
def test_find_signals_refuses_input_the_model_has_to_fix(
    db: Session, world: World, tool_input: dict[str, Any], message: str
) -> None:
    with pytest.raises(ToolInputError, match=message):
        make_tools(db, world).dispatch(
            ToolCall(id="c1", name="find_signals", input=tool_input)
        )


# --- graph_neighbors -----------------------------------------------------------


def test_graph_neighbors_of_a_company_come_from_expand_graph_context(
    db: Session, world: World
) -> None:
    result = call(make_tools(db, world), "graph_neighbors", company="2330")

    assert result["subject"] == {"company": "TSMC"}
    # The company itself, Ask's "question subject", is left out.
    assert result["neighbors"] == [
        {
            "kind": "exposed_node",
            "name": COWOS,
            "relation": f"TSMC -> {COWOS} [exposed_to]",
        },
        {
            "kind": "upstream_node",
            "name": "ABF Substrate",
            "relation": f"{COWOS} -> ABF Substrate [depends_on]",
        },
        {
            "kind": "downstream_node",
            "name": "AI Accelerator",
            "relation": f"{COWOS} -> AI Accelerator [supplier_to]",
        },
    ]
    assert result["total"] == 3


def test_graph_neighbors_of_a_node_are_its_suppliers_customers_and_companies(
    db: Session, world: World
) -> None:
    result = call(make_tools(db, world), "graph_neighbors", node=COWOS)

    assert result["subject"] == {"node": COWOS}
    assert result["neighbors"] == [
        {
            "kind": "upstream_node",
            "name": "ABF Substrate",
            "relation": f"{COWOS} -> ABF Substrate [depends_on]",
        },
        {
            "kind": "downstream_node",
            "name": "AI Accelerator",
            "relation": f"{COWOS} -> AI Accelerator [supplier_to]",
        },
        {
            "kind": "exposed_company",
            "name": "TSMC",
            "relation": f"TSMC -> {COWOS} [exposed_to]",
        },
    ]


def test_graph_neighbors_sees_a_link_from_its_other_end_as_the_other_side(
    db: Session, world: World
) -> None:
    result = call(make_tools(db, world), "graph_neighbors", node="ABF Substrate")

    # CoWoS lists ABF Substrate as its supplier, so here CoWoS is the customer.
    assert result["neighbors"][0] == {
        "kind": "downstream_node",
        "name": COWOS,
        "relation": f"{COWOS} -> ABF Substrate [depends_on]",
    }


def test_graph_neighbors_cuts_a_long_list_and_says_how_long_it_was(
    db: Session, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(agent_tools, "NEIGHBORS_MAX", 1)

    result = call(make_tools(db, world), "graph_neighbors", node=COWOS)

    assert len(result["neighbors"]) == 1
    assert result["total"] == 3


def test_graph_neighbors_answers_an_unknown_name_with_a_note(
    db: Session, world: World
) -> None:
    tools = make_tools(db, world)

    assert call(tools, "graph_neighbors", company="Intel")["neighbors"] == []
    assert call(tools, "graph_neighbors", node="HBM")["note"].startswith(
        "No node is named exactly 'HBM'"
    )


@pytest.mark.parametrize(
    "tool_input", [{}, {"company": "TSMC", "node": COWOS}, {"company": " "}]
)
def test_graph_neighbors_needs_exactly_one_of_company_or_node(
    db: Session, world: World, tool_input: dict[str, Any]
) -> None:
    with pytest.raises(ToolInputError, match="exactly one"):
        make_tools(db, world).dispatch(
            ToolCall(id="c1", name="graph_neighbors", input=tool_input)
        )


# --- dispatch ------------------------------------------------------------------


@pytest.mark.parametrize("name", [SUBMIT_TOOL, "get_source_document"])
def test_dispatch_runs_only_the_three_read_only_tools(
    db: Session, world: World, name: str
) -> None:
    with pytest.raises(ToolInputError, match="not a read-only tool"):
        make_tools(db, world).dispatch(ToolCall(id="c1", name=name, input={}))


def test_dispatch_and_submit_refuse_input_that_is_not_an_object(
    db: Session, world: World
) -> None:
    tools = make_tools(db, world)

    with pytest.raises(ToolInputError, match="JSON object"):
        tools.dispatch(ToolCall(id="c1", name="find_signals", input=["TSMC"]))
    with pytest.raises(ToolInputError, match="JSON object"):
        tools.submit(["TSMC"])


def test_hybrid_search_passes_the_query_and_top_k_to_the_products_search(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, Any]] = []

    def fake_hybrid(**kwargs: Any) -> list[RetrievedChunk]:
        calls.append(kwargs)
        return [chunk(101)]

    monkeypatch.setattr(agent_tools, "search_document_chunks_hybrid", fake_hybrid)
    provider = object()

    found = agent_tools.hybrid_search(db, provider)("CoWoS lead times", 7)

    assert found == [chunk(101)]
    assert calls == [
        {"db": db, "query": "CoWoS lead times", "provider": provider, "top_k": 7}
    ]


def test_dispatch_returns_compact_json_that_keeps_non_ascii_names(
    db: Session, world: World
) -> None:
    text = make_tools(db, world).dispatch(
        ToolCall(id="c1", name="graph_neighbors", input={"company": "台積電"})
    )

    assert ", " not in text
    assert json.loads(text)["subject"] == {"company": "TSMC"}
    assert "\\u" not in make_tools(db, world).dispatch(
        ToolCall(id="c2", name="find_signals", input={"company": "欣興"})
    )


# --- submit --------------------------------------------------------------------


def nomination(signal_id: int, why: str = "lead times stretch") -> dict[str, Any]:
    return {"signal_id": signal_id, "why": why}


def submit_input(*signal_ids: int, **overrides: Any) -> dict[str, Any]:
    tool_input: dict[str, Any] = {
        "nominations": [nomination(signal_id) for signal_id in signal_ids],
        "searched": "CoWoS capacity; ABF supply",
        "outcome": "nominated" if signal_ids else "nothing_found",
    }
    tool_input.update(overrides)
    return tool_input


def test_submit_accepts_shown_current_unjudged_signals(
    db: Session, world: World
) -> None:
    tools = make_tools(db, world)
    call(tools, "find_signals", node=COWOS)

    checked = tools.submit(submit_input(world.s1, world.s4))

    assert checked == CheckedSubmission(
        outcome="nominated",
        nominated_ids=(world.s1, world.s4),
        accepted_ids=(world.s1, world.s4),
        dropped=(),
        whys={world.s1: "lead times stretch", world.s4: "lead times stretch"},
        passages_without_signal=(),
        dropped_passages=(),
        searched="CoWoS capacity; ABF supply",
    )


def test_submit_drops_each_failing_id_with_its_reason(
    db: Session, world: World
) -> None:
    tools = make_tools(db, world)
    call(tools, "find_signals", node=COWOS)  # shows s1, s4, s2 only

    checked = tools.submit(
        submit_input(
            world.s1, world.s1, 9999, world.s_old, world.s_mock, world.s2, world.s3
        )
    )

    assert checked.accepted_ids == (world.s1,)
    assert checked.dropped == (
        DroppedId(world.s1, "duplicate"),
        DroppedId(9999, "unknown"),
        DroppedId(world.s_old, "not_current"),
        DroppedId(world.s_mock, "not_current"),
        DroppedId(world.s2, "already_judged"),
        # Real, current and unjudged, but the model was never shown it.
        DroppedId(world.s3, "not_seen"),
    )
    assert {dropped.reason for dropped in checked.dropped} == set(DROP_REASONS)
    assert len(checked.nominated_ids) == 7


def test_submit_accepts_only_what_the_limit_let_the_model_see(
    db: Session, world: World
) -> None:
    tools = make_tools(db, world)
    call(tools, "find_signals", node=COWOS, limit=1)  # s1 only

    checked = tools.submit(submit_input(world.s1, world.s4))

    assert checked.accepted_ids == (world.s1,)
    assert checked.dropped == (DroppedId(world.s4, "not_seen"),)


def test_judged_ids_given_by_the_caller_replace_the_databases(
    db: Session, world: World
) -> None:
    # As an offline run does whose round one wrote no ThesisImpact: s1 counts
    # as judged, and s2, judged in the database, does not.
    tools = make_tools(db, world, judged_ids=iter([world.s1]))

    result = call(tools, "find_signals", node=COWOS)
    checked = tools.submit(submit_input(world.s1, world.s2))

    assert ids(result) == [world.s2, world.s4, world.s1]
    assert [signal["already_judged"] for signal in result["signals"]] == [
        False,
        False,
        True,
    ]
    assert checked.accepted_ids == (world.s2,)
    assert checked.dropped == (DroppedId(world.s1, "already_judged"),)


def test_an_empty_judged_ids_means_nothing_is_judged(db: Session, world: World) -> None:
    tools = make_tools(db, world, judged_ids=[])
    call(tools, "find_signals", node=COWOS)

    assert tools.submit(submit_input(world.s2)).accepted_ids == (world.s2,)


def test_submit_reads_quoted_ids_as_numbers(db: Session, world: World) -> None:
    tools = make_tools(db, world)
    call(tools, "find_signals", node=COWOS)
    call(tools, "search_passages", query="CoWoS")

    checked = tools.submit(
        submit_input(
            nominations=[nomination(str(world.s1), "first"), nomination(world.s1)],
            passages_without_signal=["101", 102],
            outcome="nominated",
        )
    )

    assert checked.nominated_ids == (world.s1, world.s1)
    assert checked.accepted_ids == (world.s1,)
    assert checked.dropped == (DroppedId(world.s1, "duplicate"),)
    assert checked.whys == {world.s1: "first"}
    assert checked.passages_without_signal == (101, 102)


def test_submit_keeps_only_passages_search_returned(db: Session, world: World) -> None:
    tools = make_tools(db, world)
    call(tools, "search_passages", query="CoWoS")  # returns 101 and 102

    checked = tools.submit(submit_input(passages_without_signal=[101, 101, 555, 102]))

    assert checked.outcome == "nothing_found"
    assert checked.accepted_ids == ()
    assert checked.passages_without_signal == (101, 102)
    assert checked.dropped_passages == (
        DroppedId(101, "duplicate"),
        DroppedId(555, "not_seen"),
    )


def test_submit_cuts_why_and_searched_instead_of_refusing(
    db: Session, world: World
) -> None:
    tools = make_tools(db, world)
    call(tools, "find_signals", node=COWOS)

    checked = tools.submit(
        submit_input(
            nominations=[
                nomination(world.s1, "x" * 200),
                {"signal_id": world.s4},
                nomination(world.s1, "second"),
            ],
            searched="y" * 500,
            outcome="nominated",
        )
    )

    assert len(checked.whys[world.s1]) == WHY_CHARS
    assert checked.whys[world.s4] == ""
    assert len(checked.searched) == SEARCHED_CHARS


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"outcome": "done"}, "outcome is one of"),
        ({"nominations": "1, 2"}, "nominations is a list"),
        ({"nominations": [nomination(1)] * 3}, "at most 2 signals"),
        (
            {"nominations": [{"signal_id": "twelve", "why": "x"}]},
            r"nominations\[0\] needs an integer",
        ),
        (
            {"nominations": [nomination(1), {"signal_id": True}]},
            r"nominations\[1\] needs an integer",
        ),
        ({"nominations": [7]}, r"nominations\[0\] needs an integer"),
        ({"passages_without_signal": ["chunk 101"]}, "list of chunk_ids"),
        ({"passages_without_signal": [1, 2, 3, 4, 5, 6]}, "at most 5"),
        ({"outcome": "nominated", "nominations": []}, "no nominations"),
        (
            {"outcome": "nothing_found", "nominations": [nomination(1)]},
            "there are nominations",
        ),
    ],
)
def test_submit_refuses_a_malformed_submission(
    db: Session, world: World, overrides: dict[str, Any], message: str
) -> None:
    tools = make_tools(db, world, max_nominations=2)

    with pytest.raises(ToolInputError, match=message):
        tools.submit(submit_input(**overrides))


def test_submit_takes_exactly_the_most_nominations_and_passages_allowed(
    db: Session, world: World
) -> None:
    tools = make_tools(
        db, world, max_nominations=2, search=FakeSearch([chunk(n) for n in range(5)])
    )
    call(tools, "find_signals", node=COWOS)
    call(tools, "search_passages", query="CoWoS", top_k=8)

    checked = tools.submit(
        submit_input(world.s1, world.s4, passages_without_signal=[0, 1, 2, 3, 4])
    )

    assert checked.accepted_ids == (world.s1, world.s4)
    assert checked.passages_without_signal == (0, 1, 2, 3, 4)


# --- the whole run, read-only --------------------------------------------------


def test_a_whole_agent_run_reads_and_never_writes(
    db: Session, world: World, tmp_path: Path
) -> None:
    """The real tools behind run_agent: the model searches, looks up signals,
    walks the graph and submits one shown and one unshown signal. Any flush
    during the run fails the test, so the tools cannot have written."""

    impacts_before = db.scalar(select(func.count()).select_from(ThesisImpact))
    tools = make_tools(db, world)
    provider = MockProvider(
        turn_script=[
            scripted_turn("t1", "search_passages", {"query": "CoWoS lead times"}),
            scripted_turn("t2", "find_signals", {"node": COWOS}),
            scripted_turn("t3", "graph_neighbors", {"company": "TSMC"}),
            scripted_turn(
                "t4",
                SUBMIT_TOOL,
                submit_input(world.s1, world.s3, passages_without_signal=[101]),
            ),
        ]
    )

    def refuse(*_: Any) -> None:
        raise AssertionError("The agent's tools wrote to the database.")

    event.listen(db, "before_flush", refuse)
    trace = RunTrace(tmp_path / "run.jsonl", trace_id=1)
    outcome = run_agent(
        AgentTask(
            assumption_id=world.assumption_id, mode="fill_gap", system="s", opening="o"
        ),
        provider,
        tools,
        trace,
    )
    event.remove(db, "before_flush", refuse)

    assert outcome.stop_reason == "submitted"
    assert outcome.tool_errors == 0
    assert outcome.submission.accepted_ids == (world.s1,)
    assert outcome.submission.dropped == (DroppedId(world.s3, "not_seen"),)
    assert outcome.submission.passages_without_signal == (101,)
    assert not (db.new or db.dirty or db.deleted)
    assert db.scalar(select(func.count()).select_from(ThesisImpact)) == impacts_before

    lines = [
        json.loads(line) for line in (tmp_path / "run.jsonl").read_text().splitlines()
    ]
    stop = next(line for line in lines if line["event"] == "agent_stop")
    assert (stop["nominated"], stop["accepted"]) == (2, 1)
    assert [line["name"] for line in lines if line["event"] == "tool_call"] == [
        "search_passages",
        "find_signals",
        "graph_neighbors",
        SUBMIT_TOOL,
    ]
