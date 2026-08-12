"""add evaluation case set and split

Revision ID: c3a5f81b6e42
Revises: d2f8a6c4b930
Create Date: 2026-08-12 00:00:00

Two orthogonal columns rather than one:

    case_set  which dataset a case belongs to, so a dataset can be retired
              without deleting rows that evaluation_results still references
    split     dev or test within that dataset

The Week 9.5 spike had only case_set, which left no way to hold cases back from
the numbers used to make design decisions. Its extraction figure was therefore
in-sample, while the retrieval side did split and measured a 5-6 point drop
between dev and test. See docs/learning/week-09-7.md §3.4.

Existing rows become the Week 7 legacy stub set, marked dev: their results were
already inspected, so they can never serve as held-out evidence.

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c3a5f81b6e42"
down_revision: str | Sequence[str] | None = "d2f8a6c4b930"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "evaluation_cases",
        sa.Column(
            "case_set",
            sa.String(),
            nullable=False,
            server_default="legacy",
        ),
    )
    op.add_column(
        "evaluation_cases",
        sa.Column(
            "split",
            sa.String(),
            nullable=False,
            server_default="dev",
        ),
    )
    op.create_index(
        "ix_evaluation_cases_case_set_split",
        "evaluation_cases",
        ["case_set", "split"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_evaluation_cases_case_set_split",
        table_name="evaluation_cases",
    )
    op.drop_column("evaluation_cases", "split")
    op.drop_column("evaluation_cases", "case_set")
