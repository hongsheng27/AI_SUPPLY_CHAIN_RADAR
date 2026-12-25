"""Resolving the text a model wrote onto the company the graph holds.

One resolver, called by both the extraction path and the segmentation path. They
had separate implementations of exact matching, and separate implementations of the
same question drift apart -- the earlier prompt work already produced a run
labelled "exact match" whose code had quietly gained normalization.

What it does, in order, stopping at the first hit:

    the text itself, normalized      「Micron」
    an alias, normalized             「美光」
    a ticker inside brackets         「博通(AVGO)」 -> AVGO
    the text with brackets removed   「全新（2455）」 -> 全新

It does not guess. Nothing here matches on substrings or edit distance, because a
wrong company is worse than no company: an unresolved signal is visibly
unattributed, while a misattributed one reads as fact. That is the failure a
heading-matching rule produced earlier, labelling 環宇's business as 全新's.
"""

import re
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.company import Company
from backend.app.models.company_alias import CompanyAlias

BRACKETED = re.compile(r"[（(]([^）)]*)[)）]")
TICKER_LIKE = re.compile(r"^[A-Za-z0-9]{2,6}$")


def normalize_company_text(text: str | None) -> str:
    """Case-folded, with whitespace removed.

    Whitespace is dropped rather than collapsed because the corpus mixes full-width
    and half-width spacing inside the same name.
    """

    if not text:
        return ""

    return re.sub(r"\s+", "", text).casefold()


def candidate_forms(text: str | None) -> list[str]:
    """The forms of this text worth looking up, most specific first."""

    if not text:
        return []

    forms = [text]

    for inside in BRACKETED.findall(text):
        candidate = inside.strip()

        # A bracketed ticker identifies the company; bracketed prose does not.
        if TICKER_LIKE.match(candidate):
            forms.append(candidate)

    without_brackets = BRACKETED.sub("", text).strip()

    if without_brackets and without_brackets != text:
        forms.append(without_brackets)

    seen: list[str] = []
    for form in forms:
        normalized = normalize_company_text(form)
        if normalized and normalized not in seen:
            seen.append(normalized)

    return seen


class CompanyResolver:
    """Every company name the graph answers to, loaded once.

    Built per request rather than cached across them: the alias table is small and
    a stale resolver would silently stop resolving a company added minutes ago.
    """

    def __init__(self, db: Session) -> None:
        self.by_form: dict[str, Company] = {}

        companies = {
            company.id: company for company in db.scalars(select(Company)).all()
        }

        for company in companies.values():
            for field in (company.name, company.name_en, company.ticker):
                normalized = normalize_company_text(field)
                # First writer wins, so a company's own name is never displaced
                # by another's alias.
                if normalized and normalized not in self.by_form:
                    self.by_form[normalized] = company

        for alias in db.scalars(select(CompanyAlias)).all():
            company = companies.get(alias.company_id)

            if company is not None and alias.normalized_alias not in self.by_form:
                self.by_form[alias.normalized_alias] = company

    def resolve(self, text: str | None) -> Company | None:
        for form in candidate_forms(text):
            company = self.by_form.get(form)

            if company is not None:
                return company

        return None


def resolve_company(db: Session, text: str | None) -> Company | None:
    """Convenience for a single lookup. Prefer CompanyResolver in a loop."""

    return CompanyResolver(db).resolve(text)


def is_word_character(character: str) -> bool:
    return character.isascii() and character.isalnum()


@lru_cache(maxsize=4096)
def form_in_text_pattern(form: str) -> re.Pattern[str]:
    """A normalized form as it can appear in running text.

    Normalizing removed the whitespace, so it may come back between characters.
    Where the form starts or ends with a Latin letter or a digit, that end has to
    sit on a word boundary, so Micron's ticker MU is not found inside "Murata"
    and Micron itself not inside "Unimicron". Chinese has no spaces to stand on,
    so a Chinese end is matched as it is.
    """

    body = r"\s*".join(re.escape(character) for character in form)
    start = r"(?<![0-9a-z])" if is_word_character(form[0]) else ""
    end = r"(?![0-9a-z])" if is_word_character(form[-1]) else ""

    return re.compile(start + body + end, re.IGNORECASE)


def detect_companies_in_text(
    resolver: CompanyResolver,
    text: str | None,
) -> list[Company]:
    """Every company the text names, in the order they first appear.

    For a thesis assumption, which can name several companies at once, where
    Ask's detector stops at the first and ignores aliases. Still exact, as the
    rest of this module: a name, English name, ticker or alias has to appear
    whole, never a part of one.

    Where two names overlap, the longer wins, as the more specific one: 南電
    inside 深南電路, Samsung inside Samsung Electro-Mechanics, and Taiwan
    Semiconductor inside Taiwan Semiconductor Manufacturing Company are each a
    different company from the longer name around them.
    """

    if not text:
        return []

    spans: list[tuple[int, int, Company]] = []

    for form, company in resolver.by_form.items():
        for match in form_in_text_pattern(form).finditer(text):
            spans.append((match.start(), match.end(), company))

    kept: list[tuple[int, int, Company]] = []

    for start, end, company in sorted(
        spans, key=lambda span: (span[0] - span[1], span[0])
    ):
        if all(
            end <= other_start or start >= other_end
            for other_start, other_end, _ in kept
        ):
            kept.append((start, end, company))

    companies: list[Company] = []

    for _, _, company in sorted(kept, key=lambda span: span[0]):
        if all(company.id != found.id for found in companies):
            companies.append(company)

    return companies
