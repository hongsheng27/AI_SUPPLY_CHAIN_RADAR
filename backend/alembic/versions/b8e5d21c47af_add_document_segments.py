"""add document segments

Revision ID: b8e5d21c47af
Revises: f4c1a97d3b28
Create Date: 2026-08-13 00:00:00

The units extraction reads, and who each one is about.

Extraction sent whole documents, which loses signals: probing one document block
by block found three times as many distinct signals as the single call did. But a
block on its own often loses its subject, because a section heading naming a
company is a separate block from the body describing that company's business --
feeding the body alone attributed 0 of 6 signals correctly, and for the next
company 1 of 7, twice to the wrong company.

Boundaries are decided by a model reading the whole document, not by a text rule.
A rule matching headings like "10. 全新（2455）" was written and rejected: it works
on the transcripts and nothing else, it fails silently when a new source has a
different layout, and it mis-attributed a company absent from the company table.

What is stored is boundaries, never text. raw_text stays the only copy of the
corpus, because grounding checks that cited evidence is a verbatim substring of
it -- a stored paraphrase would quietly redefine what "verbatim" means. anchor is
asserted against raw_text on read, the same guard the golden cases use, so an
edit to the corpus fails loudly instead of shifting what is measured.

segmentation_version exists for the reason PromptVersion does: golden cases are
labelled against particular segments and extraction runs read them, so a figure
is stated against a segmentation. Re-segmenting opens a new version and leaves the
old rows, rather than moving the ground under a number already reported.

subject and subject_company_id are separate columns. The model returns the company
as the document writes it, which may be a name the graph does not hold -- 環宇-KY
is one -- and dropping the string because it failed to resolve would discard the
only subject there is.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b8e5d21c47af"
down_revision: str | Sequence[str] | None = "f4c1a97d3b28"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "document_segments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("segmentation_version", sa.String(), nullable=False),
        sa.Column(
            "source_document_id",
            sa.Integer(),
            sa.ForeignKey("source_documents.id"),
            nullable=False,
        ),
        sa.Column("segment_index", sa.Integer(), nullable=False),
        sa.Column("anchor", sa.Text(), nullable=False),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.Column("subject", sa.String(), nullable=True),
        sa.Column(
            "subject_company_id",
            sa.Integer(),
            sa.ForeignKey("companies.id"),
            nullable=True,
        ),
        sa.Column(
            "prompt_version_id",
            sa.Integer(),
            sa.ForeignKey("prompt_versions.id"),
            nullable=True,
        ),
        sa.Column("model_name", sa.String(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "segmentation_version",
            "source_document_id",
            "segment_index",
            name="uq_document_segments_identity",
        ),
    )
    op.create_index(
        "ix_document_segments_version_document",
        "document_segments",
        ["segmentation_version", "source_document_id"],
    )
    # Signals gain the segment they came from. Until now a signal pointed at a
    # document, so a citation sent the reader to a 17,000-character report.
    op.add_column(
        "extracted_signals",
        sa.Column(
            "segment_id",
            sa.Integer(),
            sa.ForeignKey("document_segments.id"),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("extracted_signals", "segment_id")
    op.drop_index("ix_document_segments_version_document", table_name="document_segments")
    op.drop_table("document_segments")
