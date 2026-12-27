"""Seed the extraction golden case set.

    .venv/bin/python -m backend.scripts.seed_golden_cases --dry-run
    .venv/bin/python -m backend.scripts.seed_golden_cases

20 cases over 9 paragraphs of 5 documents. This file is the label set -- there
is no second copy to drift from. The labels were judged once, against
docs/evaluation.md, and are not re-derived here: re-labelling would spend the
most expensive judgement in the project again and would make the new numbers
incomparable with the old ones. `notes` carries the reasoning per case so a label
can be re-checked rather than merely trusted.

Why a paragraph index and an anchor instead of the text itself
    input_text is sliced out of SourceDocument.raw_text at run time, so it is
    guaranteed to be a verbatim substring of the source. Grounding is checked by
    exact substring match, so retyping Chinese punctuation by hand -- one
    half-width comma among full-width ones -- invalidates a case, and it does so
    silently: the failure looks like the model extracting the wrong evidence.
    The anchor asserts the index still points at the paragraph that was labelled,
    so a corpus edit fails loudly here instead of quietly changing what is
    measured.

Why the split is assigned here rather than when it is first reported
    A split chosen after seeing results is not a held-out set. It is frozen at
    seed time, before any extraction runs against it.

    Split by paragraph group, never by case. Cases from one paragraph share an
    input_text, so splitting inside a group would put the same model input on
    both sides. Splitting by document instead would be cleaner still, but all six
    company-null cases sit in documents 20 and 24, so a document-level split
    leaves one side unable to test that behaviour at all.

    Both sides carry company-null, tertiary evidence, indirect evidence,
    capacity_constraint, and a paragraph whose subject is "公司" and can only be
    resolved from the document title. What each side does not carry is recorded
    per group below.

    Ten test cases means one case is worth 10 points. That is coarse, and any
    figure reported from this split has to say so.

Labelling rules that the corpus made necessary, from docs/evaluation.md plus
week-09-5 section 5.1:
    evidence_level  the corpus is all one research house's industry notes, so
                    secondary by default; a paragraph containing 「定錨認為」or
                    「根據定錨研調」is that house's own second-hand reading, so
                    tertiary.
    scope           only signals whose node is in the allowed list, or whose
                    company is in the graph, are labelled. An unlabelled signal
                    raises false_positive_count and does not lower the pass rate.
"""

import argparse
from dataclasses import dataclass

from sqlalchemy import func, select

from backend.app.core.database import SessionLocal
from backend.app.models.company import Company
from backend.app.models.document_segment import DocumentSegment
from backend.app.models.evaluation import EvaluationCase
from backend.app.models.source_document import SourceDocument
from backend.app.models.supply_chain_node import SupplyChainNode
from backend.app.services.documents.document_segmentation_service import (
    DEFAULT_SEGMENTATION_VERSION,
)

CASE_SET = "week11_real_corpus"


@dataclass(frozen=True)
class GoldenSignal:
    """One expected signal. company None is a label, not a missing value."""

    company: str | None
    node: str
    signal_type: str
    sentiment: str
    evidence_level: str
    evidence_directness: str
    salience: str
    notes: str


@dataclass(frozen=True)
class GoldenGroup:
    """One paragraph, and every signal it contains.

    Exhaustive: a signal the paragraph supports but this list omits gets counted
    against the model as a false positive, so an incomplete group is worse than
    no group.
    """

    source_document_id: int
    paragraph_index: int
    anchor: str
    split: str
    signals: tuple[GoldenSignal, ...]


GOLDEN_GROUPS = (
    # --- dev ---------------------------------------------------------------
    GoldenGroup(
        source_document_id=20,
        paragraph_index=30,
        anchor="家登EUV Pod出貨量可望同步成長",
        split="dev",
        signals=(
            GoldenSignal(
                company="家登",
                node="Semiconductor & Advanced Packaging Equipment",
                signal_type="demand_increase",
                sentiment="positive",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                notes=(
                    "原文直述家登 EUV Pod 出貨量可望成長、台南樹谷二期已開始出貨，"
                    "屬設備需求增加且直接描述家登自身。"
                ),
            ),
            GoldenSignal(
                company=None,
                node="Advanced Node",
                signal_type="capacity_expansion",
                sentiment="positive",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                notes=(
                    "兩處描述先進製程產能擴張（台系晶圓代工廠加速擴充、美系 IDM 廠"
                    "產能爬坡）皆未指名個別公司，company 留空；兩處 company/node/"
                    "signal_type 相同，依 distinct rule 合併為一筆。"
                ),
            ),
        ),
    ),
    GoldenGroup(
        source_document_id=20,
        paragraph_index=42,
        anchor="根據定錨研調，近期Intel積極推動",
        split="dev",
        signals=(
            GoldenSignal(
                company="Intel",
                node="Advanced Node",
                signal_type="capacity_expansion",
                sentiment="positive",
                evidence_level="tertiary",
                evidence_directness="direct",
                salience="high",
                notes=(
                    "「Intel 18A」產能爬坡並開發「Intel 14A」，屬先進製程產能擴張。"
                    "段落以「根據定錨研調」開頭，為研究機構二手解讀，故 tertiary。"
                ),
            ),
            GoldenSignal(
                company="家登",
                node="Semiconductor & Advanced Packaging Equipment",
                signal_type="demand_increase",
                sentiment="positive",
                evidence_level="tertiary",
                evidence_directness="indirect",
                salience="medium",
                notes=(
                    "家登供應 High-NA EUV Pod 的需求來自客戶 Intel 的製程推進，"
                    "非直接描述家登自身事件，故 directness 為 indirect。"
                ),
            ),
            GoldenSignal(
                company="鈦昇",
                node="Semiconductor & Advanced Packaging Equipment",
                signal_type="demand_increase",
                sentiment="positive",
                evidence_level="tertiary",
                evidence_directness="indirect",
                salience="medium",
                notes=(
                    "鈦昇拉曼雷射光譜儀 2026 年交付 2 台至實驗線，需求由 Intel 製程"
                    "導入驅動，屬間接證據；僅 2 台且尚未進量產線，salience 為 medium。"
                ),
            ),
        ),
    ),
    GoldenGroup(
        source_document_id=21,
        paragraph_index=38,
        anchor="FY2026年資本支出從250億美元上修至270億美元",
        split="dev",
        signals=(
            GoldenSignal(
                company="Micron",
                node="Memory (DRAM / NAND / NOR)",
                signal_type="capex_increase",
                sentiment="positive",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                notes=(
                    "資本支出由 250 億上修至 270 億美元，為明確的 capex guidance"
                    "上修。段落主詞為「公司」，須由 source metadata 的標題"
                    "「美光(MU)」判定為 Micron。"
                ),
            ),
            GoldenSignal(
                company="Micron",
                node="Memory (DRAM / NAND / NOR)",
                signal_type="capacity_expansion",
                sentiment="positive",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                notes=(
                    "「加速擴充無塵室空間，滿足長期擴產需求」為明確的產能擴張，"
                    "與 capex_increase 是同一公司同一節點的不同 signal_type，"
                    "依 capex 與 capacity 區分規則分開標註。"
                ),
            ),
        ),
    ),
    GoldenGroup(
        source_document_id=24,
        paragraph_index=2,
        anchor="衍生晶圓代工廠、封測廠持續擴充CoWoS先進封裝產能的需求",
        split="test",
        signals=(
            GoldenSignal(
                company=None,
                node="CoWoS / Advanced Packaging",
                signal_type="capacity_expansion",
                sentiment="positive",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                notes=(
                    "原文指出晶圓代工廠、封測廠持續擴充 CoWoS 先進封裝產能，"
                    "未指名個別公司故 company 留空。"
                ),
            ),
            GoldenSignal(
                company=None,
                node="ABF Substrate",
                signal_type="capacity_constraint",
                sentiment="negative",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                notes=(
                    "「載板面積、層數也顯著增加，製造複雜度大幅提高、良率下滑，"
                    "將會耗損更多產能」描述載板端可用產能被侵蝕，屬產能限制。"
                ),
            ),
        ),
    ),
    GoldenGroup(
        source_document_id=24,
        paragraph_index=32,
        anchor="近期Broadcom與Toppan密切合作開發玻璃核心載板",
        split="test",
        signals=(
            GoldenSignal(
                company="Toppan",
                node="ABF Substrate",
                signal_type="capacity_expansion",
                sentiment="positive",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="medium",
                notes=(
                    "Toppan 與 Broadcom 在新加坡合資建立載板廠、2026 年底前建置"
                    "首條玻璃核心載板實驗線，屬新增產線。仍為實驗線而非量產產能，"
                    "salience 標為 medium。"
                ),
            ),
        ),
    ),
    # --- test --------------------------------------------------------------
    GoldenGroup(
        source_document_id=22,
        paragraph_index=22,
        anchor="2026年資本支出將從「與2025年持平」上修至「高於2025年」",
        split="dev",
        signals=(
            GoldenSignal(
                company="Intel",
                node="Advanced Node",
                signal_type="capex_increase",
                sentiment="positive",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                notes=(
                    "2026 年資本支出上修至高於 2025 年、預期超過 200 億美元，"
                    "且 2027 年顯著高於 2026 年，為明確的資本支出增加。"
                ),
            ),
            GoldenSignal(
                company="Intel",
                node="Advanced Node",
                signal_type="capacity_constraint",
                sentiment="negative",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                notes=(
                    "「Granite Rapids 採用「Intel 3」製程，產能供給最為吃緊」"
                    "為現有產能不足，sentiment 為 negative。"
                ),
            ),
            GoldenSignal(
                company="Intel",
                node="Advanced Node",
                signal_type="capacity_expansion",
                sentiment="positive",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                notes=(
                    "「持續擴產「Intel 3」製程，並推動「Intel 18A」製程產能爬坡」"
                    "是對前述產能瓶頸的應對行動，依規則與 capacity_constraint 並存。"
                ),
            ),
        ),
    ),
    GoldenGroup(
        source_document_id=23,
        paragraph_index=34,
        anchor="本季AI半導體業務新增訂單金額超過300億美元",
        split="test",
        signals=(
            GoldenSignal(
                company="Broadcom",
                node="AI Chip Demand",
                signal_type="demand_increase",
                sentiment="positive",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                notes=(
                    "新增訂單超過 300 億美元且維持供不應求，屬訂單與需求成長。"
                    "段落主詞為「公司」，由標題「博通(AVGO)」判定為 Broadcom。"
                ),
            ),
            GoldenSignal(
                company="Broadcom",
                node="AI Chip Demand",
                signal_type="revenue_growth",
                sentiment="positive",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                notes=(
                    "「2026 下半年 AI 半導體業務營收將較去年同期倍增」為營收成長，"
                    "與訂單需求是不同 signal_type，分開標註。"
                ),
            ),
        ),
    ),
    GoldenGroup(
        source_document_id=23,
        paragraph_index=42,
        anchor="接收端EPI Wafer則委外全新代工",
        split="test",
        signals=(
            GoldenSignal(
                company="全新",
                node="Data Center Optical Interconnect",
                signal_type="demand_increase",
                sentiment="positive",
                evidence_level="tertiary",
                evidence_directness="indirect",
                salience="medium",
                notes=(
                    "全新承接接收端 EPI Wafer 代工，需求隨客戶 Broadcom 200G EML"
                    "出貨成長而受惠，屬間接證據。段落含「根據定錨研調」故 tertiary。"
                ),
            ),
            GoldenSignal(
                company="穩懋",
                node="Data Center Optical Interconnect",
                signal_type="demand_increase",
                sentiment="positive",
                evidence_level="tertiary",
                evidence_directness="indirect",
                salience="medium",
                notes=(
                    "穩懋承接晶圓段製程代工，同樣受惠於 Broadcom 出貨成長，"
                    "與全新是不同公司，依 distinct rule 分開標註。"
                ),
            ),
        ),
    ),
    GoldenGroup(
        source_document_id=24,
        paragraph_index=8,
        anchor="現階段載板廠產能皆已滿載",
        split="test",
        signals=(
            GoldenSignal(
                company=None,
                node="ABF Substrate",
                signal_type="capacity_constraint",
                sentiment="negative",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                notes="「載板廠產能皆已滿載」為現有產能不足的明確描述。",
            ),
            GoldenSignal(
                company=None,
                node="ABF Substrate",
                signal_type="capex_increase",
                sentiment="positive",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                notes=(
                    "「陸續上修資本支出」為原文明示的 capex 上修，"
                    "不是由擴產推論而來，符合 docs/evaluation.md 的 capex 判準。"
                ),
            ),
            GoldenSignal(
                company=None,
                node="ABF Substrate",
                signal_type="capacity_expansion",
                sentiment="positive",
                evidence_level="secondary",
                evidence_directness="direct",
                salience="high",
                notes=(
                    "「加速擴產規劃」與上修資本支出是兩個不同 signal_type，"
                    "本段同時提供兩者的明確文字支持。"
                ),
            ),
        ),
    ),
)

FROZEN_SPLITS = ("test",)


def resolve_paragraph(document: SourceDocument, group: GoldenGroup) -> str:
    """The labelled paragraph, or a loud failure.

    Asserting the anchor rather than trusting the index: an edit to raw_text
    shifts every later paragraph, and a silently shifted case measures the model
    against text nobody labelled.
    """

    paragraphs = (document.raw_text or "").split("\n")

    if group.paragraph_index >= len(paragraphs):
        raise ValueError(
            f"Document {group.source_document_id} has {len(paragraphs)} "
            f"paragraphs; index {group.paragraph_index} is out of range."
        )

    paragraph = paragraphs[group.paragraph_index]

    if group.anchor not in paragraph:
        raise ValueError(
            f"Document {group.source_document_id} paragraph "
            f"{group.paragraph_index} no longer contains its anchor "
            f"{group.anchor!r}. The corpus moved under the labels; re-check the "
            "index before seeding, because the labels describe the old text."
        )

    return paragraph


def build_lookup(db) -> tuple[dict[str, int], dict[str, int]]:
    companies = {name: identifier for identifier, name in db.execute(
        select(Company.id, Company.name)
    ).all()}
    nodes = {name: identifier for identifier, name in db.execute(
        select(SupplyChainNode.id, SupplyChainNode.name)
    ).all()}

    return companies, nodes


def check_no_shared_identity_straddles(
    groups: tuple[GoldenGroup, ...] = GOLDEN_GROUPS,
) -> None:
    """Two paragraphs of one document can carry the same signal identity.

    dedupe_signals merges on (company, supply_chain_node, signal_type), which is
    the same key the distinct rule uses, so at document level those two cases are
    one signal. If they sit on opposite sides of the split, a prompt that learns
    to produce that identity improves dev and test together and the held-out
    number is not independent of the development set.

    Two pairs in this set share an identity: d20 p30 with p42 (家登 demand
    increase, once direct and once indirect) and d24 p2 with p8 (an unnamed ABF
    substrate capacity constraint).
    """

    identities: dict[tuple[int, str | None, str, str], set[str]] = {}

    for group in groups:
        for signal in group.signals:
            key = (
                group.source_document_id,
                signal.company,
                signal.node,
                signal.signal_type,
            )
            identities.setdefault(key, set()).add(group.split)

    straddling = {key: splits for key, splits in identities.items() if len(splits) > 1}

    if straddling:
        described = "; ".join(
            f"d{document} {company or 'unnamed'} / {node} / {signal_type}"
            for document, company, node, signal_type in sorted(
                straddling, key=lambda key: (key[0], str(key[1]))
            )
        )

        raise ValueError(
            f"These signal identities appear on both sides of the split: "
            f"{described}. Paragraphs sharing an identity have to stay together, "
            "because the product merges them into one signal."
        )


def check_split_composition(groups: tuple[GoldenGroup, ...] = GOLDEN_GROUPS) -> None:
    """Both sides must contain the behaviours the metric is meant to separate.

    A split where only one side has company-null cases cannot tell whether a
    prompt change fixed that behaviour or merely moved it.
    """

    for split in ("dev", "test"):
        signals = [
            signal
            for group in groups
            if group.split == split
            for signal in group.signals
        ]

        missing = [
            name
            for name, present in (
                ("company=None", any(s.company is None for s in signals)),
                ("tertiary", any(s.evidence_level == "tertiary" for s in signals)),
                ("indirect", any(s.evidence_directness == "indirect" for s in signals)),
                (
                    "capacity_constraint",
                    any(s.signal_type == "capacity_constraint" for s in signals),
                ),
            )
            if not present
        ]

        if missing:
            raise ValueError(
                f"The {split} split contains no {', '.join(missing)} case. "
                "Each side has to exercise every behaviour the seven-field match "
                "is meant to distinguish."
            )


def check_cases_align_with_segments(db, segmentation_version: str) -> None:
    """Every labelled paragraph must be exactly one segment.

    The labels are exhaustive for their unit: a signal the paragraph supports but
    the list omits counts against the model as a false positive. So if a segment
    holds a labelled paragraph plus more text, the extra text's signals become
    false positives and the measurement is wrong in a way nothing else reveals.

    The two currently agree because segmentation chose the same boundaries a human
    did, which is luck rather than design. This turns it into a checked property,
    so a future re-segmentation fails here instead of quietly changing what the
    numbers mean.
    """

    misaligned: list[str] = []

    for group in GOLDEN_GROUPS:
        document = db.get(SourceDocument, group.source_document_id)
        raw_text = document.raw_text or ""
        paragraph = resolve_paragraph(document, group)
        position = raw_text.find(paragraph)

        segment = db.scalar(
            select(DocumentSegment).where(
                DocumentSegment.segmentation_version == segmentation_version,
                DocumentSegment.source_document_id == group.source_document_id,
                DocumentSegment.start_offset <= position,
                DocumentSegment.end_offset > position,
            )
        )

        if segment is None:
            misaligned.append(
                f"d{group.source_document_id}/p{group.paragraph_index} falls in no "
                f"segment of {segmentation_version!r}"
            )
            continue

        segment_text = raw_text[segment.start_offset : segment.end_offset]

        if segment_text.strip() != paragraph.strip():
            misaligned.append(
                f"d{group.source_document_id}/p{group.paragraph_index} is "
                f"{len(paragraph.strip())} characters but segment "
                f"{segment.segment_index} is {len(segment_text.strip())}"
            )

    if misaligned:
        raise ValueError(
            "These labelled paragraphs are not exactly one segment: "
            + "; ".join(misaligned)
            + ". The labels are exhaustive for their unit, so a segment carrying "
            "extra text turns that text's signals into false positives."
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the golden case set.")
    parser.add_argument(
        "--segmentation-version",
        default=DEFAULT_SEGMENTATION_VERSION,
        help="Check the labels line up with this segmentation.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Resolve every paragraph and label, and write nothing.",
    )
    args = parser.parse_args()

    check_split_composition()
    check_no_shared_identity_straddles()

    with SessionLocal() as db:
        check_cases_align_with_segments(db, args.segmentation_version)
        companies, nodes = build_lookup(db)
        # Keyed on the whole label, not on the paragraph: several cases share one
        # paragraph, so a paragraph-level key would skip the remaining signals of
        # a group that was only partly seeded.
        existing = {
            (
                case.source_document_id,
                case.input_text,
                case.expected_company_id,
                case.expected_node_id,
                case.expected_signal_type,
            ): case
            for case in db.scalars(
                select(EvaluationCase).where(EvaluationCase.case_set == CASE_SET)
            ).all()
        }

        created = 0
        skipped = 0
        moved = 0

        for group in GOLDEN_GROUPS:
            document = db.get(SourceDocument, group.source_document_id)

            if document is None:
                raise ValueError(
                    f"Document {group.source_document_id} is not in the database."
                )

            paragraph = resolve_paragraph(document, group)

            for signal in group.signals:
                if signal.company is not None and signal.company not in companies:
                    raise ValueError(
                        f"Company {signal.company!r} is not in the graph. Labels "
                        "name companies rather than ids so a rename fails here "
                        "instead of silently labelling the wrong row."
                    )

                if signal.node not in nodes:
                    raise ValueError(f"Node {signal.node!r} is not in the graph.")

                company_id = (
                    companies[signal.company] if signal.company is not None else None
                )
                identity = (
                    group.source_document_id,
                    paragraph,
                    company_id,
                    nodes[signal.node],
                    signal.signal_type,
                )

                if identity in existing:
                    skipped += 1
                    case = existing[identity]

                    if case.split != group.split:
                        print(
                            f"  split {case.split} -> {group.split} for case {case.id} "
                            f"(d{group.source_document_id}/p{group.paragraph_index})"
                        )
                        case.split = group.split
                        moved += 1

                    continue

                db.add(
                    EvaluationCase(
                        case_set=CASE_SET,
                        split=group.split,
                        source_document_id=group.source_document_id,
                        input_text=paragraph,
                        expected_company_id=company_id,
                        expected_node_id=nodes[signal.node],
                        expected_signal_type=signal.signal_type,
                        expected_sentiment=signal.sentiment,
                        expected_evidence_level=signal.evidence_level,
                        expected_evidence_directness=signal.evidence_directness,
                        expected_salience=signal.salience,
                        notes=signal.notes,
                    )
                )
                created += 1

            print(
                f"d{group.source_document_id}/p{group.paragraph_index} "
                f"[{group.split}] {len(group.signals)} signals, "
                f"{len(paragraph)} chars"
            )

        if args.dry_run:
            db.rollback()
            print(f"\ndry run: would create {created}, skip {skipped}")
            return

        db.commit()

        print(f"\ncreated {created}, skipped {skipped}, split reassigned {moved}")

        for split in ("dev", "test"):
            total = db.scalar(
                select(func.count(EvaluationCase.id)).where(
                    EvaluationCase.case_set == CASE_SET,
                    EvaluationCase.split == split,
                )
            )
            print(f"  {split}: {total} cases, one case is worth {100 / total:.1f} points")


if __name__ == "__main__":
    main()
