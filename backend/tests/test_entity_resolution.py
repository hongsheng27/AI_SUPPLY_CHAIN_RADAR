"""Resolving the text a model wrote onto the company the graph holds.

The corpus is Chinese and the graph names international companies in English, so
exact matching left 81 of 222 segment subjects unresolved -- 47 of them this one
gap. What matters as much as resolving more is refusing to resolve wrongly: an
unresolved signal is visibly unattributed, a misattributed one reads as fact.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.core.database import Base
from backend.app.models.company import Company
from backend.app.models.company_alias import CompanyAlias
from backend.app.services.graph.entity_resolution import (
    CompanyResolver,
    candidate_forms,
    normalize_company_text,
)


def make_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[Company.__table__, CompanyAlias.__table__],
    )
    db = Session(engine)
    db.add_all(
        [
            Company(name="Micron", name_en="Micron Technology, Inc.", ticker="MU"),
            Company(name="Broadcom", name_en="Broadcom Inc.", ticker="AVGO"),
            Company(name="全新", name_en="VPEC", ticker="2455"),
            Company(name="欣興", name_en="Unimicron", ticker="3037"),
        ]
    )
    db.flush()
    db.add(
        CompanyAlias(
            company_id=1,
            alias="美光",
            normalized_alias=normalize_company_text("美光"),
            source="listed_name",
            note="fixture",
        )
    )
    db.commit()

    return db


def test_a_name_the_graph_holds_resolves() -> None:
    with make_session() as db:
        assert CompanyResolver(db).resolve("Micron").name == "Micron"


def test_a_chinese_alias_resolves_to_the_english_row() -> None:
    """The gap that accounted for 47 unresolved subjects."""

    with make_session() as db:
        assert CompanyResolver(db).resolve("美光").name == "Micron"


def test_a_ticker_in_brackets_resolves() -> None:
    """The corpus writes 博通(AVGO); the graph holds Broadcom with ticker AVGO."""

    with make_session() as db:
        assert CompanyResolver(db).resolve("博通(AVGO)").name == "Broadcom"


def test_brackets_are_stripped_before_matching() -> None:
    with make_session() as db:
        assert CompanyResolver(db).resolve("全新（2455）").name == "全新"


def test_spacing_and_case_do_not_matter() -> None:
    """Whitespace is removed rather than collapsed, deliberately.

    The corpus mixes full-width and half-width spacing inside one name, so 台 積 電
    has to reach 台積電. The cost is that "M U" also reaches ticker MU, which is
    accepted: no document writes a ticker that way, and the alternative loses the
    spacing case that does occur.
    """

    with make_session() as db:
        resolver = CompanyResolver(db)

        assert resolver.resolve(" micron ").name == "Micron"
        assert resolver.resolve("MICRON").name == "Micron"
        assert resolver.resolve("M U").name == "Micron"


def test_several_companies_in_one_field_resolve_to_none() -> None:
    """Picking one arbitrarily would attribute a signal to the wrong company.

    Three subjects in the corpus look like this. Leaving them unresolved keeps them
    visibly unattributed instead of silently wrong.
    """

    with make_session() as db:
        resolver = CompanyResolver(db)

        assert resolver.resolve("欣興、景碩、南電") is None
        assert resolver.resolve("Broadcom與Toppan") is None


def test_a_substring_of_a_name_does_not_resolve() -> None:
    """A heading rule that matched substrings labelled 環宇's business as 全新's."""

    with make_session() as db:
        assert CompanyResolver(db).resolve("新") is None
        assert CompanyResolver(db).resolve("Micro") is None


def test_a_company_the_graph_lacks_resolves_to_none() -> None:
    with make_session() as db:
        assert CompanyResolver(db).resolve("環宇-KY") is None


def test_bracketed_prose_is_not_treated_as_a_ticker() -> None:
    assert candidate_forms("台達電（電源）") == [
        normalize_company_text("台達電（電源）"),
        normalize_company_text("台達電"),
    ]
