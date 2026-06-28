import json
from pathlib import Path

from dotenv import load_dotenv
from pydantic import ValidationError

import backend.app.models
from backend.app.ai.providers.factory import build_llm_provider
from backend.app.core.database import SessionLocal
from backend.app.models.extracted_signal import ExtractedSignal as ExtractedSignalRow
from backend.app.models.source_document import SourceDocument
from backend.app.services.extraction_service import extract_signal_from_source

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

DEFAULT_SOURCE = (
    ROOT_DIR / "backend/app/data/sources/tsmc_advanced_packaging_2025_excerpt.txt"
)
DEFAULT_METADATA = (
    ROOT_DIR / "backend/app/data/sources/tsmc_advanced_packaging_2025_metadata.json"
)


def validate_evidence_text(source_text: str, evidence_text: str | None) -> None:
    if evidence_text is None:
        return

    if evidence_text not in source_text:
        raise ValueError("evidence_text was not copied exactly from source_text.")


def main() -> None:
    source_text = DEFAULT_SOURCE.read_text(encoding="utf-8").strip()
    source_metadata = json.loads(DEFAULT_METADATA.read_text(encoding="utf-8"))

    try:
        signal = extract_signal_from_source(
            source_text=source_text,
            source_metadata=source_metadata,
            provider=build_llm_provider(),
        )
        validate_evidence_text(source_text, signal.evidence_text)
    except ValidationError as exc:
        print("Pydantic validation failed:")
        print(exc)
        raise SystemExit(1) from exc
    except ValueError as exc:
        print("Evidence validation failed:")
        print(exc)
        raise SystemExit(1) from exc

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

        print(f"Saved SourceDocument id={source_document.id}")

        signal_row = ExtractedSignalRow(
            source_document_id=source_document.id,
            company=signal.company,
            supply_chain_node=signal.supply_chain_node,
            signal_type=signal.signal_type,
            sentiment=signal.sentiment,
            summary=signal.summary,
            confidence_level=signal.confidence_level,
            evidence_level=signal.evidence_level,
            evidence_directness=signal.evidence_directness,
            salience=signal.salience,
            time_horizon=signal.time_horizon,
            evidence_text=signal.evidence_text,
        )
        db.add(signal_row)
        db.commit()
        db.refresh(signal_row)

        saved_signal = db.get(ExtractedSignalRow, signal_row.id)
        print(f"Saved ExtractedSignal id={saved_signal.id}")
        print(f"source_document_id={saved_signal.source_document_id}")
        print(f"company={saved_signal.company}")
        print(f"signal_type={saved_signal.signal_type}")

    finally:
        db.close()

    print(signal.model_dump(mode="json"))


if __name__ == "__main__":
    main()
