"""The aliases R9 adds, resolved through the real resolver.

The names are what the English extraction wrote and the companies table holds in
ai_radar_en: two -KY issuers that resolved to nothing, and SEMCO, which resolved
to the Samsung inside its name. Runs on an in-memory database.
"""

from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.core.database import Base
from backend.app.models import Company, CompanyAlias
from backend.app.services.graph.entity_resolution import (
    CompanyResolver,
    detect_companies_in_text,
    normalize_company_text,
)
from backend.scripts.seed_company_aliases import ALIASES

COMPANIES = (
    ("臻鼎-KY", "Zhen Ding Technology"),
    ("貿聯-KY", "BizLink Holding Inc."),
    ("Samsung", "Samsung Electronics Co., Ltd."),
    ("SEMCO", "Samsung Electro-Mechanics Co., Ltd."),
)


@pytest.fixture
def resolver() -> Generator[CompanyResolver, None, None]:
    """The four companies, with every alias the seed gives them."""

    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[Company.__table__, CompanyAlias.__table__],
    )

    with Session(engine) as db:
        companies = {
            name: Company(name=name, name_en=name_en) for name, name_en in COMPANIES
        }
        db.add_all(companies.values())
        db.flush()

        for entry in ALIASES:
            if entry.company in companies:
                db.add(
                    CompanyAlias(
                        company_id=companies[entry.company].id,
                        alias=entry.alias,
                        normalized_alias=normalize_company_text(entry.alias),
                        source=entry.source,
                        note=entry.note,
                    )
                )
        db.flush()

        yield CompanyResolver(db)

    engine.dispose()


@pytest.mark.parametrize(
    ("written", "company"),
    [
        ("Zhen Ding Technology-KY", "臻鼎-KY"),
        ("BizLink-KY", "貿聯-KY"),
        ("Samsung Electro-Mechanics", "SEMCO"),
        # What resolved before still does.
        ("Zhen Ding Technology", "臻鼎-KY"),
        ("Samsung", "Samsung"),
    ],
)
def test_a_name_the_extraction_wrote_resolves_to_its_company(
    resolver: CompanyResolver, written: str, company: str
) -> None:
    found = resolver.resolve(written)

    assert found is not None
    assert found.name == company


def test_a_sentence_naming_semco_finds_semco_not_samsung(
    resolver: CompanyResolver,
) -> None:
    found = detect_companies_in_text(
        resolver, "Samsung Electro-Mechanics wins more ABF substrate orders."
    )

    assert [company.name for company in found] == ["SEMCO"]
