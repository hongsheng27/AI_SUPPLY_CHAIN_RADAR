from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import SourceDocument
from backend.app.schemas.source_document import SourceDocumentCreate


def get_or_create_source_document(
    db: Session,
    source: SourceDocumentCreate,
) -> tuple[SourceDocument, bool]:
    query = select(SourceDocument)

    if source.url is not None:
        query = query.where(SourceDocument.url == source.url)
    else:
        query = query.where(
            SourceDocument.title == source.title,
            SourceDocument.raw_text == source.raw_text,
        )

    existing_source = db.scalar(query)

    if existing_source is not None:
        return existing_source, False

    source_document = SourceDocument(
        **source.model_dump(mode="json"),
    )

    db.add(source_document)
    # Obtain the database-generated ID without committing the transaction.
    db.flush()

    return source_document, True
