"""Bring the Chinese database up to the 26 documents that have an English version.

    uv run python -m backend.scripts.import_corpus_documents            # dry run
    uv run python -m backend.scripts.import_corpus_documents --apply

Three changes, all R3 (docs/learning/week-10-r-stage.md, decision D2):

- Document 6 holds a 290-character excerpt of a report whose full text is
  2493.txt. Its text is replaced with the full text and its id is kept, so
  nothing that points at document 6 has to move. Left as an excerpt, the same
  report would sit in the corpus twice once the full text is added.
- Eight translated documents are not in the database yet. They are added with
  the conventions the existing documents already use: the title is the file
  name, the text is the file with trailing whitespace removed, and the weekly
  reports take their date from the file name. The two Computex reports carry no
  date in their file names, so theirs stays empty rather than guessed.
- Document 16 repeats itself: from offset 8,685, the middle of a line, its first
  8,609 characters appear again, exactly. The repeat is cut off, so the same
  talk is not segmented and extracted twice. Only the database copy changes; the
  corpus file is left as it is, and R5 cuts the English the same way.

Prints titles and lengths only, never the text. Re-running skips what is done.
"""

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models.source_document import SourceDocument

CORPUS_DIR = Path(__file__).resolve().parents[1] / "app/data/corpus"

EXCERPT_DOCUMENT_ID = 6
EXCERPT_FULL_TEXT_FILE = "2493.txt"

REPEATED_DOCUMENT_ID = 16
# Long enough that a match is a copy of the opening, not a phrase that recurs.
REPEAT_PROBE_LENGTH = 200

NEW_DOCUMENT_TITLES = (
    "Computex 2026專題(一)：代理式AI推動伺服器走向多節點架構",
    "Computex 2026專題報告(二)：AMD MI450 Helios機櫃",
    "台股產業週報 2026-6-7",
    "台股產業週報 2026-6-14",
    "台股產業週報 2026-6-21",
    "台股產業週報 2026-6-28",
    "台股產業週報 2026-7-5",
    "台股產業週報 2026-7-12",
)

# What the existing seventeen corpus documents already carry.
SOURCE_NAME = "定錨產業筆記"
SOURCE_TYPE = "industry_report"
LANGUAGE = "zh_tw"
REGION = "taiwan"

WEEKLY_DATE = re.compile(r"週報 (\d{4})-(\d{1,2})-(\d{1,2})$")


@dataclass(frozen=True)
class NewDocument:
    title: str
    published_at: str | None
    raw_text: str


def read_corpus_text(path: Path) -> str:
    """The file's text as the existing documents store it: trailing space removed.

    Only the end is trimmed. Leading text is kept as it is, because R5 carries
    segments to the English translation by line number.
    """

    return path.read_text(encoding="utf-8").rstrip()


def published_at_from_title(title: str) -> str | None:
    """A weekly report's date from its title, zero-padded like the stored dates."""

    match = WEEKLY_DATE.search(title)

    if match is None:
        return None

    year, month, day = (int(part) for part in match.groups())
    return f"{year:04d}-{month:02d}-{day:02d}"


def repeated_tail_start(raw_text: str) -> int | None:
    """Where an exact copy of the document's opening begins, if the rest is one.

    Only a tail that repeats the head character for character counts. Anything
    looser would cut a document that merely quotes its own opening.
    """

    start = raw_text.find(raw_text[:REPEAT_PROBE_LENGTH], 1)

    if start <= 0 or raw_text[start:] != raw_text[: len(raw_text) - start]:
        return None

    return start


def load_new_documents(corpus_dir: Path = CORPUS_DIR) -> list[NewDocument]:
    documents = []

    for title in NEW_DOCUMENT_TITLES:
        path = corpus_dir / f"{title}.txt"

        if not path.exists():
            raise FileNotFoundError(f"{path} is missing from the corpus folder.")

        documents.append(
            NewDocument(
                title=title,
                published_at=published_at_from_title(title),
                raw_text=read_corpus_text(path),
            )
        )

    return documents


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="Write the changes.")
    args = parser.parse_args()

    full_text = read_corpus_text(CORPUS_DIR / EXCERPT_FULL_TEXT_FILE)
    new_documents = load_new_documents()

    with SessionLocal() as db:
        excerpt = db.get(SourceDocument, EXCERPT_DOCUMENT_ID)

        if excerpt is None:
            raise ValueError(f"Document {EXCERPT_DOCUMENT_ID} is not in the database.")

        if excerpt.raw_text == full_text:
            print(f"d{EXCERPT_DOCUMENT_ID}: already the full text, skipped")
        else:
            print(
                f"d{EXCERPT_DOCUMENT_ID}: {len(excerpt.raw_text)} -> "
                f"{len(full_text)} characters ({excerpt.title})"
            )
            excerpt.raw_text = full_text

        repeated = db.get(SourceDocument, REPEATED_DOCUMENT_ID)
        repeat_start = repeated_tail_start(repeated.raw_text) if repeated else None

        if repeat_start is None:
            print(f"d{REPEATED_DOCUMENT_ID}: no repeated tail, skipped")
        else:
            print(
                f"d{REPEATED_DOCUMENT_ID}: cut the repeat at {repeat_start}, "
                f"{len(repeated.raw_text)} -> {repeat_start} characters"
            )
            repeated.raw_text = repeated.raw_text[:repeat_start]

        existing_titles = set(db.scalars(select(SourceDocument.title)).all())

        for document in new_documents:
            if document.title in existing_titles:
                print(f"skipped, already present: {document.title}")
                continue

            db.add(
                SourceDocument(
                    title=document.title,
                    source_name=SOURCE_NAME,
                    source_type=SOURCE_TYPE,
                    published_at=document.published_at,
                    language=LANGUAGE,
                    region=REGION,
                    raw_text=document.raw_text,
                )
            )
            print(
                f"add: {document.title}  {len(document.raw_text)} characters, "
                f"published_at={document.published_at}"
            )

        if not args.apply:
            db.rollback()
            print("\ndry run: nothing written. Pass --apply to write.")
            return

        db.commit()
        total = len(db.scalars(select(SourceDocument.id)).all())
        print(f"\nwritten. The database now holds {total} documents.")


if __name__ == "__main__":
    main()
