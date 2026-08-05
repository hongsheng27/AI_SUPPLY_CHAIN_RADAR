from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import SourceDocument


class SourceDocumentsNotFoundError(ValueError):
    def __init__(self, source_ids: list[int]) -> None:
        self.source_ids = source_ids
        joined_ids = ", ".join(str(source_id) for source_id in source_ids)
        super().__init__(f"Source documents not found: {joined_ids}.")


def select_batch_source_documents(
    db: Session,
    source_ids: list[int] | None = None,
) -> list[SourceDocument]:
    statement = select(SourceDocument)

    if source_ids is None:
        return list(
            db.scalars(statement.order_by(SourceDocument.id)).all()
        )

    selected_sources = list(
        db.scalars(
            statement.where(SourceDocument.id.in_(source_ids))
        ).all()
    )
    sources_by_id = {
        source.id: source for source in selected_sources
    }
    missing_source_ids = [
        source_id
        for source_id in source_ids
        if source_id not in sources_by_id
    ]

    if missing_source_ids:
        raise SourceDocumentsNotFoundError(missing_source_ids)

    return [sources_by_id[source_id] for source_id in source_ids]
