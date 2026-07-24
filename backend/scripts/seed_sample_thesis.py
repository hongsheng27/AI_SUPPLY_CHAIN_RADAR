from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.database import SessionLocal
from backend.app.models.supply_chain_node import SupplyChainNode
from backend.app.models.thesis import InvestmentThesis, ThesisAssumption
from backend.app.schemas.thesis import (
    InvestmentThesisCreate,
    ThesisAssumptionCreate,
)

THESIS_TITLE = (
    "Sustained AI chip demand will require continued TSMC "
    "advanced packaging capacity expansion."
)

THESIS_RAW_NARRATIVE = (
    "AI accelerator demand is rising, so TSMC may need to keep "
    "expanding CoWoS capacity."
)

THESIS_DESCRIPTION = (
    "Track whether AI demand signals, advanced packaging constraints, "
    "and TSMC capacity disclosures support the need for continued "
    "advanced packaging expansion."
)


ASSUMPTIONS = [
    {
        "description": "AI chip demand remains strong.",
        "node_name": "AI Chip Demand",
        "importance": "high",
    },
    {
        "description": (
            "Advanced packaging capacity remains a constraint for AI accelerators."
        ),
        "node_name": "CoWoS / Advanced Packaging",
        "importance": "high",
    },
    {
        "description": ("TSMC continues expanding advanced packaging capacity."),
        "node_name": "CoWoS / Advanced Packaging",
        "importance": "high",
    },
    {
        "description": (
            "Planned capacity additions become available on the disclosed schedule."
        ),
        "node_name": "CoWoS / Advanced Packaging",
        "importance": "medium",
    },
]


def get_node(db: Session, node_name: str) -> SupplyChainNode:
    node = db.scalar(
        select(SupplyChainNode).where(
            SupplyChainNode.name == node_name,
        )
    )

    if node is None:
        raise RuntimeError(
            f"Supply-chain node not found: {node_name}. "
            "Run seed_supply_chain_graph first."
        )

    return node


def main() -> None:
    with SessionLocal.begin() as db:
        related_node = get_node(
            db,
            "CoWoS / Advanced Packaging",
        )

        thesis = db.scalar(
            select(InvestmentThesis).where(
                InvestmentThesis.title == THESIS_TITLE,
            )
        )

        if thesis is None:
            thesis_input = InvestmentThesisCreate(
                title=THESIS_TITLE,
                description=THESIS_DESCRIPTION,
                related_node_id=related_node.id,
                raw_narrative=THESIS_RAW_NARRATIVE,
            )

            thesis = InvestmentThesis(
                **thesis_input.model_dump(mode="json"),
            )
            db.add(thesis)
            db.flush()

            print(f"Created InvestmentThesis id={thesis.id}")
        else:
            print(f"Using existing InvestmentThesis id={thesis.id}")

        for assumption_data in ASSUMPTIONS:
            existing_assumption = db.scalar(
                select(ThesisAssumption).where(
                    ThesisAssumption.thesis_id == thesis.id,
                    ThesisAssumption.description == assumption_data["description"],
                )
            )

            if existing_assumption is not None:
                print(f"Skipped existing ThesisAssumption id={existing_assumption.id}")
                continue

            assumption_node = get_node(
                db,
                assumption_data["node_name"],
            )

            assumption_input = ThesisAssumptionCreate(
                thesis_id=thesis.id,
                description=assumption_data["description"],
                related_node_id=assumption_node.id,
                importance=assumption_data["importance"],
            )

            assumption = ThesisAssumption(
                **assumption_input.model_dump(mode="json"),
            )
            db.add(assumption)
            db.flush()

            print(
                "Created ThesisAssumption "
                f"id={assumption.id} "
                f"importance={assumption.importance}"
            )


if __name__ == "__main__":
    main()
