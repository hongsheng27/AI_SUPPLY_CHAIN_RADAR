"""add pipeline runs

Revision ID: 1855f5b9769a
Revises: d1a7c358e29b
Create Date: 2026-12-14 00:00:00

The PipelineRun table the data model defines in §8.2, used in week 10 as the
ledger of a batch evidence mapping (week-10.md §2.9). A new table only: no
existing table changes.

Integer keys like every other table, where the data model says uuid. The
column is named metadata, as in the data model; the model maps it to
run_metadata. The time defaults use now() through SQLAlchemy rather than raw
SQL, so the same migration also runs in the SQLite tests that check it against
the model.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "1855f5b9769a"
down_revision: str | Sequence[str] | None = "d1a7c358e29b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "pipeline_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("run_type", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("pipeline_runs")
