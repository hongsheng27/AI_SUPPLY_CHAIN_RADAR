"""Candidate generation, part one: company detection, the signal pool, the node,
node_1hop and company channels, and the cap (week-10.md §2.5).

Everything runs on an in-memory database; nothing here calls a model or an
embedding service.
"""

from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.core.database import Base
from backend.app.models import (
    Company,
    CompanyAlias,
    ExtractedSignal,
    ExtractionRun,
    SourceDocument,
    SupplyChainNode,
    SupplyChainNodeRelation,
    ThesisAssumption,
)
from backend.app.services.graph.entity_resolution import (
    CompanyResolver,
    detect_companies_in_text,
)
from backend.app.services.theses.candidate_generation import (
    CANDIDATE_CAP,
    COMPANY,
    NODE,
    NODE_ONE_HOP,
    SEMANTIC,
    Candidate,
    build_candidate_set,
    load_signal_pool,
    one_hop_node_ids,
    rank_key,
    rule_channel_hits,
)

TABLES = [
    Company.__table__,
    CompanyAlias.__table__,
    SupplyChainNode.__table__,
    SupplyChainNodeRelation.__table__,
    SourceDocument.__table__,
    ExtractionRun.__table__,
    ExtractedSignal.__table__,
]


@pytest.fixture
def db() -> Generator[Session, None, None]:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(bind=engine, tables=TABLES)

    with Session(engine) as session:
        yield session

    engine.dispose()


def add_company(
    db: Session,
    name: str,
    *,
    name_en: str | None = None,
    ticker: str | None = None,
    aliases: tuple[str, ...] = (),
) -> Company:
    company = Company(name=name, name_en=name_en, ticker=ticker)
    db.add(company)
    db.flush()

    for alias in aliases:
        db.add(
            CompanyAlias(
                company_id=company.id,
                alias=alias,
                normalized_alias=alias.casefold(),
                source="test",
            )
        )

    db.flush()
    return company


def add_node(db: Session, name: str) -> int:
    node = SupplyChainNode(name=name)
    db.add(node)
    db.flush()
    return node.id


def relate(db: Session, from_node_id: int, to_node_id: int) -> None:
    db.add(
        SupplyChainNodeRelation(
            from_node_id=from_node_id,
            to_node_id=to_node_id,
            relation_type="supplier_to",
        )
    )
    db.flush()


def add_run(
    db: Session,
    *,
    document_id: int,
    provider: str = "ClaudeProvider",
    status: str = "success",
) -> int:
    run = ExtractionRun(
        source_document_id=document_id,
        model_provider=provider,
        model_name="m",
        status=status,
    )
    db.add(run)
    db.flush()
    return run.id


def add_signal(
    db: Session,
    *,
    run_id: int,
    document_id: int = 1,
    node_id: int | None = None,
    company_id: int | None = None,
    summary: str = "a signal",
) -> int:
    signal = ExtractedSignal(
        source_document_id=document_id,
        extraction_run_id=run_id,
        node_id=node_id,
        company_id=company_id,
        signal_type="demand_increase",
        sentiment="positive",
        summary=summary,
        confidence_level="high",
        evidence_level="secondary",
        evidence_directness="direct",
        salience="high",
        time_horizon="medium_term",
    )
    db.add(signal)
    db.flush()
    return signal.id


def add_document(db: Session) -> int:
    document = SourceDocument(title="t", source_type="note", raw_text="x")
    db.add(document)
    db.flush()
    return document.id


def names(companies: list[Company]) -> list[str]:
    return [company.name for company in companies]


# --- company detection --------------------------------------------------------


def test_every_named_company_is_found_once_in_order_of_mention(db: Session) -> None:
    add_company(
        db, "Micron", name_en="Micron Technology", ticker="MU", aliases=("美光",)
    )
    add_company(db, "SK Hynix", ticker="000660")
    add_company(db, "Intel", ticker="INTC")
    resolver = CompanyResolver(db)

    found = detect_companies_in_text(
        resolver,
        "SK hynix and 美光 keep HBM tight; MU raises capex, as Micron said.",
    )

    assert names(found) == ["SK Hynix", "Micron"]


def test_a_name_inside_a_longer_word_is_not_a_mention(db: Session) -> None:
    add_company(db, "Micron", ticker="MU")
    resolver = CompanyResolver(db)

    found = detect_companies_in_text(
        resolver,
        "Unimicron and Murata raise substrate and capacitor prices.",
    )

    assert found == []


def test_the_longer_of_two_overlapping_names_wins(db: Session) -> None:
    add_company(db, "南電")
    add_company(db, "深南電路")
    add_company(db, "Samsung")
    add_company(db, "SEMCO", name_en="Samsung Electro-Mechanics")
    resolver = CompanyResolver(db)

    assert names(detect_companies_in_text(resolver, "深南電路 adds ABF lines.")) == [
        "深南電路"
    ]
    assert names(
        detect_companies_in_text(resolver, "Samsung Electro-Mechanics wins orders.")
    ) == ["SEMCO"]
    assert names(
        detect_companies_in_text(resolver, "深南電路 expands while 南電 holds prices.")
    ) == ["深南電路", "南電"]


def test_no_text_names_no_company(db: Session) -> None:
    add_company(db, "Micron")
    resolver = CompanyResolver(db)

    assert detect_companies_in_text(resolver, None) == []
    assert detect_companies_in_text(resolver, "") == []


# --- the signal pool ----------------------------------------------------------


def test_the_pool_holds_only_the_current_generation(db: Session) -> None:
    first = add_document(db)
    second = add_document(db)
    replaced = add_run(db, document_id=first)
    current = add_run(db, document_id=first)
    mock = add_run(db, document_id=second, provider="MockProvider")
    failed = add_run(db, document_id=second, status="failed")

    add_signal(db, run_id=replaced, document_id=first, summary="old")
    kept = [
        add_signal(db, run_id=current, document_id=first, summary="abc"),
        add_signal(db, run_id=current, document_id=first, summary="defgh"),
    ]
    add_signal(db, run_id=mock, document_id=second)
    add_signal(db, run_id=failed, document_id=second)

    pool = load_signal_pool(db)

    assert [signal.id for signal in pool.signals] == kept
    assert pool.fingerprint == (2, max(kept), 8)


def test_an_empty_pool_has_a_fingerprint_too(db: Session) -> None:
    assert load_signal_pool(db).fingerprint == (0, 0, 0)


# --- the three channels -------------------------------------------------------


def test_one_hop_goes_both_ways_and_stops_at_one(db: Session) -> None:
    hbm = add_node(db, "HBM")
    dram = add_node(db, "DRAM")
    equipment = add_node(db, "Memory Equipment")
    far = add_node(db, "Wafers")
    unrelated = add_node(db, "Power")
    relate(db, dram, hbm)
    relate(db, hbm, equipment)
    relate(db, equipment, far)
    relate(db, hbm, hbm)

    assert one_hop_node_ids(db, hbm) == {dram, equipment}
    assert one_hop_node_ids(db, unrelated) == set()


def test_each_channel_finds_its_own_signals(db: Session) -> None:
    hbm = add_node(db, "HBM")
    dram = add_node(db, "DRAM")
    other = add_node(db, "Power")
    relate(db, hbm, dram)
    micron = add_company(db, "Micron", aliases=("美光",))
    intel = add_company(db, "Intel")

    document = add_document(db)
    replaced = add_run(db, document_id=document)
    current = add_run(db, document_id=document)
    add_signal(db, run_id=replaced, node_id=hbm, company_id=micron.id)

    on_node = add_signal(db, run_id=current, node_id=hbm)
    one_hop = add_signal(db, run_id=current, node_id=dram)
    by_company = add_signal(db, run_id=current, node_id=other, company_id=micron.id)
    both = add_signal(db, run_id=current, node_id=hbm, company_id=micron.id)
    add_signal(db, run_id=current, node_id=other, company_id=intel.id)
    add_signal(db, run_id=current)

    assumption = ThesisAssumption(
        description="美光 keeps HBM supply short of accelerator demand.",
        related_node_id=hbm,
    )

    hits = rule_channel_hits(
        db=db,
        assumption=assumption,
        pool=load_signal_pool(db),
        resolver=CompanyResolver(db),
    )

    assert hits == {
        NODE: {on_node, both},
        NODE_ONE_HOP: {one_hop},
        COMPANY: {by_company, both},
    }


def test_an_assumption_without_node_or_company_reports_three_empty_channels(
    db: Session,
) -> None:
    node = add_node(db, "HBM")
    document = add_document(db)
    run = add_run(db, document_id=document)
    add_signal(db, run_id=run, node_id=node)

    hits = rule_channel_hits(
        db=db,
        assumption=ThesisAssumption(description="Export rules stay as they are."),
        pool=load_signal_pool(db),
        resolver=CompanyResolver(db),
    )

    assert hits == {NODE: set(), NODE_ONE_HOP: set(), COMPANY: set()}


# --- ranking and the cap ------------------------------------------------------


def test_more_channels_rank_first_then_the_better_channel() -> None:
    ordered = [
        Candidate(9, frozenset({COMPANY, NODE})),
        Candidate(8, frozenset({NODE, SEMANTIC}), semantic_score=0.9),
        Candidate(1, frozenset({COMPANY})),
        Candidate(2, frozenset({NODE})),
        Candidate(3, frozenset({NODE_ONE_HOP})),
        Candidate(4, frozenset({SEMANTIC}), semantic_score=0.99),
    ]

    # Given worst first, so the order has to come from the key.
    worst_first = list(reversed(ordered))

    assert sorted(worst_first, key=rank_key) == ordered


def test_within_a_channel_the_higher_score_then_the_lower_id_goes_first() -> None:
    ordered = [
        Candidate(7, frozenset({SEMANTIC}), semantic_score=0.8),
        Candidate(3, frozenset({SEMANTIC}), semantic_score=0.5),
        Candidate(5, frozenset({SEMANTIC}), semantic_score=0.5),
        Candidate(1, frozenset({SEMANTIC})),
    ]

    # Given worst first, so the order has to come from the key.
    worst_first = list(reversed(ordered))

    assert sorted(worst_first, key=rank_key) == ordered


def test_the_cap_keeps_the_best_and_records_what_it_cut() -> None:
    hits = {
        COMPANY: {1, 2},
        NODE: {2, 3, 4},
        NODE_ONE_HOP: set(),
    }

    result = build_candidate_set(
        strategy="test",
        params={"source": "unit"},
        hits=hits,
        cap=3,
    )

    assert [candidate.signal_id for candidate in result.candidates] == [2, 1, 3]
    assert result.candidates[0].channels == frozenset({COMPANY, NODE})
    assert result.dropped == [4]
    assert result.channel_counts == {COMPANY: 2, NODE: 3, NODE_ONE_HOP: 0}
    assert result.params == {"source": "unit", "cap": 3}
    assert result.strategy == "test"


def test_nothing_is_dropped_under_the_cap() -> None:
    result = build_candidate_set(
        strategy="test",
        params={},
        hits={NODE: set(range(1, CANDIDATE_CAP + 1))},
    )

    assert len(result.candidates) == CANDIDATE_CAP
    assert result.dropped == []
    assert result.params == {"cap": CANDIDATE_CAP}


def test_semantic_scores_order_the_semantic_candidates() -> None:
    result = build_candidate_set(
        strategy="test",
        params={},
        hits={SEMANTIC: {1, 2, 3}},
        semantic_scores={1: 0.2, 2: 0.9, 3: 0.5},
        cap=2,
    )

    assert [candidate.signal_id for candidate in result.candidates] == [2, 3]
    assert result.candidates[0].semantic_score == 0.9
    assert result.dropped == [1]


@pytest.mark.parametrize(
    ("hits", "cap"),
    [
        pytest.param({"agent": {1}}, CANDIDATE_CAP, id="a channel outside retrieval"),
        pytest.param({NODE: {1}}, 0, id="a cap of zero"),
    ],
)
def test_a_bad_channel_or_cap_is_refused(
    hits: dict[str, set[int]],
    cap: int,
) -> None:
    with pytest.raises(ValueError):
        build_candidate_set(strategy="test", params={}, hits=hits, cap=cap)
