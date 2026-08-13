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
