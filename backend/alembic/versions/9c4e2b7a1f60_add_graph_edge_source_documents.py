"""add graph edge source documents

Revision ID: 9c4e2b7a1f60
Revises: 6e5b9a3c1d2f
Create Date: 2026-08-04 00:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9c4e2b7a1f60"
down_revision: str | Sequence[str] | None = "6e5b9a3c1d2f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "company_node_exposures",
        sa.Column("source_document_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_company_exposure_source_document",
        "company_node_exposures",
        "source_documents",
        ["source_document_id"],
        ["id"],
    )
    op.add_column(
        "supply_chain_node_relations",
        sa.Column("source_document_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_node_relation_source_document",
        "supply_chain_node_relations",
        "source_documents",
        ["source_document_id"],
        ["id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_node_relation_source_document",
        "supply_chain_node_relations",
        type_="foreignkey",
    )
    op.drop_column("supply_chain_node_relations", "source_document_id")
    op.drop_constraint(
        "fk_company_exposure_source_document",
        "company_node_exposures",
        type_="foreignkey",
    )
    op.drop_column("company_node_exposures", "source_document_id")
