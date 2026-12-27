"""Re-resolving stored signals after an alias is added (R9).

Runs on an in-memory database; the script's session is swapped for one on it.
"""

from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base
from backend.app.models import CompanyAlias, ExtractedSignal
from backend.app.services.graph.entity_resolution import normalize_company_text
from backend.scripts import resolve_signal_companies
from backend.scripts.resolve_signal_companies import (
    apply_resolutions,
    find_resolutions,
)
from backend.tests.test_candidate_generation import (
    TABLES,
    add_company,
    add_document,
    add_run,
    add_signal,
)


@pytest.fixture
def engine() -> Generator[Engine, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine, tables=TABLES)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


def named_signal(db: Session, run_id: int, written: str | None, **ids: int) -> int:
    signal_id = add_signal(db, run_id=run_id, **ids)
    db.get_one(ExtractedSignal, signal_id).company = written
    return signal_id


@pytest.fixture
def seeded(db: Session) -> dict[str, int]:
    # Created first, so no company shares an id with the signal it resolves.
    other = add_company(db, "Unimicron").id
    zhen_ding = add_company(db, "臻鼎-KY", name_en="Zhen Ding Technology").id
    # Normalized as the seed does it; the shared helper only case-folds.
    db.add(
        CompanyAlias(
            company_id=zhen_ding,
            alias="Zhen Ding Technology-KY",
            normalized_alias=normalize_company_text("Zhen Ding Technology-KY"),
            source="listed_name",
        )
    )
    document = add_document(db)
    old_run = add_run(db, document_id=document)
    run = add_run(db, document_id=document)

    ids = {
        "zhen_ding": zhen_ding,
        "other": other,
        "resolves": named_signal(db, run, "Zhen Ding Technology-KY"),
        "unknown": named_signal(db, run, "Global Communication Semiconductors-KY"),
        "blank": named_signal(db, run, "  "),
        "no_name": named_signal(db, run, None),
        # Already attributed: kept, even though its name resolves elsewhere.
        "kept": named_signal(db, run, "Zhen Ding Technology-KY", company_id=other),
        # A replaced generation: not touched.
        "old": named_signal(db, old_run, "Zhen Ding Technology-KY"),
    }
    db.commit()

    return ids


def company_of(db: Session, signal_id: int) -> int | None:
    db.expire_all()
    return db.get_one(ExtractedSignal, signal_id).company_id


def test_only_current_signals_without_a_company_are_resolved(
    db: Session, seeded: dict[str, int]
) -> None:
    resolutions, unresolved = find_resolutions(db)

    assert [(r.signal_id, r.company_id) for r in resolutions] == [
        (seeded["resolves"], seeded["zhen_ding"])
    ]
    assert resolutions[0].written == "Zhen Ding Technology-KY"
    assert resolutions[0].company_name == "臻鼎-KY"
    # The unknown name; a blank or missing name names no company.
    assert unresolved == 1


def test_applying_writes_the_company_and_nothing_else(
    db: Session, seeded: dict[str, int]
) -> None:
    resolutions, _ = find_resolutions(db)
    apply_resolutions(db, resolutions)

    assert company_of(db, seeded["resolves"]) == seeded["zhen_ding"]
    assert company_of(db, seeded["kept"]) == seeded["other"]
    for name in ("unknown", "blank", "no_name", "old"):
        assert company_of(db, seeded[name]) is None

    # Run again, there is nothing left to do.
    assert find_resolutions(db) == ([], 1)


def test_the_script_writes_only_with_apply(
    engine: Engine,
    db: Session,
    seeded: dict[str, int],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(
        resolve_signal_companies, "SessionLocal", sessionmaker(bind=engine)
    )

    resolve_signal_companies.main([])
    out = capsys.readouterr().out

    assert "Zhen Ding Technology-KY -> 臻鼎-KY: 1" in out
    assert "1 signals resolve now; 1 still name a company" in out
    assert "dry run" in out
    assert company_of(db, seeded["resolves"]) is None

    resolve_signal_companies.main(["--apply"])

    assert "wrote 1 company ids" in capsys.readouterr().out
    assert company_of(db, seeded["resolves"]) == seeded["zhen_ding"]
