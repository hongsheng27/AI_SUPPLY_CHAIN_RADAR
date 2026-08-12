from datetime import datetime

from sqlalchemy import JSON, ForeignKey, Text, func, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class EvaluationCase(Base):
    __tablename__ = "evaluation_cases"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Which dataset this case belongs to, so a dataset can be retired without
    # deleting rows that EvaluationResult still references.
    case_set: Mapped[str] = mapped_column(
        default="legacy",
        server_default="legacy",
    )
    # dev cases drive design decisions; test cases are held back and measured
    # once, so the reported number is not in-sample.
    split: Mapped[str] = mapped_column(default="dev", server_default="dev")
    source_document_id: Mapped[int | None] = mapped_column(
        ForeignKey("source_documents.id"),
        nullable=True,
    )
    input_text: Mapped[str] = mapped_column(Text)

    expected_company_id: Mapped[int | None] = mapped_column(
        ForeignKey("companies.id"),
        nullable=True,
    )
    expected_node_id: Mapped[int | None] = mapped_column(
        ForeignKey("supply_chain_nodes.id"),
        nullable=True,
    )
    expected_signal_type: Mapped[str | None] = mapped_column(nullable=True)
    expected_sentiment: Mapped[str | None] = mapped_column(nullable=True)
    expected_evidence_level: Mapped[str | None] = mapped_column(nullable=True)
    expected_evidence_directness: Mapped[str | None] = mapped_column(nullable=True)
    expected_salience: Mapped[str | None] = mapped_column(nullable=True)

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        onupdate=func.now(),
    )


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    prompt_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("prompt_versions.id"),
        nullable=True,
    )
    model_provider: Mapped[str]
    model_name: Mapped[str]
    total_cases: Mapped[int] = mapped_column(default=0, server_default="0")
    passed_cases: Mapped[int] = mapped_column(default=0, server_default="0")
    failed_cases: Mapped[int] = mapped_column(default=0, server_default="0")
    partial_cases: Mapped[int] = mapped_column(default=0, server_default="0")
    metrics: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        onupdate=func.now(),
    )


class EvaluationResult(Base):
    __tablename__ = "evaluation_results"
    __table_args__ = (
        UniqueConstraint(
            "evaluation_case_id",
            "evaluation_run_id",
            name="uq_evaluation_results_case_run",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    evaluation_case_id: Mapped[int] = mapped_column(ForeignKey("evaluation_cases.id"))
    evaluation_run_id: Mapped[int] = mapped_column(ForeignKey("evaluation_runs.id"))

    actual_company_id: Mapped[int | None] = mapped_column(
        ForeignKey("companies.id"),
        nullable=True,
    )
    actual_node_id: Mapped[int | None] = mapped_column(
        ForeignKey("supply_chain_nodes.id"),
        nullable=True,
    )
    actual_signal_type: Mapped[str | None] = mapped_column(nullable=True)
    actual_sentiment: Mapped[str | None] = mapped_column(nullable=True)
    actual_evidence_level: Mapped[str | None] = mapped_column(nullable=True)
    actual_evidence_directness: Mapped[str | None] = mapped_column(nullable=True)
    actual_salience: Mapped[str | None] = mapped_column(nullable=True)

    result: Mapped[str] = mapped_column(
        default="not_evaluated",
        server_default="not_evaluated",
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
