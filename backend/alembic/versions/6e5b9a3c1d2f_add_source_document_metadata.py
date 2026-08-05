"""add source document metadata

Revision ID: 6e5b9a3c1d2f
Revises: a81f6c2d4e90
Create Date: 2026-08-03 00:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "6e5b9a3c1d2f"
down_revision: str | Sequence[str] | None = "a81f6c2d4e90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "source_documents",
        sa.Column("source_name", sa.String(), nullable=True),
    )
    op.add_column(
        "source_documents",
        sa.Column("retrieved_at", sa.String(), nullable=True),
    )
    op.add_column(
        "source_documents",
        sa.Column(
            "language",
            sa.String(),
            server_default="unknown",
            nullable=False,
        ),
    )
    op.add_column(
        "source_documents",
        sa.Column(
            "region",
            sa.String(),
            server_default="unknown",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("source_documents", "region")
    op.drop_column("source_documents", "language")
    op.drop_column("source_documents", "retrieved_at")
    op.drop_column("source_documents", "source_name")
