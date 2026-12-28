"""Seed the names the corpus uses for companies the graph names differently.

    .venv/bin/python -m backend.scripts.seed_company_aliases --dry-run
    .venv/bin/python -m backend.scripts.seed_company_aliases

Two directions. The Chinese corpus writes 台積電 and 美光 for companies the graph
holds in English; its English translation writes Unimicron and Macronix for
companies the graph holds in Chinese (欣興, 旺宏). Both have to resolve, or one
document extracts to different companies depending on which language is read.

Every alias here is checkable without trusting any model. For the Taiwan-listed
companies the ticker already in the companies table does the checking: 2330 is
台積電, 3711 日月光投控, 2308 台達電, 2454 聯發科, 2383 台光電. Micron is US-listed,
so its row cites the Chinese name it trades under instead.

English names are checked the same way: against what the listing says, never
against the translation. The translation is model output, and before review it
named three companies wrongly -- Kaimei for 金山電, KHK-KY for 鈞興-KY, INNOS for
創新服務. LISTED_ENGLISH records, per company, the English short and full names
its listing gives, and an alias is accepted only if it is the short name or the
leading words of the full name. Anything else stops the seed.

The distinction that matters: model output was used to find out which aliases were
missing, and not to supply them. An alias taken from what a model wrote would turn
one extraction mistake into permanent ground truth -- a misspelling recorded once
and trusted thereafter -- and nothing downstream would ever question it.

Idempotent, and refuses to move an alias that already points somewhere else rather
than silently repointing it.
"""

import argparse
from dataclasses import dataclass
from typing import NamedTuple

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models.company import Company
from backend.app.models.company_alias import CompanyAlias
from backend.app.services.graph.entity_resolution import normalize_company_text


@dataclass(frozen=True)
class Alias:
    alias: str
    company: str
    source: str
    note: str


ALIASES = (
    Alias(
        alias="台積電",
        company="TSMC",
        source="ticker_verified",
        note="companies.ticker for TSMC is 2330, which is 台積電 on the Taiwan exchange.",
    ),
    Alias(
        alias="日月光",
        company="ASE",
        source="ticker_verified",
        note="ticker 3711 is 日月光投控; the corpus shortens it to 日月光.",
    ),
    # A subsidiary rather than another name for the same listing, so it has its
    # own source. Without it a held-out label naming 矽品 resolves to nothing.
    Alias(
        alias="矽品",
        company="ASE",
        source="subsidiary",
        note=(
            "矽品精密 (SPIL) has been wholly owned by 日月光投控 (3711) since 2018, "
            "when the holding company was formed; it is no longer listed."
        ),
    ),
    Alias(
        alias="SPIL",
        company="ASE",
        source="subsidiary",
        note="The English translation's name for 矽品; see the entry above.",
    ),
    Alias(
        alias="台達電",
        company="Delta",
        source="ticker_verified",
        note="ticker 2308 is 台達電子.",
    ),
    Alias(
        alias="台達",
        company="Delta",
        source="ticker_verified",
        note="ticker 2308 is 台達電子; the corpus also shortens it to 台達.",
    ),
    Alias(
        alias="聯發科",
        company="MediaTek",
        source="ticker_verified",
        note="ticker 2454 is 聯發科技.",
    ),
    Alias(
        alias="MTK",
        company="MediaTek",
        source="ticker_verified",
        note="ticker 2454 is 聯發科技; MTK is the abbreviation the corpus uses.",
    ),
    Alias(
        alias="台光電",
        company="Elite Material",
        source="ticker_verified",
        note="ticker 2383 is 台光電子材料.",
    ),
    Alias(
        alias="美光",
        company="Micron",
        source="listed_name",
        note=(
            "US-listed, so no Taiwan ticker to check against. 美光 is the name "
            "Micron Technology trades and reports under in Chinese."
        ),
    ),
    # Chinese names the first pass missed. Found by resolving every company
    # mention on both sides of the translation and keeping the ones that
    # resolved in English but not in Chinese.
    Alias(
        alias="金像電",
        company="Gold Circuit",
        source="ticker_verified",
        note="ticker 2368 is 金像電.",
    ),
    Alias(
        alias="緯穎",
        company="Wiwynn",
        source="ticker_verified",
        note="ticker 6669 is 緯穎.",
    ),
    Alias(
        alias="廣達",
        company="Quanta",
        source="ticker_verified",
        note="ticker 2382 is 廣達.",
    ),
    Alias(
        alias="臻鼎",
        company="臻鼎-KY",
        source="ticker_verified",
        note="ticker 4958 is 臻鼎-KY; -KY marks a foreign-registered issuer and "
        "the corpus drops it.",
    ),
    Alias(
        alias="貿聯",
        company="貿聯-KY",
        source="ticker_verified",
        note="ticker 3665 is 貿聯-KY; the corpus drops -KY.",
    ),
    Alias(
        alias="鴻騰",
        company="鴻騰精密",
        source="listed_name",
        note="HKEX 6088, FIT Hon Teng; the corpus shortens its Chinese name to 鴻騰.",
    ),
    Alias(
        alias="三星",
        company="Samsung",
        source="listed_name",
        note=(
            "Samsung Electronics reports in Chinese as 三星電子; the corpus "
            "shortens it to 三星. 三星電機 is SEMCO, a row of its own, and exact "
            "matching keeps the two apart."
        ),
    ),
    Alias(
        alias="英飛凌",
        company="Infineon",
        source="listed_name",
        note="Infineon Technologies' Chinese name is 英飛凌科技.",
    ),
    Alias(
        alias="安世",
        company="Nexperia",
        source="listed_name",
        note="Nexperia's Chinese name is 安世半導體; the corpus shortens it to 安世.",
    ),
    Alias(
        alias="富士康",
        company="鴻海",
        source="company_site",
        note="honhai.com, the site TWSE lists for 2317, names the group 富士康.",
    ),
    # English names no listing rule covers, so each was checked by hand.
    Alias(
        alias="Foxconn",
        company="鴻海",
        source="company_site",
        note=(
            "The listing says HON HAI; honhai.com, the site TWSE lists for 2317, "
            "names the group Foxconn."
        ),
    ),
    Alias(
        alias="Kinwong",
        company="景旺",
        source="listed_name",
        note=(
            "SSE 603228 is Shenzhen Kinwong Electronic Co., Ltd.; Kinwong is the "
            "name after the city."
        ),
    ),
    # Found unresolved among the English extraction's signals (R7). Each is a
    # listed English name with the -KY its Chinese listing carries, a marker of a
    # foreign-registered issuer: the listing rule above reads neither half alone.
    Alias(
        alias="Zhen Ding Technology-KY",
        company="臻鼎-KY",
        source="listed_name",
        note=(
            "MOPS 4958 lists 臻鼎-KY as Zhen Ding Technology Holding Limited; "
            "the English names it with the -KY of its Chinese listing."
        ),
    ),
    Alias(
        alias="BizLink-KY",
        company="貿聯-KY",
        source="listed_name",
        note=(
            "MOPS 3665 lists 貿聯-KY as BizLink Holding Inc. (BHI (BizLink)); "
            "the English names it with the -KY of its Chinese listing."
        ),
    ),
    # Without it the name reads as the Samsung inside it (10.10's company
    # detection takes the longest name it finds).
    Alias(
        alias="Samsung Electro-Mechanics",
        company="SEMCO",
        source="listed_name",
        note=(
            "KRX 009150, Samsung Electro-Mechanics Co., Ltd. (its name_en), "
            "without the Co., Ltd."
        ),
    ),
    # The names week 12's companies have in the signals, where the listing rule does
    # not reach. MOPS gives 環宇-KY its holding company's name, GCS Holdings.
    Alias(
        alias="Global Communication Semiconductors",
        company="環宇-KY",
        source="company_site",
        note=(
            "gcsincorp.com, the site MOPS lists for 4991, names the company Global "
            "Communication Semiconductors, LLC (GCS)."
        ),
    ),
    Alias(
        alias="Global Communication Semiconductors-KY",
        company="環宇-KY",
        source="company_site",
        note="The entry above, with the -KY of its Chinese listing.",
    ),
    Alias(
        alias="GEM Services-KY",
        company="捷敏-KY",
        source="listed_name",
        note=(
            "MOPS 6525 lists 捷敏-KY as GEM Services, Inc; the English names it with "
            "the -KY of its Chinese listing."
        ),
    ),
)


class Listed(NamedTuple):
    """One company's English names as its listing gives them."""

    company: str
    listing: str
    short_name: str
    full_name: str
    aliases: tuple[str, ...]


# The English names the translated corpus uses, with the listing that vouches for
# each. Taiwan rows are MOPS company basic data (公司基本資料), read 2026-12-12, and
# 2026-12-28 for the nine that came in week 12; the others are the exchange's listed
# English name. One row per company, each kept on one line so the table reads as a
# table.
#
# Not here on purpose: AIC. The passive-components seminar also uses AIC for a
# Chinese capacitor maker, so the translation writes 營邦 as AIC Inc., its full
# name, which name_en already resolves.
# fmt: off
LISTED_ENGLISH = (
    Listed("聯電", "MOPS 2303", "UMC", "UNITED MICROELECTRONICS CORP.", ("UMC",)),
    Listed("華通", "MOPS 2313", "COMPEQ", "COMPEQ MANUFACTURING COMPANY LIMITED", ("Compeq",)),
    Listed("國巨", "MOPS 2327", "YAGEO", "YAGEO CORPORATION", ("Yageo",)),
    Listed("旺宏", "MOPS 2337", "Macronix", "MACRONIX INTERNATIONAL CO., LTD.", ("Macronix",)),
    Listed("華邦電", "MOPS 2344", "WEC", "Winbond Electronics Corporation", ("Winbond",)),
    Listed("智邦", "MOPS 2345", "ACCTON", "Accton Technology Corp.", ("Accton",)),
    Listed("順德", "MOPS 2351", "SDI", "SDI CORPORATION", ("SDI",)),
    Listed("瑞昱", "MOPS 2379", "RT", "Realtek Semiconductor Corporation", ("Realtek",)),
    Listed("漢唐", "MOPS 2404", "UIS", "United Integrated Services Co., Ltd.", ("United Integrated Services",)),
    Listed("南亞科", "MOPS 2408", "NTC", "NANYA TECHNOLOGY CORPORATION", ("Nanya Technology",)),
    Listed("超豐", "MOPS 2441", "GTK", "GREATEK ELECTRONICS INC.", ("Greatek Electronics", "Greatek")),
    Listed("全新", "MOPS 2455", "VPEC", "VISUAL PHOTONICS EPITAXY CO., LTD.", ("Visual Photonics Epitaxy", "VPEC")),
    Listed("志聖", "MOPS 2467", "C SUN", "C SUN MFG. LTD.", ("C Sun",)),
    Listed("立隆電", "MOPS 2472", "LELON", "LELON ELECTRONICS CORP.", ("Lelon Electronics", "Lelon")),
    Listed("揚博", "MOPS 2493", "AMPOC", "AMPOC FAR-EAST CO., LTD.", ("Ampoc", "Ampoc Far-East")),
    Listed("奇鋐", "MOPS 3017", "AVC", "Asia Vital Components Co., Ltd.", ("AVC",)),
    Listed("禾伸堂", "MOPS 3026", "HOLY STONE", "HOLY STONE ENTERPRISE CO.,LTD.", ("Holy Stone",)),
    Listed("欣興", "MOPS 3037", "UNIMICRON", "Unimicron Technology Corp.", ("Unimicron",)),
    Listed("聯亞", "MOPS 3081", "LandMark", "LandMark Optoelectronics Corporation", ("LandMark Optoelectronics",)),
    Listed("穩懋", "MOPS 3105", "WIN", "WIN SEMICONDUCTORS CORP.", ("WIN Semiconductors",)),
    Listed("景碩", "MOPS 3189", "KINSUS", "KINSUS INTERCONNECT TECHNOLOGY CORP.", ("Kinsus",)),
    Listed("敘豐", "MOPS 3485", "EF", "ECLAT FOREVER MACHINERY CO.,LTD.", ("Eclat Forever Machinery",)),
    Listed("嘉澤", "MOPS 3533", "LOTES", "LOTES CO., LTD", ("Lotes",)),
    Listed("牧德", "MOPS 3563", "MACHVISION", "MACHVISION,INC", ("Machvision",)),
    Listed("貿聯-KY", "MOPS 3665", "BHI (BizLink)", "BizLink Holding Inc.", ("BizLink",)),
    Listed("德微", "MOPS 3675", "Eris Tech", "Eris Technology Corp.", ("Eris Technology", "Eris")),
    Listed("家登", "MOPS 3680", "Gudeng", "Gudeng Precision Industrial Co., LTD", ("Gudeng Precision",)),
    Listed("新應材", "MOPS 4749", "aemc", "Advanced Echem Materials Company Limited", ("Advanced Echem Materials",)),
    Listed("新盛力", "MOPS 4931", "STL", "STL Technology Co., Ltd.", ("STL Technology", "STL")),
    Listed("臻鼎-KY", "MOPS 4958", "ZDT", "Zhen Ding Technology Holding Limited", ("Zhen Ding",)),
    Listed("環宇-KY", "MOPS 4991", "GCS", "GCS Holdings, Inc.", ("GCS",)),
    Listed("台半", "MOPS 5425", "TSC", "TAIWAN SEMICONDUCTOR CO., LTD.", ("Taiwan Semiconductor",)),
    Listed("亞翔", "MOPS 6139", "L & K", "L & K ENGINEERING CO., LTD.", ("L&K Engineering",)),
    Listed("力成", "MOPS 6239", "PTI", "Powertech Technology Inc.", ("Powertech Technology",)),
    Listed("矽格", "MOPS 6257", "SIGURD", "SIGURD MICROELECTRONICS CORP.", ("Sigurd Microelectronics", "Sigurd")),
    Listed("鈺邦", "MOPS 6449", "APAQ", "APAQ TECHNOLOGY CO.,LTD.", ("APAQ",)),
    Listed("捷敏-KY", "MOPS 6525", "GEM", "GEM Services, Inc", ("GEM Services",)),
    Listed("愛普", "MOPS 6531", "AP Memory", "AP Memory Technology Corporation", ("AP Memory",)),
    Listed("惠特", "MOPS 6706", "FitTech", "FITTECH CO.,LTD", ("FitTech",)),
    Listed("嘉基科技", "MOPS 6715", "Lintes", "Lintes Technology Co., Ltd.", ("Lintes Technology",)),
    Listed("力智", "MOPS 6719", "uPI", "uPI  Semiconductor Corp.", ("uPI Semiconductor", "uPI")),
    Listed("和淞", "MOPS 6826", "TPC", "TAIWAN PURITIC CORP.", ("Taiwan Puritic",)),
    Listed("天虹", "MOPS 6937", "Skytech", "Skytech Inc.", ("Skytech",)),
    Listed("家碩", "MOPS 6953", "GDE", "Gudeng Equipment Co., LTD.", ("Gudeng Equipment",)),
    Listed("博盛半導體", "MOPS 7712", "POTENS", "POTENS SEMICONDUCTOR CORP.", ("Potens Semiconductor",)),
    Listed("政美應用", "MOPS 7853", "CMIt", "CHENG MEI INSTRUMENT TECHNOLOGY CO., LTD.", ("CMIt",)),
    Listed("尖點", "MOPS 8021", "Topoint", "Topoint Technology Co., Ltd.", ("Topoint",)),
    Listed("鈦昇", "MOPS 8027", "E&R", "E&R ENGINEERING CORPORATION", ("E&R Engineering",)),
    Listed("金山電", "MOPS 8042", "CHINSAN", "TAIWAN CHINSAN ELECTRONIC INDUSTRIAL CO., LTD", ("Chinsan",)),
    Listed("富鼎", "MOPS 8261", "APEC", "Advanced Power Electronics Co., Ltd.", ("Advanced Power Electronics",)),
    Listed("金居", "MOPS 8358", "CO-TECH", "CO-TECH DEVELOPMENT CORP.", ("Co-Tech Development",)),
    Listed("滬電", "SZSE 002463", "WUS", "WUS Printed Circuit (Kunshan) Co., Ltd.", ("WUS",)),
    Listed("勝宏", "SZSE 300476", "", "Victory Giant Technology (HuiZhou) Co., Ltd.", ("Victory Giant",)),
    Listed("鴻騰精密", "HKEX 6088", "FIT HON TENG", "FIT Hon Teng Limited", ("FIT Hon Teng",)),
)
# fmt: on


def leads(alias: str, full_name: str) -> bool:
    """Whether alias is the leading words of full_name, ignoring case and spacing.

    "Eris" leads "Eris Technology Corp."; "Eri" does not, because the match has
    to end where a word does. Spacing is ignored because listings and the corpus
    disagree about it: MOPS writes L & K ENGINEERING, the corpus L&K Engineering.
    """

    wanted = normalize_company_text(alias)
    read = ""

    for index, char in enumerate(full_name):
        if char.isspace():
            continue

        read += char.casefold()

        if read == wanted:
            return not full_name[index + 1 : index + 2].isalnum()

        if not wanted.startswith(read):
            return False

    return False


def matches_listing(alias: str, listed: Listed) -> bool:
    """The alias is the listing's short name, or leads its full name."""

    if listed.short_name and normalize_company_text(alias) == normalize_company_text(
        listed.short_name
    ):
        return True

    return leads(alias, listed.full_name)


def listed_english_aliases() -> list[Alias]:
    """LISTED_ENGLISH as aliases, refusing any its listing does not vouch for."""

    aliases = []

    for listed in LISTED_ENGLISH:
        for alias in listed.aliases:
            if not matches_listing(alias, listed):
                raise SystemExit(
                    f"{alias!r} is neither the short name {listed.short_name!r} nor "
                    f"the start of the full name {listed.full_name!r} that "
                    f"{listed.listing} gives. Check it by hand and move it to "
                    "ALIASES with a note, or drop it."
                )

            aliases.append(
                Alias(
                    alias=alias,
                    company=listed.company,
                    source="listed_english_name",
                    note=(
                        f"{listed.listing}: {listed.short_name or '-'} / "
                        f"{listed.full_name}"
                    ),
                )
            )

    return aliases


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed company aliases.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    with SessionLocal() as db:
        companies = {
            company.name: company for company in db.scalars(select(Company)).all()
        }
        existing = {
            alias.normalized_alias: alias
            for alias in db.scalars(select(CompanyAlias)).all()
        }

        created = 0
        skipped = 0

        for entry in (*ALIASES, *listed_english_aliases()):
            company = companies.get(entry.company)

            if company is None:
                raise SystemExit(
                    f"Company {entry.company!r} is not in the graph, so the alias "
                    f"{entry.alias!r} has nothing to point at."
                )

            normalized = normalize_company_text(entry.alias)
            current = existing.get(normalized)

            if current is not None:
                if current.company_id != company.id:
                    raise SystemExit(
                        f"Alias {entry.alias!r} already points at company "
                        f"{current.company_id}, not {company.id}. Repointing an "
                        "alias silently would change what past signals resolved to."
                    )

                skipped += 1
                continue

            print(f"  {entry.alias} -> {entry.company}  [{entry.source}]")

            if not args.dry_run:
                db.add(
                    CompanyAlias(
                        company_id=company.id,
                        alias=entry.alias,
                        normalized_alias=normalized,
                        source=entry.source,
                        note=entry.note,
                    )
                )

            created += 1

        if args.dry_run:
            db.rollback()
            print(f"\ndry run: would create {created}, skip {skipped}")
            return

        db.commit()
        print(f"\ncreated {created}, skipped {skipped}")


if __name__ == "__main__":
    main()
