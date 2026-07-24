from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.ai.providers.factory import build_llm_provider
from backend.app.core.database import SessionLocal
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.thesis import (
    InvestmentThesis,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.services.thesis_service import create_thesis_impact
from backend.scripts.seed_sample_thesis import THESIS_TITLE

ASSUMPTION_DESCRIPTION = "TSMC continues expanding advanced packaging capacity."


def get_thesis(db: Session) -> InvestmentThesis:
    thesis = db.scalar(
        select(InvestmentThesis).where(
            InvestmentThesis.title == THESIS_TITLE,
        )
    )

    if thesis is None:
        raise RuntimeError("Sample thesis not found. Run seed_sample_thesis first.")

    return thesis


def get_assumption(
    db: Session,
    thesis: InvestmentThesis,
) -> ThesisAssumption:
    assumption = db.scalar(
        select(ThesisAssumption).where(
            ThesisAssumption.thesis_id == thesis.id,
            ThesisAssumption.description == ASSUMPTION_DESCRIPTION,
        )
    )

    if assumption is None:
        raise RuntimeError("Sample thesis assumption not found.")

    return assumption


def get_signal(db: Session) -> ExtractedSignal:
    signal = db.scalar(
        select(ExtractedSignal)
        .where(
            ExtractedSignal.company == "TSMC",
            ExtractedSignal.supply_chain_node == "CoWoS / Advanced Packaging",
            ExtractedSignal.signal_type == "capacity_expansion",
        )
        .order_by(ExtractedSignal.id)
        .limit(1)
    )

    if signal is None:
        raise RuntimeError("Sample extracted signal not found.")

    return signal


def main() -> None:
    provider = build_llm_provider()

    with SessionLocal.begin() as db:
        thesis = get_thesis(db)
        assumption = get_assumption(db, thesis)
        signal = get_signal(db)

        existing_impact = db.scalar(
            select(ThesisImpact).where(
                ThesisImpact.thesis_id == thesis.id,
                ThesisImpact.assumption_id == assumption.id,
                ThesisImpact.signal_id == signal.id,
            )
        )

        if existing_impact is not None:
            print(f"Skipped existing ThesisImpact id={existing_impact.id}")
            return

        thesis_impact = create_thesis_impact(
            db=db,
            thesis=thesis,
            assumption=assumption,
            signal=signal,
            provider=provider,
        )

        print(
            f"Created ThesisImpact id={thesis_impact.id} "
            f"impact={thesis_impact.impact} "
            f"weight={thesis_impact.impact_weight} "
            f"graph_distance={thesis_impact.graph_distance}"
        )


if __name__ == "__main__":
    main()
