"""add extraction run segmentation version

Revision ID: d1a7c358e29b
Revises: c9f2a8b41d63
Create Date: 2026-08-13 00:00:00

Which segmentation an extraction run read, and how it resolved companies.

Extraction now reads one segment at a time rather than a whole document, so a run's
output depends on how the document was divided. A count of signals is stated
against a segmentation, so the run has to record which one -- the same reason
prompt_version_id is already here.

company_mapping_mode records whether exact matching or alias resolution ran. The
earlier prompt work produced a run labelled "exact match" whose code had quietly
gained normalization, because the behaviour was hardcoded rather than recorded.

Both nullable: runs that predate segmentation read whole documents and resolved by
exact match, and null says so rather than claiming otherwise.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d1a7c358e29b"
down_revision: str | Sequence[str] | None = "c9f2a8b41d63"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "extraction_runs",
        sa.Column("segmentation_version", sa.String(), nullable=True),
    )
    op.add_column(
        "extraction_runs",
        sa.Column("company_mapping_mode", sa.String(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("extraction_runs", "company_mapping_mode")
    op.drop_column("extraction_runs", "segmentation_version")
