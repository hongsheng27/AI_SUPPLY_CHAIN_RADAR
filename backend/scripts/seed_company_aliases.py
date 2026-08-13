"""Seed the Chinese names the corpus uses for companies the graph names in English.

    .venv/bin/python -m backend.scripts.seed_company_aliases --dry-run
    .venv/bin/python -m backend.scripts.seed_company_aliases

Every alias here is checkable without trusting any model. For the Taiwan-listed
companies the ticker already in the companies table does the checking: 2330 is
台積電, 3711 日月光投控, 2308 台達電, 2454 聯發科, 2383 台光電. Micron is US-listed,
so its row cites the Chinese name it trades under instead.

The distinction that matters: model output was used to find out which aliases were
missing, and not to supply them. An alias taken from what a model wrote would turn
one extraction mistake into permanent ground truth -- a misspelling recorded once
and trusted thereafter -- and nothing downstream would ever question it.

Idempotent, and refuses to move an alias that already points somewhere else rather
than silently repointing it.
"""

import argparse
from dataclasses import dataclass

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models.company import Company
from backend.app.models.company_alias import CompanyAlias
from backend.app.services.entity_resolution import normalize_company_text


@dataclass(frozen=True)
class Alias:
    alias: str
    company: str
    source: str
    note: str


ALIASES = (
    Alias(
        alias="台積電",
        company="TSMC",
        source="ticker_verified",
        note="companies.ticker for TSMC is 2330, which is 台積電 on the Taiwan exchange.",
    ),
    Alias(
        alias="日月光",
        company="ASE",
        source="ticker_verified",
        note="ticker 3711 is 日月光投控; the corpus shortens it to 日月光.",
    ),
    Alias(
        alias="台達電",
        company="Delta",
        source="ticker_verified",
        note="ticker 2308 is 台達電子.",
    ),
    Alias(
        alias="台達",
        company="Delta",
        source="ticker_verified",
        note="ticker 2308 is 台達電子; the corpus also shortens it to 台達.",
    ),
    Alias(
        alias="聯發科",
        company="MediaTek",
        source="ticker_verified",
        note="ticker 2454 is 聯發科技.",
    ),
    Alias(
        alias="MTK",
        company="MediaTek",
        source="ticker_verified",
        note="ticker 2454 is 聯發科技; MTK is the abbreviation the corpus uses.",
    ),
    Alias(
        alias="台光電",
        company="Elite Material",
        source="ticker_verified",
        note="ticker 2383 is 台光電子材料.",
    ),
    Alias(
        alias="美光",
        company="Micron",
        source="listed_name",
        note=(
            "US-listed, so no Taiwan ticker to check against. 美光 is the name "
            "Micron Technology trades and reports under in Chinese."
        ),
    ),
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed company aliases.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    with SessionLocal() as db:
        companies = {
            company.name: company for company in db.scalars(select(Company)).all()
        }
        existing = {
            alias.normalized_alias: alias
            for alias in db.scalars(select(CompanyAlias)).all()
        }

        created = 0
        skipped = 0

        for entry in ALIASES:
            company = companies.get(entry.company)

            if company is None:
                raise SystemExit(
                    f"Company {entry.company!r} is not in the graph, so the alias "
                    f"{entry.alias!r} has nothing to point at."
                )

            normalized = normalize_company_text(entry.alias)
            current = existing.get(normalized)

            if current is not None:
                if current.company_id != company.id:
                    raise SystemExit(
                        f"Alias {entry.alias!r} already points at company "
                        f"{current.company_id}, not {company.id}. Repointing an "
                        "alias silently would change what past signals resolved to."
                    )

                skipped += 1
                continue

            print(f"  {entry.alias} -> {entry.company}  [{entry.source}]")

            if not args.dry_run:
                db.add(
                    CompanyAlias(
                        company_id=company.id,
                        alias=entry.alias,
                        normalized_alias=normalized,
                        source=entry.source,
                        note=entry.note,
                    )
                )

            created += 1

        if args.dry_run:
            db.rollback()
            print(f"\ndry run: would create {created}, skip {skipped}")
            return

        db.commit()
        print(f"\ncreated {created}, skipped {skipped}")


if __name__ == "__main__":
    main()
