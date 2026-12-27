import argparse
import json
from pathlib import Path

from backend.app.core.database import SessionLocal
from backend.app.schemas.source_document import SourceDocumentCreate
from backend.app.services.documents.source_document_service import (
    get_or_create_source_document,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = (
    ROOT_DIR / "backend/app/data/sources/tsmc_advanced_packaging_2025_excerpt.txt"
)
DEFAULT_METADATA = (
    ROOT_DIR / "backend/app/data/sources/tsmc_advanced_packaging_2025_metadata.json"
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate and import one source document."
    )
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--metadata", type=Path, default=DEFAULT_METADATA)
    args = parser.parse_args()

    source_text = args.source.read_text(encoding="utf-8").strip()
    source_metadata = json.loads(args.metadata.read_text(encoding="utf-8"))
    source = SourceDocumentCreate(
        title=source_metadata["title"],
        source_type=source_metadata["source_type"],
        url=source_metadata.get("url"),
        published_at=source_metadata.get("published_at"),
        raw_text=source_text,
    )

    with SessionLocal.begin() as db:
        source_document, created = get_or_create_source_document(
            db=db,
            source=source,
        )
        source_id = source_document.id
        title = source_document.title
        source_type = source_document.source_type

    action = "Created" if created else "Skipped existing"
    print(f"{action} SourceDocument id={source_id}")
    print(f"title={title}")
    print(f"source_type={source_type}")


if __name__ == "__main__":
    main()
