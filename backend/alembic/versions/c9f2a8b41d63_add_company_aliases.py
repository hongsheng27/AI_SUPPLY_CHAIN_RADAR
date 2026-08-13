"""add company aliases

Revision ID: c9f2a8b41d63
Revises: b8e5d21c47af
Create Date: 2026-08-13 00:00:00

The names the corpus uses for companies the graph names differently.

The graph holds international companies under their English names -- Micron, TSMC,
Broadcom, ASE, Delta, MediaTek -- while the corpus is Chinese and writes 美光,
台積電, 博通, 日月光, 台達電, 聯發科. Resolution was exact match on name, name_en or
ticker, so those never matched: of 222 segment subjects, 81 failed to resolve and
47 of those were this one gap.

source records where an alias came from, and it is the point of the table. An alias
harvested from model output would let one extraction mistake become permanent
ground truth -- a misspelling recorded once and then trusted forever. Every row
has to be independently checkable. For Taiwan-listed companies the ticker already
in the companies table does that checking: 2330 is 台積電, 3711 日月光投控,
2308 台達電, 2454 聯發科, 2383 台光電.

Observing which aliases are missing from model output is fine and is how these were
found. Taking the alias text from model output is not.

normalized_alias is stored rather than computed per query so the lookup is a single
indexed comparison, and unique so the same surface form cannot point at two
companies.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c9f2a8b41d63"
down_revision: str | Sequence[str] | None = "b8e5d21c47af"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "company_aliases",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "company_id",
            sa.Integer(),
            sa.ForeignKey("companies.id"),
            nullable=False,
        ),
        sa.Column("alias", sa.String(), nullable=False),
        sa.Column("normalized_alias", sa.String(), nullable=False),
        # How this row can be checked by someone who does not trust it.
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("normalized_alias", name="uq_company_aliases_normalized"),
    )


def downgrade() -> None:
    op.drop_table("company_aliases")
