"""The search by meaning, on a real Postgres.

Every other test runs on SQLite. SQLite has no vectors, so those tests replace this
search with a fake, and a mistake in its SQL would pass all of them.

TEST_POSTGRES_URL has to name an empty database that the migrations have run on. CI
sets it in the job that runs them; without it these tests are skipped. It is a
variable of its own, not DATABASE_URL, so that an ordinary test run can never write
into the database in .env. Each test is rolled back.
"""

import os
from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.models import DocumentChunk, SourceDocument
from backend.app.rag import lexical_index
from backend.app.rag.embeddings import EmbeddingProvider
from backend.app.rag.hybrid import search_document_chunks_hybrid
from backend.app.rag.retrieval import search_document_chunks_by_embedding

POSTGRES_URL = os.environ.get("TEST_POSTGRES_URL")
DIMENSIONS = 1024

pytestmark = pytest.mark.skipif(
    POSTGRES_URL is None, reason="needs TEST_POSTGRES_URL, a migrated Postgres"
)


@pytest.fixture
def db() -> Generator[Session]:
    engine = create_engine(POSTGRES_URL)

    with engine.connect() as connection:
        transaction = connection.begin()

        with Session(bind=connection) as session:
            assert session.query(DocumentChunk).count() == 0, "not an empty database"
            yield session

        transaction.rollback()

    engine.dispose()


def vector(*first_numbers: float) -> list[float]:
    """These numbers, then zeros up to the length the column takes."""

    return [*first_numbers, *[0.0] * (DIMENSIONS - len(first_numbers))]


def add_passages(db: Session, passages: dict[str, list[float] | None]) -> None:
    source = SourceDocument(
        title="A report", source_type="note", raw_text="\n".join(passages)
    )
    db.add(source)
    db.flush()

    for index, (content, embedding) in enumerate(passages.items()):
        db.add(
            DocumentChunk(
                source_document_id=source.id,
                chunk_index=index,
                content=content,
                embedding=embedding,
            )
        )

    db.flush()


class OneVector(EmbeddingProvider):
    """Gives every text the same vector."""

    def embed_text(self, text: str, *, input_type: str | None = None) -> list[float]:
        return vector(1.0)


def test_the_closest_in_direction_come_first(db: Session) -> None:
    add_passages(
        db,
        {
            "opposite": vector(-1.0),
            "in between": vector(1.0, 1.0),
            "not indexed yet": None,
            "at a right angle": vector(0.0, 1.0),
            # Longer than the question's vector. Only the direction counts.
            "the same direction": vector(3.0),
        },
    )

    found = search_document_chunks_by_embedding(
        db=db, query_embedding=vector(1.0), top_k=3
    )

    assert [passage.content for passage in found] == [
        "the same direction",
        "in between",
        "at a right angle",
    ]
    assert [passage.score for passage in found] == pytest.approx(
        [1.0, 0.7071, 0.0], abs=0.0001
    )
    assert found[0].source_title == "A report"


def test_a_passage_found_both_ways_beats_the_closest_one(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The keyword index is kept for the whole process; start without one.
    monkeypatch.setattr(lexical_index, "_cached", None)
    add_passages(
        db,
        {
            "Memory prices rose.": vector(1.0),
            "GB300 racks need more power.": vector(1.0, 1.0),
        },
    )

    found = search_document_chunks_hybrid(
        db=db, query="GB300", provider=OneVector(), top_k=2
    )

    assert [passage.content for passage in found] == [
        "GB300 racks need more power.",
        "Memory prices rose.",
    ]
