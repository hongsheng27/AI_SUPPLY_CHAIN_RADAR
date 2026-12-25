from collections import Counter

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models.thesis import (
    InvestmentThesis,
    ThesisAssumption,
)
from backend.app.schemas.thesis import ThesisImpactType
from backend.app.services.theses.evidence_state import (
    current_impacts_by_assumption,
    derive_assumption_evidence_state,
)
from backend.scripts.seed_sample_thesis import THESIS_TITLE


def main() -> None:
    with SessionLocal() as db:
        thesis = db.scalar(
            select(InvestmentThesis).where(
                InvestmentThesis.title == THESIS_TITLE,
            )
        )

        if thesis is None:
            raise RuntimeError("Sample thesis not found. Run seed_sample_thesis first.")

        assumptions = list(
            db.scalars(
                select(ThesisAssumption)
                .where(ThesisAssumption.thesis_id == thesis.id)
                .order_by(ThesisAssumption.id)
            )
        )

        # The rule the thesis page uses, so the two cannot disagree.
        impacts_by_assumption = current_impacts_by_assumption(db, thesis_id=thesis.id)

        print(f"Thesis: {thesis.title}")
        print("Per-assumption evidence:")

        for assumption in assumptions:
            assumption_impacts = impacts_by_assumption.get(assumption.id, [])
            evidence_state = derive_assumption_evidence_state(assumption_impacts)

            print()
            print(f"Assumption {assumption.id}: {assumption.description}")
            print(f"Evidence state: {evidence_state.value}")

            if not assumption_impacts:
                print("Evidence: none — missing evidence")
                continue

            impact_counts = Counter(
                ThesisImpactType(impact.impact) for impact in assumption_impacts
            )

            counts_text = ", ".join(
                f"{impact_type.value}={impact_counts[impact_type]}"
                for impact_type in ThesisImpactType
                if impact_counts[impact_type] > 0
            )
            print(f"Evidence counts: {counts_text}")

            for impact in assumption_impacts:
                print(
                    f"- signal_id={impact.signal_id} "
                    f"impact={impact.impact} "
                    f"weight={impact.impact_weight} "
                    f"graph_distance={impact.graph_distance} "
                    f"confidence={impact.confidence_level}"
                )
                print(f"  reason: {impact.reason}")

        print()
        print(
            "Note: this report shows per-assumption evidence and gaps. "
            "It does not produce an overall thesis verdict."
        )


if __name__ == "__main__":
    main()
