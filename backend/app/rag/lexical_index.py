"""The corpus as a lexical index, and the cache that keeps one in a process.

Held in memory rather than in Postgres. The four reasons to move a lexical index
into a search engine or an extension -- incremental update, persistence, sharing
across processes, and a corpus too large for RAM -- none of them bind at this
size: building the whole index costs about half a second and a query costs a
tenth of a millisecond. What moving it would cost is real, though: Postgres'
own text search ranks by ts_rank rather than BM25 and its CJK parsers are not in
the pgvector image, so the shipped ranking would stop being the ranking that was
measured.

The index is derived, never authoritative. document_chunks is the only copy of
the corpus; this is thrown away on restart and rebuilt.
"""

from dataclasses import dataclass
from functools import lru_cache

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.models.company import Company
from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.document_chunk_variant import DocumentChunkVariant
from backend.app.rag.lexical import BM25Index, register_domain_words

# jieba over the company table, which is the configuration the ablation measured.
DEFAULT_TOKENIZER = "jieba"


@dataclass(frozen=True)
class LexicalIndex:
    """BM25 over the corpus, addressing chunks by the row id dense search uses.

    Fusion recognises a chunk both retrievers returned only by its id matching, so
    the two sides have to agree on what a chunk is called.
    """

    row_ids: tuple[int, ...]
    document_ids: tuple[int, ...]
    index: BM25Index
    fingerprint: tuple[int, int, int]

    def rank_rows(self, query: str, limit: int) -> list[int]:
        return [self.row_ids[position] for position in self.index.rank(query)[:limit]]

    def documents_of(self, row_ids: list[int]) -> dict[int, int]:
        by_row = dict(zip(self.row_ids, self.document_ids))

        return {row_id: by_row[row_id] for row_id in row_ids}


def corpus_fingerprint(db: Session) -> tuple[int, int, int]:
    """A signature that changes whenever the indexed text would.

    Row count and highest id catch insertion and deletion; total text length
    catches a rewrite in place, which is what a backfill does and what a count
    alone would miss. Not collision-proof, and it does not need to be -- it costs
    one aggregate next to a request that already makes an embedding call and a
    model call.
    """

    count, newest, length = db.execute(
        select(
            func.count(DocumentChunk.id),
            func.coalesce(func.max(DocumentChunk.id), 0),
            func.coalesce(
                func.sum(func.length(func.coalesce(DocumentChunk.indexed_text, DocumentChunk.content))),
                0,
            ),
        )
    ).one()

    return int(count), int(newest), int(length)


@lru_cache(maxsize=1)
def _register_company_names(names: tuple[str, ...]) -> int:
    """Once per process. Curated rows only, never model output."""

    return register_domain_words(names)


def domain_words(db: Session) -> tuple[str, ...]:
    """Company names for the segmenter, or none if they are unavailable.

    The dictionary keeps the segmenter from splitting a name it does not know --
    奇鋐 becomes 奇/鋐 without it. That is a weaker index, not a broken one, so a
    database without the table yet, or with it empty, must still be searchable.
    Any real connection problem surfaces on the next query regardless.
    """

    try:
        return tuple(db.scalars(select(Company.name)).all())
    except SQLAlchemyError:
        db.rollback()

        return ()


def build_lexical_index(
    db: Session,
    *,
    variant_name: str | None = None,
    tokenizer: str = DEFAULT_TOKENIZER,
    fingerprint: tuple[int, int, int] | None = None,
) -> LexicalIndex:
    if tokenizer.startswith("jieba"):
        _register_company_names(domain_words(db))

    if variant_name is None:
        rows = db.execute(
            select(
                DocumentChunk.id,
                DocumentChunk.source_document_id,
                # Falls back while a backfill is still running, so the index is
                # one generation behind for some rows rather than missing them.
                func.coalesce(DocumentChunk.indexed_text, DocumentChunk.content),
            ).order_by(DocumentChunk.id)
        ).all()
    else:
        rows = db.execute(
            select(
                DocumentChunkVariant.id,
                DocumentChunkVariant.source_document_id,
                DocumentChunkVariant.content,
            )
            .where(DocumentChunkVariant.variant_name == variant_name)
            .order_by(DocumentChunkVariant.id)
        ).all()

    return LexicalIndex(
        row_ids=tuple(row[0] for row in rows),
        document_ids=tuple(row[1] for row in rows),
        index=BM25Index.build([row[2] for row in rows], mode=tokenizer),
        fingerprint=fingerprint if fingerprint is not None else (0, 0, 0),
    )


_cached: LexicalIndex | None = None


def get_lexical_index(db: Session) -> LexicalIndex:
    """The process-wide index, rebuilt when the corpus has changed.

    Checking a fingerprint per request rather than clearing the cache from
    wherever indexing happens: the check is also correct with several worker
    processes, and it does not depend on every future write path remembering to
    invalidate.
    """

    global _cached

    fingerprint = corpus_fingerprint(db)

    if _cached is None or _cached.fingerprint != fingerprint:
        _cached = build_lexical_index(db, fingerprint=fingerprint)

    return _cached
