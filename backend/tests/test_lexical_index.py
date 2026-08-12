"""The in-memory lexical index, and the cache that decides when it is stale."""

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.core.database import Base
from backend.app.models.company import Company
from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.source_document import SourceDocument
from backend.app.rag import lexical_index as lexical_index_module
from backend.app.rag.lexical import BM25Index
from backend.app.rag.lexical_index import (
    LexicalIndex,
    build_lexical_index,
    corpus_fingerprint,
    domain_words,
    get_lexical_index,
)


def make_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            SourceDocument.__table__,
            DocumentChunk.__table__,
            Company.__table__,
        ],
    )

    return Session(engine)


def add_document(db: Session, title: str, contents: list[str]) -> SourceDocument:
    document = SourceDocument(title=title, source_type="note", raw_text="\n".join(contents))
    db.add(document)
    db.flush()

    for index, content in enumerate(contents):
        db.add(
            DocumentChunk(
                source_document_id=document.id,
                content=content,
                indexed_text=f"{title}\n\n{content}",
                chunk_index=index,
            )
        )

    db.commit()

    return document


def test_ranking_returns_row_ids_not_positions() -> None:
    """Fusion matches a chunk by id; positions would silently address nothing."""

    with make_session() as db:
        add_document(db, "載板產業", ["EMIB-T 產線設備", "液冷散熱模組"])
        index = build_lexical_index(db)

        rows = index.rank_rows("EMIB-T", limit=5)

        assert rows == [1]
        assert index.documents_of(rows) == {1: 1}


def test_the_fingerprint_changes_when_text_is_rewritten_in_place() -> None:
    """The case a row count would miss, and the one a backfill produces.

    Rewriting indexed_text leaves the number of chunks and the highest id alone,
    so a cache keyed on those alone would keep serving an index built from the
    text that was replaced.
    """

    with make_session() as db:
        add_document(db, "載板產業", ["EMIB-T 產線設備"])
        before = corpus_fingerprint(db)

        chunk = db.get(DocumentChunk, 1)
        chunk.indexed_text = "載板產業\n\nEMIB-T 產線設備與濕製程"
        db.commit()

        after = corpus_fingerprint(db)

    assert before != after
    assert before[0] == after[0]
    assert before[1] == after[1]


def test_a_new_chunk_rebuilds_the_cached_index() -> None:
    with make_session() as db:
        add_document(db, "載板產業", ["EMIB-T 產線設備"])
        lexical_index_module._cached = None

        first = get_lexical_index(db)
        assert get_lexical_index(db) is first

        add_document(db, "光通訊", ["CW Laser 磊晶代工"])
        second = get_lexical_index(db)

        assert second is not first
        assert second.rank_rows("磊晶", limit=5) == [2]


def test_indexed_text_is_what_gets_searched() -> None:
    """The title reaches the index; a query naming only it still retrieves."""

    with make_session() as db:
        add_document(db, "光通訊產業分享會", ["CW Laser 磊晶代工"])
        index = build_lexical_index(db)

        assert index.rank_rows("光通訊產業", limit=5) == [1]


def test_a_chunk_without_indexed_text_falls_back_to_content() -> None:
    """Retrieval keeps working for rows a backfill has not reached yet."""

    with make_session() as db:
        add_document(db, "載板產業", ["EMIB-T 產線設備"])
        chunk = db.get(DocumentChunk, 1)
        chunk.indexed_text = None
        db.commit()

        index = build_lexical_index(db)

        assert index.rank_rows("EMIB-T", limit=5) == [1]


def test_a_database_without_companies_still_builds_an_index() -> None:
    """A weaker segmenter is acceptable; an unsearchable corpus is not."""

    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[SourceDocument.__table__, DocumentChunk.__table__],
    )

    with Session(engine) as db:
        add_document(db, "載板產業", ["EMIB-T 產線設備"])

        assert domain_words(db) == ()
        assert build_lexical_index(db).rank_rows("EMIB-T", limit=5) == [1]


def test_documents_of_maps_only_what_was_asked_for() -> None:
    index = LexicalIndex(
        row_ids=(10, 20, 30),
        document_ids=(1, 1, 2),
        index=BM25Index.build(["a", "b", "c"]),
        fingerprint=(0, 0, 0),
    )

    assert index.documents_of([30, 10]) == {30: 2, 10: 1}
