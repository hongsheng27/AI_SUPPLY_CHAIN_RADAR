import argparse
from pathlib import Path

from dotenv import load_dotenv

from backend.app.ai.providers.factory import build_llm_provider
from backend.app.core.database import SessionLocal
from backend.app.models.extracted_signal import ExtractedSignal as ExtractedSignalRow
from backend.app.models.extraction_run import ExtractionRun
from backend.app.schemas.source_document import SourceDocumentCreate
from backend.app.services.documents.source_document_service import (
    get_or_create_source_document,
)
from backend.app.services.graph.graph_mapping import map_signal_to_graph
from backend.app.services.signals.dedupe import dedupe_signals
from backend.app.services.signals.extraction_service import extract_signals_from_source
from backend.app.services.signals.grounding import filter_grounded_signals

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

SUPPORTED_EXTENSIONS = {".txt", ".md"}


class InvalidOutputProvider:
    def generate_tool_input(self, *, prompt: str, tool: dict, tool_name: str) -> dict:
        return {
            "signals": [
                {
                    "company": "TSMC",
                    "supply_chain_node": "CoWoS / Advanced Packaging",
                    "signal_type": "not_a_real_signal",
                    "sentiment": "positive",
                    "summary": "Invalid signal for failure-path testing.",
                    "evidence_level": "primary",
                    "evidence_directness": "direct",
                    "salience": "high",
                    "evidence_text": "invalid evidence",
                }
            ]
        }


def iter_case_files(case_folder: Path) -> list[Path]:
    return sorted(
        path
        for path in case_folder.iterdir()
        if path.is_file() and path.suffix in SUPPORTED_EXTENSIONS
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run multi-signal extraction over a folder of source files."
    )
    parser.add_argument(
        "case_folder",
        type=Path,
        help="Folder containing .txt or .md source files.",
    )
    parser.add_argument(
        "--force-invalid-output",
        action="store_true",
        help="Use invalid local provider output to test failed ExtractionRun handling.",
    )
    args = parser.parse_args()
    case_folder = args.case_folder

    if not case_folder.exists():
        raise SystemExit(f"Case folder does not exist: {case_folder}")

    if not case_folder.is_dir():
        raise SystemExit(f"Case folder is not a directory: {case_folder}")

    source_files = iter_case_files(case_folder)

    if not source_files:
        raise SystemExit(f"No .txt or .md files found in: {case_folder}")

    print(f"Found {len(source_files)} source files.")

    provider = (
        InvalidOutputProvider() if args.force_invalid_output else build_llm_provider()
    )
    db = SessionLocal()
    try:
        for source_file in source_files:
            source_text = source_file.read_text(encoding="utf-8").strip()

            source = SourceDocumentCreate(
                title=source_file.name,
                source_type="manual_note",
                raw_text=source_text,
            )
            source_document, source_created = get_or_create_source_document(
                db=db,
                source=source,
            )

            extraction_run = ExtractionRun(
                source_document_id=source_document.id,
                model_provider=provider.__class__.__name__,
                model_name=getattr(provider, "model", "mock"),
                status="running",
            )
            db.add(extraction_run)
            db.flush()
            db.commit()

            try:
                extraction_result = extract_signals_from_source(
                    source_text=source_text,
                    source_metadata={"title": source_file.name},
                    provider=provider,
                )

                grounded, rejected = filter_grounded_signals(
                    source_text=source_text,
                    signals=extraction_result.signals,
                )
                deduped = dedupe_signals(grounded)

                print(f"\n{source_file.name}")
                print(f"- raw signals: {len(extraction_result.signals)}")
                print(f"- grounded signals: {len(grounded)}")
                print(f"- rejected signals: {len(rejected)}")
                print(f"- deduped signals: {len(deduped)}")
                print(f"- source_document_id: {source_document.id}")
                print(f"- source_document_created: {source_created}")
                print(f"- extraction_run_id: {extraction_run.id}")

                usage = getattr(provider, "last_usage", None)
                if usage is not None:
                    extraction_run.input_token_count = usage["input_tokens"]
                    extraction_run.output_token_count = usage["output_tokens"]
                    print(f"- input tokens: {usage['input_tokens']}")
                    print(f"- output tokens: {usage['output_tokens']}")

                for signal in deduped:
                    company, node = map_signal_to_graph(db, signal)
                    company_status = (
                        f"company_id={company.id}" if company else "company_id=null"
                    )
                    node_status = f"node_id={node.id}" if node else "node_id=null"
                    print(
                        f"  - {signal.company} / {signal.supply_chain_node} / "
                        f"{signal.signal_type.value} "
                        f"({company_status}, {node_status})"
                    )
                    signal_row = ExtractedSignalRow(
                        source_document_id=source_document.id,
                        extraction_run_id=extraction_run.id,
                        company_id=company.id if company else None,
                        node_id=node.id if node else None,
                        company=signal.company,
                        supply_chain_node=signal.supply_chain_node,
                        signal_type=signal.signal_type.value,
                        sentiment=signal.sentiment.value,
                        summary=signal.summary,
                        confidence_level=signal.confidence_level.value,
                        evidence_level=signal.evidence_level.value,
                        evidence_directness=signal.evidence_directness.value,
                        salience=signal.salience.value,
                        time_horizon=signal.time_horizon.value,
                        evidence_text=signal.evidence_text,
                    )
                    db.add(signal_row)
                extraction_run.status = "success"
                extraction_run.raw_output = extraction_result.model_dump(mode="json")
                db.commit()

            except Exception as exc:
                db.rollback()

                extraction_run.status = "failed"
                extraction_run.error_message = str(exc)
                db.add(extraction_run)
                db.commit()
                raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
