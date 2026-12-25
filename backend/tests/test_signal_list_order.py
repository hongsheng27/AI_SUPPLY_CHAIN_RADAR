"""Signal lists put a signal with neither a company nor a node last (R9).

Both lists that read signals across a corpus or a document: the shared helper
behind the dashboard and the weekly report, and a source's detail page. Runs on
an in-memory database.
"""

from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.core.database import Base
from backend.app.models import (
    DocumentChunk,
    DocumentSegment,
    PromptVersion,
    SourceDocument,
)
from backend.app.services.common.read_service_helpers import list_traceable_signals
from backend.app.services.documents.source_document_service import get_source_detail
from backend.tests.test_candidate_generation import (
    TABLES,
    add_company,
    add_document,
    add_node,
    add_run,
    add_signal,
)


@pytest.fixture
def db() -> Generator[Session, None, None]:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            *TABLES,
            DocumentChunk.__table__,
            DocumentSegment.__table__,
            PromptVersion.__table__,
        ],
    )

    with Session(engine) as session:
        yield session

    engine.dispose()


@pytest.fixture
def signal_ids(db: Session) -> dict[str, int]:
    """Five signals in one document, in id order: unattributed ones among the
    rest, so newest-first alone would mix them in."""

    document = add_document(db)
    # The helper's "note" is not a source type the detail page accepts.
    db.get_one(SourceDocument, document).source_type = "manual_note"
    run = add_run(db, document_id=document)
    node = add_node(db, "HBM")
    company = add_company(db, "Micron").id

    ids = {
        "node": add_signal(db, run_id=run, document_id=document, node_id=node),
        "bare_old": add_signal(db, run_id=run, document_id=document),
        "company": add_signal(db, run_id=run, document_id=document, company_id=company),
        "both": add_signal(
            db, run_id=run, document_id=document, node_id=node, company_id=company
        ),
        "bare_new": add_signal(db, run_id=run, document_id=document),
    }
    db.commit()

    return ids


EXPECTED = ["both", "company", "node", "bare_new", "bare_old"]


def test_the_shared_list_puts_unattributed_signals_last(
    db: Session, signal_ids: dict[str, int]
) -> None:
    listed = [signal.id for signal in list_traceable_signals(db)]

    assert listed == [signal_ids[name] for name in EXPECTED]


def test_a_short_list_spends_its_places_on_attributed_signals(
    db: Session, signal_ids: dict[str, int]
) -> None:
    listed = [signal.id for signal in list_traceable_signals(db, limit=3)]

    assert listed == [signal_ids[name] for name in EXPECTED[:3]]


def test_a_source_page_puts_unattributed_signals_last(
    db: Session, signal_ids: dict[str, int]
) -> None:
    detail = get_source_detail(db, 1)

    assert detail is not None
    assert [signal.id for signal in detail.signals] == [
        signal_ids[name] for name in EXPECTED
    ]
