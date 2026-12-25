import argparse
import json
from pathlib import Path

from dotenv import load_dotenv
from pydantic import ValidationError

from backend.app.ai.providers.factory import build_llm_provider
from backend.app.services.signals.extraction_service import extract_signal_from_source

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
    parser = argparse.ArgumentParser(
        description="Extract one validated supply-chain signal from one source text."
    )
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--metadata", type=Path, default=DEFAULT_METADATA)
    args = parser.parse_args()

    source_text = args.source.read_text(encoding="utf-8").strip()
    source_metadata = json.loads(args.metadata.read_text(encoding="utf-8"))
    print("Source text:")
    print(source_text)
    print()

    print("Source metadata:")
    print(json.dumps(source_metadata, indent=2))
    print()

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

    print(json.dumps(signal.model_dump(mode="json"), indent=2))


if __name__ == "__main__":
    main()
