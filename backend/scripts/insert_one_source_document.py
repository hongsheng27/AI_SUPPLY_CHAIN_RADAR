import json
from pathlib import Path

import backend.app.models
from backend.app.core.database import SessionLocal
from backend.app.models.source_document import SourceDocument

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = (
    ROOT_DIR / "backend/app/data/sources/tsmc_advanced_packaging_2025_excerpt.txt"
)
DEFAULT_METADATA = (
    ROOT_DIR / "backend/app/data/sources/tsmc_advanced_packaging_2025_metadata.json"
)


def main() -> None:
    source_text = DEFAULT_SOURCE.read_text(encoding="utf-8").strip()
    source_metadata = json.loads(DEFAULT_METADATA.read_text(encoding="utf-8"))

    db = SessionLocal()
    try:
        source_document = SourceDocument(
            title=source_metadata["title"],
            source_type=source_metadata["source_type"],
            url=source_metadata.get("url"),
            published_at=source_metadata.get("published_at"),
            raw_text=source_text,
        )

        db.add(source_document)
        db.commit()
        db.refresh(source_document)

        saved_document = db.get(SourceDocument, source_document.id)

        print(f"Saved SourceDocument id={saved_document.id}")
        print(f"title={saved_document.title}")
        print(f"source_type={saved_document.source_type}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
