import pytest

from backend.scripts.translate_segment_subjects import (
    SUBJECT_TRANSLATIONS,
    english_company_name,
    english_subject,
    has_cjk,
)


def test_an_english_company_name_is_kept():
    assert english_company_name("Micron", []) == "Micron"


def test_the_longest_listed_english_name_wins():
    aliases = [
        ("揚博", "manual"),
        ("Ampoc", "listed_english_name"),
        ("Ampoc Far-East", "listed_english_name"),
    ]

    assert english_company_name("揚博", aliases) == "Ampoc Far-East"


def test_another_english_alias_is_used_when_none_is_listed():
    assert english_company_name("鴻海", [("Foxconn", "company_site")]) == "Foxconn"


def test_the_override_gives_the_name_the_translation_uses():
    assert english_company_name("營邦", []) == "AIC"


def test_a_chinese_company_with_no_english_alias_has_no_name():
    assert english_company_name("某公司", [("某", "manual")]) is None


def test_a_matched_subject_takes_the_company_name():
    aliases = [("Unimicron", "listed_english_name")]

    assert english_subject("欣興電子", "欣興", aliases) == "Unimicron"


def test_an_unmatched_subject_takes_the_translation_table():
    assert english_subject("台灣", None, []) == "Taiwan"


def test_an_english_subject_is_left_alone():
    assert english_subject("Wiwynn", None, []) == "Wiwynn"
    assert english_subject(None, None, []) is None


def test_a_chinese_subject_with_no_english_is_refused():
    with pytest.raises(ValueError, match="No English"):
        english_subject("某地區", None, [])


def test_every_translation_is_english():
    assert not [value for value in SUBJECT_TRANSLATIONS.values() if has_cjk(value)]
