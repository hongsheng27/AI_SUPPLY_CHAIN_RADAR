from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base
from backend.app.models import (
    Company,
    CompanyNodeExposure,
    ExtractedSignal,
    ExtractionRun,
    SourceDocument,
    SupplyChainNode,
    SupplyChainNodeRelation,
)
from backend.app.services.graph.edge_warnings import NO_SOURCE_NOTE
from backend.app.services.graph.graph_visualization_service import (
    get_graph_visualization,
)
from backend.scripts.seed_supply_chain_graph import (
    COMPANIES,
    EXPOSURES,
    NODES,
    RELATIONS,
    seed_supply_chain_graph,
    validate_graph_seed,
)

TEST_TABLES = [
    Company.__table__,
    SupplyChainNode.__table__,
    SourceDocument.__table__,
    CompanyNodeExposure.__table__,
    SupplyChainNodeRelation.__table__,
]


def test_graph_seed_is_schema_aligned_and_unique() -> None:
    validate_graph_seed()

    assert len(COMPANIES) == 87
    assert len(NODES) == 18
    assert len(EXPOSURES) == 84
    assert len(RELATIONS) == 9


def test_canonical_graph_seed_is_idempotent_without_source_documents() -> None:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine, tables=TEST_TABLES)

    try:
        with Session(engine) as db:
            seed_supply_chain_graph(db)
            db.commit()
            seed_supply_chain_graph(db)
            db.commit()

            assert db.scalar(select(func.count(Company.id))) == len(COMPANIES)
            assert db.scalar(select(func.count(SupplyChainNode.id))) == len(NODES)
            assert db.scalar(select(func.count(CompanyNodeExposure.id))) == len(
                EXPOSURES
            )
            assert db.scalar(select(func.count(SupplyChainNodeRelation.id))) == len(
                RELATIONS
            )
            assert db.scalar(select(func.count(SourceDocument.id))) == 0
    finally:
        Base.metadata.drop_all(bind=engine, tables=reversed(TEST_TABLES))
        engine.dispose()


def test_the_graph_page_says_that_seeded_links_have_no_source() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", poolclass=StaticPool)
    # The page also counts signals, so those tables have to exist, empty.
    tables = [*TEST_TABLES, ExtractionRun.__table__, ExtractedSignal.__table__]
    Base.metadata.create_all(bind=engine, tables=tables)

    try:
        with Session(engine) as db:
            seed_supply_chain_graph(db)
            db.flush()

            graph = get_graph_visualization(db)

        assert len(graph.edges) == len(EXPOSURES) + len(RELATIONS)
        assert graph.stats.unsourced_edge_count == len(graph.edges)
        assert {edge.schema_warning for edge in graph.edges} == {NO_SOURCE_NOTE}
        assert "unknown" not in {edge.relation_type for edge in graph.edges}
    finally:
        engine.dispose()
