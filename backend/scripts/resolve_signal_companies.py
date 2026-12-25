"""Give stored signals the company their name resolves to now.

    .venv/bin/python -m backend.scripts.resolve_signal_companies
    .venv/bin/python -m backend.scripts.resolve_signal_companies --apply

Extraction resolves a signal's company once, when it stores the signal. An alias
added later (R9's -KY names, for one) helps the next extraction, not the signals
already stored, which keep an empty company_id. This resolves them again through
the CompanyResolver extraction uses, with the aliases as they are now.

It only fills an empty company_id, and only on the current generation of
signals: a signal that has a company keeps it, since moving one would change what
a judgment or a page already said about it. Without --apply it reports what it
would change and writes nothing.
"""

import argparse
from collections import Counter
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.database import SessionLocal
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.services.graph.entity_resolution import CompanyResolver
from backend.app.services.signals.extraction_run_service import (
    current_extraction_run_ids,
)


@dataclass(frozen=True)
class Resolution:
    signal_id: int
    written: str
    company_id: int
    company_name: str


def find_resolutions(db: Session) -> tuple[list[Resolution], int]:
    """The current signals without a company whose name now resolves, and how
    many name a company that still resolves to none."""

    resolver = CompanyResolver(db)
    signals = db.scalars(
        select(ExtractedSignal)
        .where(
            ExtractedSignal.extraction_run_id.in_(current_extraction_run_ids()),
            ExtractedSignal.company_id.is_(None),
        )
        .order_by(ExtractedSignal.id)
    ).all()

    resolutions = []
    unresolved = 0

    for signal in signals:
        if not (signal.company and signal.company.strip()):
            continue

        company = resolver.resolve(signal.company)

        if company is None:
            unresolved += 1
            continue

        resolutions.append(
            Resolution(
                signal_id=signal.id,
                written=signal.company,
                company_id=company.id,
                company_name=company.name,
            )
        )

    return resolutions, unresolved


def apply_resolutions(db: Session, resolutions: list[Resolution]) -> None:
    for resolution in resolutions:
        signal = db.get_one(ExtractedSignal, resolution.signal_id)
        signal.company_id = resolution.company_id

    db.commit()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Resolve the company of current signals that have none."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write the company ids. Without it nothing is written.",
    )
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        # The name only: the URL carries the password.
        print(f"database: {db.get_bind().url.database}")

        resolutions, unresolved = find_resolutions(db)
        pairs = Counter(
            (resolution.written, resolution.company_name) for resolution in resolutions
        )

        for (written, company), count in sorted(pairs.items()):
            print(f"  {written} -> {company}: {count}")
        print(
            f"{len(resolutions)} signals resolve now; "
            f"{unresolved} still name a company that resolves to none"
        )

        if not args.apply:
            print("dry run: nothing written; --apply writes")
            return

        apply_resolutions(db, resolutions)
        print(f"wrote {len(resolutions)} company ids")


if __name__ == "__main__":
    main()
