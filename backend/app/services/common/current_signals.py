"""Which signals the product shows: the one rule every read path shares."""

from sqlalchemy import func, select

from backend.app.models import ExtractionRun
from backend.app.schemas.source_detail import RunStatus

MOCK_PROVIDER_NAME = "MockProvider"


def current_extraction_run_ids():
    """The runs whose signals the product shows: newest real one per document.

    Every read path has to filter on this. Without it the product displays every
    generation of every document at once, and re-extracting a document adds a
    parallel set of signals rather than replacing them.

    It was already wrong before any re-extraction: document 2 carried a successful
    MockProvider run alongside a real one, so two fabricated signals were on
    display and counted among the corpus total.

    Returned as a statement rather than a dict so it can sit inside an IN clause,
    which is what the aggregate counts over the whole corpus need.
    """

    return (
        select(func.max(ExtractionRun.id))
        .where(
            ExtractionRun.status == RunStatus.SUCCESS,
            ExtractionRun.model_provider != MOCK_PROVIDER_NAME,
        )
        .group_by(ExtractionRun.source_document_id)
    )
