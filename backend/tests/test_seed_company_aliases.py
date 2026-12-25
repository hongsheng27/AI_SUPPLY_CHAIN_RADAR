"""The alias list is data, but it is checked like code.

An English alias has to be a name its listing gives -- the short name, or the
leading words of the full name -- so a name the translation got wrong cannot be
seeded as ground truth. These run without a database.
"""

from backend.app.services.graph.entity_resolution import normalize_company_text
from backend.scripts.seed_company_aliases import (
    ALIASES,
    LISTED_ENGLISH,
    Listed,
    leads,
    listed_english_aliases,
    matches_listing,
)

CHINSAN = Listed(
    "金山電",
    "MOPS 8042",
    "CHINSAN",
    "TAIWAN CHINSAN ELECTRONIC INDUSTRIAL CO., LTD",
    ("Chinsan",),
)


def test_every_english_alias_is_a_name_its_listing_gives() -> None:
    for listed in LISTED_ENGLISH:
        for alias in listed.aliases:
            assert matches_listing(alias, listed), (alias, listed.listing)


def test_the_name_the_translation_got_wrong_is_refused() -> None:
    """Before review the translation called 金山電 Kaimei, another company's name."""

    assert matches_listing("Chinsan", CHINSAN)
    assert not matches_listing("Kaimei", CHINSAN)


def test_a_match_has_to_end_where_a_word_ends() -> None:
    assert leads("Eris", "Eris Technology Corp.")
    assert leads("Eris Technology", "Eris Technology Corp.")
    assert not leads("Eri", "Eris Technology Corp.")
    assert not leads("Technology", "Eris Technology Corp.")


def test_spacing_and_case_do_not_matter() -> None:
    """MOPS writes L & K ENGINEERING; the corpus writes L&K Engineering."""

    assert leads("L&K Engineering", "L & K ENGINEERING CO., LTD.")
    assert leads("uPI Semiconductor", "uPI  Semiconductor Corp.")


def test_no_surface_form_points_at_two_companies() -> None:
    """The table's unique constraint would catch this too, but only mid-seed."""

    seen: dict[str, str] = {}

    for entry in (*ALIASES, *listed_english_aliases()):
        key = normalize_company_text(entry.alias)
        assert seen.setdefault(key, entry.company) == entry.company, entry.alias
