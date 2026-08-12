"""add document chunk indexed text

Revision ID: f4c1a97d3b28
Revises: e7b294a1f5c8
Create Date: 2026-08-12 00:00:00

Separates the text a chunk is retrieved by from the text a chunk is quoted from.

Chunk content is a raw slice of the source, so the document's title never reached
the vector space: a question phrased around a title retrieved nothing. Prefixing
the title to the embedded text was worth 6.9 points of document recall@5 on the
development split, and the shipped configuration fuses that index with BM25 over
the same text.

The title could have been prefixed to `content` directly, which is how it was
measured. It is not, for two reasons. The answer context already carries the
title as its own field, so it would appear twice; and `content` is the text
citations quote, where a synthesized prefix is text the source document does not
contain.

Nullable, because a chunk written before this column existed has no indexed text
until it is backfilled, and retrieval must keep working while that runs.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f4c1a97d3b28"
down_revision: str | Sequence[str] | None = "e7b294a1f5c8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "document_chunks",
        sa.Column("indexed_text", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("document_chunks", "indexed_text")
