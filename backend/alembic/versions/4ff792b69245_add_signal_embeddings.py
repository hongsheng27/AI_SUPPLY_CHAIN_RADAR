"""add signal embeddings

Revision ID: 4ff792b69245
Revises: 1855f5b9769a
Create Date: 2026-12-22 00:00:00

Signal summary vectors, stored so opening a mapping run reads them instead of
embedding every summary again (week-10.md §2.5). Opening run 1 took 505 s,
nearly all of it Voyage embedding 1,052 summaries within the free tier's
limits. A new table only: no existing table changes.

One row per signal and model, since vectors from two models do not compare.
The vector column has no fixed dimension: the model column says which space a
row is in, and the semantic channel scores in Python, so no index needs one.
summary_sha256 records which summary a vector was made from; a summary edited
since no longer matches and is embedded again. Deleting a signal deletes its
vectors.

The time default uses now() through SQLAlchemy, as 1855f5b9769a does, so the
SQLite tests can run this migration and check it against the model.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision: str = "4ff792b69245"
down_revision: str | Sequence[str] | None = "1855f5b9769a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "signal_embeddings",
        sa.Column(
            "signal_id",
            sa.Integer(),
            sa.ForeignKey("extracted_signals.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("model", sa.String(), primary_key=True),
        sa.Column("summary_sha256", sa.String(), nullable=False),
        sa.Column("embedding", Vector(), nullable=False),
        sa.Column(
            "embedded_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("signal_embeddings")
