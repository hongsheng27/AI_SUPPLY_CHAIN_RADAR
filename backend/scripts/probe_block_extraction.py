"""Ask whether extracting block by block finds more than extracting a whole document.

    .venv/bin/python -m backend.scripts.probe_block_extraction --document 16 --dry-run
    .venv/bin/python -m backend.scripts.probe_block_extraction --document 16

The product sends SourceDocument.raw_text in one call. Signal density falls with
document length -- 6.06 signals per thousand characters for documents under 3,000
characters against 2.44 for those over 8,000 -- which is consistent with the model
missing signals in long text, but is also consistent with short documents simply
being denser. This settles it for one document.

Two questions, and the second is the one that could sink the idea:

    Does splitting find more?   Recall. Document 16 is the worst case: 17,294
                               characters yielding 16 signals, 0.93 per thousand.
    Does it invent?            Precision. A whole document lets the model choose
                               what matters; a block carrying no signal still
                               arrives with an instruction to extract signals. The
                               prompt does permit an empty array, so the question
                               is whether the model uses that permission when the
                               text is short and unremarkable, or fills the answer
                               to have answered.

Deliberately runs the production prompt unchanged, so the difference measured is
the input unit and nothing else. Writes nothing to the database: this is a
measurement, and extracted_signals is the product's table.
"""

import argparse
import json
import re
import time
from pathlib import Path

from sqlalchemy import select

from backend.app.ai.providers.factory import build_llm_provider
from backend.app.core.database import SessionLocal
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.source_document import SourceDocument
from backend.app.services.signals.extraction_run_service import build_source_metadata
from backend.app.services.signals.extraction_service import extract_signals_from_source
from backend.app.services.signals.grounding import filter_grounded_signals

# Blocks shorter than this are headings, table fragments and one-line labels.
# Sending them would measure the cost of asking about text nobody would ask about.
MIN_BLOCK_CHARS = 60


def split_into_blocks(raw_text: str) -> list[str]:
    """Blank-line separated blocks.

    Not a single newline: within these documents a newline separates the rows of a
    table from its header, so splitting there yields fragments like
    'Google ASIC\tabout 3 thousand racks' that mean nothing alone. Splitting on a
    blank line takes 2,197 fragments across the corpus down to 620 blocks.
    """

    return [block.strip() for block in re.split(r"\n\s*\n", raw_text) if block.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract one document block by block and compare."
    )
    parser.add_argument("--document", type=int, required=True)
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Only probe this many blocks, for a cheap smoke test.",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    with SessionLocal() as db:
        document = db.get(SourceDocument, args.document)

        if document is None:
            raise SystemExit(f"Document {args.document} is not in the database.")

        raw_text = document.raw_text or ""
        metadata = build_source_metadata(document)
        whole_document_signals = [
            {
                "company": signal.company,
                "node": signal.supply_chain_node,
                "signal_type": signal.signal_type,
                "salience": signal.salience,
            }
            for signal in db.scalars(
                select(ExtractedSignal)
                .where(ExtractedSignal.source_document_id == args.document)
                .order_by(ExtractedSignal.id)
            ).all()
        ]

    blocks = split_into_blocks(raw_text)
    probed = [
        (index, block)
        for index, block in enumerate(blocks)
        if len(block) >= MIN_BLOCK_CHARS
    ]

    if args.limit is not None:
        probed = probed[: args.limit]

    print(f"d{args.document} {document.title}")
    print(f"  {len(raw_text)} chars, {len(blocks)} blocks, {len(probed)} to probe")
    print(f"  whole-document extraction already stored: {len(whole_document_signals)} signals")

    if args.dry_run:
        for index, block in probed[:3]:
            print(f"\n  block {index} ({len(block)} chars)")
            print(f"    {block[:110]!r}...")
        print(f"\ndry run: would make {len(probed)} calls")
        return

    provider = build_llm_provider()
    results = []
    started = time.perf_counter()

    for position, (index, block) in enumerate(probed, start=1):
        try:
            extraction = extract_signals_from_source(
                source_text=block,
                source_metadata=metadata,
                provider=provider,
            )
            grounded, rejected = filter_grounded_signals(
                source_text=block,
                signals=extraction.signals,
            )
            record = {
                "block_index": index,
                "chars": len(block),
                "signals": [
                    {
                        "company": signal.company,
                        "node": signal.supply_chain_node,
                        "signal_type": signal.signal_type.value,
                        "salience": signal.salience.value,
                        "evidence_text": signal.evidence_text,
                    }
                    for signal in grounded
                ],
                "rejected_count": len(rejected),
                "error": None,
            }
        except Exception as error:  # noqa: BLE001 - a failed block must not stop the probe
            record = {
                "block_index": index,
                "chars": len(block),
                "signals": [],
                "rejected_count": 0,
                "error": f"{type(error).__name__}: {error}",
            }

        results.append(record)
        elapsed = time.perf_counter() - started
        print(
            f"  [{position}/{len(probed)}] block {index}: "
            f"{len(record['signals'])} grounded, {record['rejected_count']} rejected"
            + (f"  ERROR {record['error']}" if record["error"] else "")
            + f"  ({elapsed / 60:.1f} min)"
        )

    total = sum(len(record["signals"]) for record in results)
    empty = sum(1 for record in results if not record["signals"] and not record["error"])
    errors = [record for record in results if record["error"]]

    summary = {
        "document_id": args.document,
        "title": document.title,
        "chars": len(raw_text),
        "blocks_total": len(blocks),
        "blocks_probed": len(probed),
        "blocks_returning_nothing": empty,
        "blocks_failed": len(errors),
        "signals_block_by_block": total,
        "signals_rejected_by_grounding": sum(r["rejected_count"] for r in results),
        "signals_whole_document": len(whole_document_signals),
    }

    print("\n" + "=" * 60)
    for key, value in summary.items():
        print(f"{key}: {value}")

    out = args.out or Path(f"outputs/eval/block-extraction-d{args.document}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "summary": summary,
                "whole_document_signals": whole_document_signals,
                "blocks": results,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\nwritten: {out}")


if __name__ == "__main__":
    main()
