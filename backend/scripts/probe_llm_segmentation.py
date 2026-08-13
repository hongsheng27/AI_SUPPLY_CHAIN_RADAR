"""Test the premise the segmentation design rests on.

    .venv/bin/python -m backend.scripts.probe_llm_segmentation --document 16 21

The plan is to let a model decide where a document divides and who each part is
about, then cut the text locally at the anchors it returns. That only works if the
anchors come back usable, so this checks the three properties the design needs
before any of it is built:

    found       every anchor occurs in raw_text, verbatim. The model must quote,
                never paraphrase -- grounding compares evidence against raw_text
                by exact substring, so a rewritten anchor silently shifts what is
                measured.
    ordered     anchors appear in document order, so segments can be cut as the
                span from one anchor to the next.
    covering    the first anchor starts at the top. Text before it belongs to no
                segment and would never be extracted from.

A structural rule was tried first and rejected: matching headings like
"10. 全新（2455）" works on the transcripts and nothing else, and the corpus grows
with sources whose format nobody controls. Two documents are probed here for that
reason -- one transcript and one earnings-call summary, which are laid out
differently.

Writes nothing. If the premise fails, the design changes rather than the data.
"""

import argparse
import json
from pathlib import Path

from backend.app.ai.providers.factory import build_llm_provider
from backend.app.core.database import SessionLocal
from backend.app.models.source_document import SourceDocument

SEGMENT_TOOL_NAME = "record_document_segments"

PROMPT = """You are dividing a Chinese industry research document into the units \
an extraction pipeline will read one at a time.

Return one entry per unit, in the order they appear in the document.

For each unit:
- anchor: the first 12 to 30 characters of the unit, copied EXACTLY from the \
document. Copy the characters as they are, including full-width punctuation and \
spacing. Do not translate, correct, summarise or re-punctuate. If the anchor is \
not a verbatim substring of the document the entry is unusable.
- subject: the company this unit is about, written as the document writes it, or \
null if the unit is not about one identifiable company.

How to choose the units:
- A unit should be self-contained enough that someone reading only it can tell \
what it says and who it is about.
- Keep a heading together with the text that belongs to it. A heading naming a \
company, followed by that company's business description, is ONE unit.
- Keep a table together with its header row.
- Split where the topic or the company changes.
- The first unit must start at the very beginning of the document.
- Do not skip any part of the document. Consecutive anchors define the boundaries, \
so anything between two anchors belongs to the earlier unit.

Document title: {title}

Document:
{text}
"""


def build_tool() -> dict:
    return {
        "name": SEGMENT_TOOL_NAME,
        "description": "Record the units of a document and who each is about.",
        "input_schema": {
            "type": "object",
            "properties": {
                "segments": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "anchor": {
                                "type": "string",
                                "description": (
                                    "12-30 characters copied exactly from the "
                                    "start of the unit."
                                ),
                            },
                            "subject": {
                                "type": ["string", "null"],
                                "description": (
                                    "The company this unit is about, as written "
                                    "in the document, or null."
                                ),
                            },
                        },
                        "required": ["anchor", "subject"],
                    },
                }
            },
            "required": ["segments"],
        },
    }


def check(raw_text: str, segments: list[dict]) -> dict:
    """Whether the anchors can actually be used to cut the text."""

    offsets: list[int | None] = []
    searched_from = 0

    for segment in segments:
        anchor = segment.get("anchor") or ""
        # Searched forward from the previous anchor: an anchor repeated later in
        # the document should resolve to its own occurrence, not the first one.
        position = raw_text.find(anchor, searched_from) if anchor else -1

        if position == -1:
            position = raw_text.find(anchor) if anchor else -1

        offsets.append(None if position == -1 else position)

        if position != -1:
            searched_from = position + max(1, len(anchor))

    resolved = [offset for offset in offsets if offset is not None]

    return {
        "segments": len(segments),
        "anchors_found": len(resolved),
        "anchors_missing": len(segments) - len(resolved),
        "strictly_ordered": resolved == sorted(resolved) and len(set(resolved)) == len(resolved),
        "first_offset": resolved[0] if resolved else None,
        "subjects_named": sum(1 for segment in segments if segment.get("subject")),
        "offsets": offsets,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Probe LLM segmentation.")
    parser.add_argument("--document", type=int, nargs="+", required=True)
    parser.add_argument("--out", type=Path, default=Path("outputs/eval/llm-segmentation.json"))
    args = parser.parse_args()

    provider = build_llm_provider()
    report = {}

    for document_id in args.document:
        with SessionLocal() as db:
            document = db.get(SourceDocument, document_id)

            if document is None:
                raise SystemExit(f"Document {document_id} is not in the database.")

            raw_text = document.raw_text or ""
            title = document.title

        print(f"\nd{document_id} {title}  ({len(raw_text)} chars)")

        raw = provider.generate_tool_input(
            prompt=PROMPT.format(title=title, text=raw_text),
            tool=build_tool(),
            tool_name=SEGMENT_TOOL_NAME,
        )
        segments = raw.get("segments") or []
        result = check(raw_text, segments)

        for key, value in result.items():
            if key != "offsets":
                print(f"  {key}: {value}")

        missing = [
            segment["anchor"]
            for segment, offset in zip(segments, result["offsets"])
            if offset is None
        ]
        if missing:
            print("  anchors that did not resolve:")
            for anchor in missing[:5]:
                print(f"    {anchor!r}")

        report[str(document_id)] = {
            "title": title,
            "chars": len(raw_text),
            "check": {k: v for k, v in result.items() if k != "offsets"},
            "segments": [
                {**segment, "offset": offset}
                for segment, offset in zip(segments, result["offsets"])
            ],
        }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nwritten: {args.out}")


if __name__ == "__main__":
    main()
