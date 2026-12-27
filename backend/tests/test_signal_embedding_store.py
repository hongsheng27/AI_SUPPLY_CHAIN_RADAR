"""The signal_embeddings table, and the cache that reads and fills it
(week-10.md §2.5).

The migration runs here on SQLite, as in test_pipeline_run_model, so the table
the tests use is the one the migration builds. Each batch gets a session of
its own, so a vector a later batch reads has come back from the table, not
from the first session's memory.
"""

import importlib.util
from collections.abc import Generator
from pathlib import Path
from types import ModuleType

import pytest
import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.models import SignalEmbedding
from backend.app.rag.embeddings import EmbeddingProvider, VoyageEmbeddingProvider
from backend.app.services.theses.candidate_generation import (
    PooledSignal,
    SignalEmbeddingCache,
    SignalPool,
    summary_hash,
)
from backend.tests.test_pipeline_run_model import run_step
from backend.tests.test_retrieval_v1 import (
    KeywordEmbeddings,
    ShortReply,
    documents_sent,
    pool_of,
)

MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "4ff792b69245_add_signal_embeddings.py"
)


class OtherModel(KeywordEmbeddings):
    """The same vectors, filed under another model's name."""

    model = "keyword-other"


def load_migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("add_signal_embeddings", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def engine() -> Generator[Engine, None, None]:
    engine = sa.create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    run_step(engine, load_migration().upgrade)
    yield engine
    engine.dispose()


@pytest.fixture
def make_session(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine)


def embed_batch(
    make_session: sessionmaker[Session],
    provider: EmbeddingProvider,
    pool: SignalPool,
) -> tuple[SignalEmbeddingCache, list[list[float]]]:
    """One batch in a session of its own, committed at the end as the route
    and the comparison script do."""

    with make_session() as session:
        cache = SignalEmbeddingCache(provider, db=session)
        vectors = cache.vectors_for(pool.signals)
        session.commit()

    return cache, vectors


def stored_rows(
    make_session: sessionmaker[Session],
) -> dict[tuple[int, str], SignalEmbedding]:
    with make_session() as session:
        return {
            (row.signal_id, row.model): row
            for row in session.scalars(select(SignalEmbedding))
        }


# --- the table ------------------------------------------------------------------


def test_the_migration_builds_the_table_the_model_describes(engine: Engine) -> None:
    dialect = engine.dialect
    inspector = sa.inspect(engine)
    built = {
        column["name"]: column for column in inspector.get_columns("signal_embeddings")
    }
    model = SignalEmbedding.__table__.columns

    assert set(built) == {column.name for column in model}

    for column in model:
        reflected = built[column.name]
        assert reflected["nullable"] == column.nullable, column.name
        assert (reflected["default"] is not None) == (
            column.server_default is not None
        ), column.name
        # SQLite reads a type it does not know back by affinity (VECTOR as
        # NUMERIC), so the vector column is checked on its own below.
        if column.name != "embedding":
            assert str(reflected["type"]) == str(column.type.compile(dialect=dialect))

    assert inspector.get_pk_constraint("signal_embeddings")["constrained_columns"] == [
        "signal_id",
        "model",
    ]
    [foreign_key] = inspector.get_foreign_keys("signal_embeddings")
    assert foreign_key["referred_table"] == "extracted_signals"
    assert foreign_key["options"] == {"ondelete": "CASCADE"}


def test_the_vector_column_has_no_fixed_dimension(engine: Engine) -> None:
    with engine.connect() as connection:
        ddl = connection.scalar(
            sa.text("SELECT sql FROM sqlite_master WHERE name = 'signal_embeddings'")
        )

    assert "embedding VECTOR NOT NULL" in ddl
    assert SignalEmbedding.__table__.c.embedding.type.dim is None


def test_the_downgrade_drops_the_table(engine: Engine) -> None:
    run_step(engine, load_migration().downgrade)

    assert "signal_embeddings" not in sa.inspect(engine).get_table_names()


# --- the cache with a session ---------------------------------------------------


def test_a_later_batch_reads_the_stored_vectors_instead_of_the_provider(
    make_session: sessionmaker[Session],
) -> None:
    pool = pool_of("HBM", "power", "PCB")
    _, first = embed_batch(make_session, KeywordEmbeddings(), pool)

    provider = KeywordEmbeddings()
    later, again = embed_batch(make_session, provider, pool)

    assert again == first == [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    assert provider.calls == []
    assert later.texts_embedded == 0


def test_only_the_summaries_not_stored_are_sent(
    make_session: sessionmaker[Session],
) -> None:
    embed_batch(make_session, KeywordEmbeddings(), pool_of("HBM", "power"))

    provider = KeywordEmbeddings()
    cache, vectors = embed_batch(make_session, provider, pool_of("HBM", "power", "PCB"))

    assert documents_sent(provider) == ["PCB"]
    assert vectors == [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    assert cache.texts_embedded == 1
    assert len(stored_rows(make_session)) == 3


def test_an_edited_summary_is_embedded_again_and_its_row_overwritten(
    make_session: sessionmaker[Session],
) -> None:
    embed_batch(make_session, KeywordEmbeddings(), pool_of("HBM", "power"))

    edited = SignalPool(
        signals=(
            PooledSignal(id=1, node_id=None, company_id=None, summary="HBM"),
            PooledSignal(id=2, node_id=None, company_id=None, summary="PCB now"),
        )
    )
    provider = KeywordEmbeddings()
    _, vectors = embed_batch(make_session, provider, edited)

    assert documents_sent(provider) == ["PCB now"]
    assert vectors == [[1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]

    rows = stored_rows(make_session)
    assert len(rows) == 2
    row = rows[(2, "KeywordEmbeddings")]
    assert row.summary_sha256 == summary_hash("PCB now")
    assert row.embedding == [0.0, 0.0, 1.0]


def test_each_model_keeps_its_own_rows(make_session: sessionmaker[Session]) -> None:
    pool = pool_of("HBM", "power")
    embed_batch(make_session, KeywordEmbeddings(), pool)

    provider = OtherModel()
    embed_batch(make_session, provider, pool)

    # Nothing stored under the first model is reused for the second.
    assert documents_sent(provider) == ["HBM", "power"]
    assert sorted(stored_rows(make_session)) == [
        (1, "KeywordEmbeddings"),
        (1, "keyword-other"),
        (2, "KeywordEmbeddings"),
        (2, "keyword-other"),
    ]


def test_a_short_reply_stores_nothing(make_session: sessionmaker[Session]) -> None:
    with make_session() as session:
        cache = SignalEmbeddingCache(ShortReply(), db=session)
        with pytest.raises(RuntimeError, match="Asked for 2 embeddings and got 1"):
            cache.vectors_for(pool_of("HBM", "power").signals)
        session.commit()

    assert stored_rows(make_session) == {}


def test_rows_are_filed_under_the_provider_model_name() -> None:
    voyage = VoyageEmbeddingProvider(api_key="not-a-real-key")

    assert SignalEmbeddingCache(voyage).model == "voyage-4-lite"
    assert SignalEmbeddingCache(KeywordEmbeddings()).model == "KeywordEmbeddings"
