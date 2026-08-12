"""add document chunk variants

Revision ID: e7b294a1f5c8
Revises: c3a5f81b6e42
Create Date: 2026-08-12 00:00:00

Alternative indexes of the same corpus, so a retrieval change can be measured
without overwriting the embeddings the current baseline was measured against.

Variants reference source_documents rather than document_chunks: a variant is
free to re-chunk, so its rows do not correspond one-to-one with production
chunks. Prefixing the title leaves 156 chunks; removing a leading paragraph
before chunking leaves 154.

Keeping variants in Postgres rather than in files means every configuration is
searched by the same pgvector SQL the product uses, so the harness measures the
shipped retriever instead of a reimplementation of it.

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision: str = "e7b294a1f5c8"
down_revision: str | Sequence[str] | None = "c3a5f81b6e42"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "document_chunk_variants",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("variant_name", sa.String(), nullable=False),
        sa.Column(
            "source_document_id",
            sa.Integer(),
            sa.ForeignKey("source_documents.id"),
            nullable=False,
        ),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        # BM25 reads the text, dense reads the vector, so a variant carries both.
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(dim=1024), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.UniqueConstraint(
            "variant_name",
            "source_document_id",
            "chunk_index",
            name="uq_document_chunk_variants_identity",
        ),
    )
    op.create_index(
        "ix_document_chunk_variants_variant_name",
        "document_chunk_variants",
        ["variant_name"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_document_chunk_variants_variant_name",
        table_name="document_chunk_variants",
    )
    op.drop_table("document_chunk_variants")
