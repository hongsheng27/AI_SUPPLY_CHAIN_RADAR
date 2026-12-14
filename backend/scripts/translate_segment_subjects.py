"""Write the English database's segment subjects in English.

    DATABASE_URL=<ai_radar_en> uv run python -m backend.scripts.translate_segment_subjects
    DATABASE_URL=<ai_radar_en> uv run python -m backend.scripts.translate_segment_subjects --apply

R6 (docs/learning/week-10-r-stage.md). R5 carried the segments over from the
Chinese database with their subjects, which Sonnet 5 had written in Chinese.
Extraction hands the subject to the model as section_subject, to name a company
the segment leaves out; a Chinese subject beside an English segment invites a
Chinese company name into an English result.

- A subject matched to a company takes that company's English name, as the
  translation writes it. The match itself (subject_company_id) is not changed.
- An unmatched subject (a region, an agency, several companies at once) takes the
  hand-written translation below, checked against the English corpus.
- A subject already in English is left alone.

Refuses to run against any database but ai_radar_en, writes nothing without
--apply, and refuses if any Chinese subject has no translation.
"""

import argparse
import os
import re

from sqlalchemy import select

from backend.app.ai.providers.run_guard import database_name
from backend.app.core.database import SessionLocal
from backend.app.models.company import Company
from backend.app.models.company_alias import CompanyAlias
from backend.app.models.document_segment import DocumentSegment

TARGET_DATABASE = "ai_radar_en"
CJK = re.compile(r"[一-鿿]")
LISTED_ENGLISH_NAME = "listed_english_name"

# The translation writes 營邦 as AIC, which is deliberately not an alias (a
# Chinese capacitor maker in seminar 05 is also called AIC). As a subject it is
# only a hint to the model, and the match to 營邦 is kept.
COMPANY_OVERRIDES = {"營邦": "AIC"}

# Unmatched subjects, in the names the English corpus uses.
SUBJECT_TRANSLATIONS = {
    "信驊": "ASPEED",
    "台灣": "Taiwan",
    "台灣外銷訂單": "Taiwan export orders",
    "美國銀行證券(BofA Security)": "BofA Securities",
    "康寧(Corning)": "Corning",
    "華邦電": "Winbond",
    "兆易創新": "GigaDevice",
    "南通江海": "Nantong Jianghai",
    "家碩": "Gudeng Equipment",
    "家碩(6953)": "Gudeng Equipment",
    "環宇-KY": "Global Communication Semiconductors-KY",
    "神達": "MiTAC",
    "長榮航太": "Evergreen Aviation Technologies",
    "Ibiden、欣興": "Ibiden, Unimicron",
    "Nichicon、Chemi-Con、Panasonic、鈺邦": "Nichicon, Chemi-Con, Panasonic, APAQ",
    "中光電": "Coretronic",
    "中磊": "Sercomm",
    "南亞": "Nan Ya Plastics",
    "博盛半導體": "Potens Semiconductor",
    "台玻": "Taiwan Glass",
    "味之素(Ajinomoto)": "Ajinomoto",
    "和淞": "Taiwan Puritic",
    "國統(8936)": "Kuo Toong International",
    "捷敏": "GEM Services",
    "捷敏-KY": "GEM Services-KY",
    "敘豐": "Eclat Forever Machinery",
    "日月光/矽品": "ASE/SPIL",
    "日本央行": "Bank of Japan",
    "景旺、深南電路": "Kinwong, Shennan Circuits",
    "欣興、景碩、南電": "Unimicron, Kinsus, Nan Ya PCB",
    "欣興/景碩/臻鼎": "Unimicron/Kinsus/Zhen Ding",
    "歐洲央行": "European Central Bank",
    "立隆電、金山電": "Lelon Electronics, Chinsan",
    "美國聯準會(FED)": "Federal Reserve (Fed)",
    "聯亞": "LandMark Optoelectronics",
    "華新科": "Walsin Technology",
    "蔚華科": "Spirox",
    "金居": "Co-Tech Development",
    "鴻海、廣達": "Foxconn, Quanta",
    "鴻海/鴻騰精密": "Foxconn/FIT Hon Teng",
}


def has_cjk(text: str | None) -> bool:
    return bool(text and CJK.search(text))


def english_company_name(name: str, aliases: list[tuple[str, str]]) -> str | None:
    """The name the English corpus uses for a company, or None if it has none.

    ``aliases`` are (alias, source) pairs. A listed English name is preferred, and
    the longest of them, because it is the full name ("Ampoc Far-East" over
    "Ampoc"); any other English alias comes next.
    """

    if name in COMPANY_OVERRIDES:
        return COMPANY_OVERRIDES[name]

    if not has_cjk(name):
        return name

    english = [(alias, source) for alias, source in aliases if not has_cjk(alias)]
    listed = [alias for alias, source in english if source == LISTED_ENGLISH_NAME]

    if listed:
        return max(listed, key=len)

    if english:
        return max((alias for alias, _ in english), key=len)

    return None


def english_subject(
    subject: str | None,
    company_name: str | None,
    aliases: list[tuple[str, str]],
) -> str | None:
    """The subject in English. Raises if a Chinese subject has no translation."""

    if not has_cjk(subject):
        return subject

    if company_name is not None:
        name = english_company_name(company_name, aliases)

        if name is not None:
            return name

    if subject in SUBJECT_TRANSLATIONS:
        return SUBJECT_TRANSLATIONS[subject]

    raise ValueError(f"No English for the subject {subject!r}.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="Write the changes.")
    args = parser.parse_args()

    target = database_name(os.environ.get("DATABASE_URL"))

    if target != TARGET_DATABASE:
        raise SystemExit(
            f"DATABASE_URL points at {target!r}. This script runs only against "
            f"{TARGET_DATABASE!r}."
        )

    with SessionLocal() as db:
        companies = {
            company.id: company.name for company in db.scalars(select(Company))
        }
        aliases: dict[int, list[tuple[str, str]]] = {}

        for alias in db.scalars(select(CompanyAlias)):
            aliases.setdefault(alias.company_id, []).append((alias.alias, alias.source))

        changed = {"matched company": 0, "translation table": 0}
        used_translations: set[str] = set()

        for segment in db.scalars(select(DocumentSegment)).all():
            if not has_cjk(segment.subject):
                continue

            company_id = segment.subject_company_id
            subject = english_subject(
                segment.subject,
                companies.get(company_id) if company_id else None,
                aliases.get(company_id, []) if company_id else [],
            )

            if company_id is not None:
                changed["matched company"] += 1
            else:
                changed["translation table"] += 1
                used_translations.add(segment.subject)

            segment.subject = subject

        db.flush()

        left = db.scalar(
            select(DocumentSegment.id).where(
                DocumentSegment.subject.op("~")(CJK.pattern)
            )
        )

        if left is not None:
            raise SystemExit(f"Segment {left} still has a Chinese subject.")

        unused = sorted(set(SUBJECT_TRANSLATIONS) - used_translations)

        for name, count in changed.items():
            print(f"subjects from {name}: {count}")

        print(f"translations unused: {len(unused)}")

        if not args.apply:
            db.rollback()
            print("\ndry run: nothing written. Pass --apply to write.")
            return

        db.commit()
        print("\nwritten.")


if __name__ == "__main__":
    main()
