"""The 30 held-out retrieval questions in English, for the English corpus (R8).

`retrieval_eval_set.py` holds the questions in Chinese, measured against the
Chinese corpus in 9.7. Since R5 the product reads the English translation, so
that measurement no longer describes it. These are the same 30 questions, same
ids, translated faithfully -- including the author's own mistakes, such as
calling Ampoc a Chinese PCB maker or Lintes Technology a cleanroom contractor,
because a blind author's misconceptions are part of what the set tests.

Labels:

    carried over   The translation is line-aligned with the Chinese (R5), so a
                   document that answered a question in Chinese answers it in
                   English. Every Chinese label is kept.
    removed        d7, a weekly-report fragment with no English version, left
                   the corpus in R5. Only H21 expected it.
    added          The pool grew from 20 documents to 26: d25-d32 are new and
                   d6 became the full company report. Each of those nine was
                   checked for every question by searching the named companies
                   and the topic, then reading the passages, using the same
                   standard as the Chinese labels: a document counts when it
                   discusses the named companies' relevant business or answers
                   part of the question, not when it merely mentions a name.

All label changes were made before any English retrieval ran. The rationale
below records only what changed; the reasons for the carried-over labels live
in `retrieval_eval_set.py`.

The pool also changed in size, so a figure measured here is a new measurement
on a new corpus, not a reproduction of the 9.7 result.
"""

import re

from backend.scripts.import_translated_corpus import ENGLISH_FILES
from backend.scripts.retrieval_eval_set import (
    QUERY_TYPES,
    RETRIEVAL_CASES,
    RetrievalCase,
)

UNCHANGED = "Unchanged from the Chinese label; no document added since 9.7 answers it."
CJK = re.compile(r"[㐀-鿿]")


def _case(
    case_id: str,
    query: str,
    expected: tuple[int, ...],
    query_type: str,
    rationale: str = UNCHANGED,
) -> RetrievalCase:
    return RetrievalCase(
        id=case_id,
        query=query,
        expected_document_ids=expected,
        query_type=query_type,
        split="holdout",
        provenance="corpus_blind",
        rationale=rationale,
    )


HOLDOUT_CASES_EN = [
    _case(
        "H01",
        "TSMC's advanced packaging, CoWoS - I keep hearing capacity is tight. Does the "
        "report say where exactly it's stuck: not enough equipment, or not enough "
        "people? And could this drag on TSMC winning orders?",
        (12, 24),
        "cross_document",
    ),
    _case(
        "H02",
        "I heard on the radio that HBM is in huge demand and SK Hynix and Samsung are "
        "fighting over it. Does the report compare which of the two has the edge? And "
        "do Taiwanese players like Nanya Technology have a shot at a piece of it?",
        (9, 21, 25, 32),
        "cross_document",
        "Added d25: the Computex report gives SK Hynix's HBM4 and HBM4E specs and its "
        "move from MR-MUF toward hybrid bonding. Added d32: Nanya's update notes its "
        "customized HBM work through wafer-on-wafer stacking.",
    ),
    _case(
        "H03",
        "Unimicron and Nan Ya PCB, the two ABF substrate makers - how does the report "
        "see them now? Will the boom from the pandemic-era shortage come back, or is "
        "there overcapacity?",
        (24, 12, 6, 28, 29),
        "cross_document",
        "Added d6: Ibiden and Unimicron are full and expand in 2027-2028. Added d28: "
        "Unimicron's update reports substrate lines close to full and higher guidance. "
        "Added d29: expects a substrate expansion cycle and flags a possible ABF film "
        "shortage.",
    ),
    _case(
        "H04",
        "The news says Intel is struggling. Does the report say how Intel's advanced "
        "process is actually progressing, and whether its gap with TSMC has narrowed at "
        "all?",
        (22,),
        "lexical",
    ),
    _case(
        "H05",
        "PCB and CCL makers like Tripod and EMC - are they benefiting just because AI "
        "server specs went up? Does the report lay out that logic?",
        (9, 25),
        "lexical",
        "Added d25: Elite Material's M9-Q laminate qualified for the Kyber midplane, a "
        "benefit that comes from the spec upgrade.",
    ),
    _case(
        "H06",
        "Powertech and ASE are both in packaging and testing. With CoWoS and advanced "
        "packaging this hot, what role do the two play - are they grabbing a share of "
        "it, or is TSMC keeping it all to itself?",
        (12, 9),
        "cross_document",
    ),
    _case(
        "H07",
        "I hear the cooling companies AVC and AIC have been hot lately because AI "
        "servers run so hot they need liquid cooling. Does the report actually describe "
        "this shift concretely, or is it just a story?",
        (13,),
        "lexical",
    ),
    _case(
        "H08",
        "Foxconn has jumped into AI servers too. Compared with established ODMs like "
        "Quanta and Wiwynn, how does the report see Foxconn as the newcomer?",
        (19,),
        "lexical",
    ),
    _case(
        "H09",
        "Gudeng makes the carriers for EUV - sounds niche but very profitable. Does the "
        "report say whether its relationship with ASML is stable, or whether its orders "
        "could get choked off?",
        (20, 27, 31),
        "lexical",
        "Added d27 and d31: both tie Gudeng Precision's EUV Pod shipments to foundries' "
        "advanced-node build-out, the same content d20 was labelled for.",
    ),
    _case(
        "H10",
        "The CoWoS interposer capacity keeps being called the bottleneck, but I've built "
        "factories - once the building is up, it's up. Why can't TSMC ramp CoWoS "
        "capacity as fast as putting up a new building? Does the report explain whether "
        "it's equipment lead times or that process yield just can't ramp quickly?",
        (12, 17),
        "cross_document",
    ),
    _case(
        "H11",
        "For Unimicron and Nan Ya PCB's ABF substrates, does the report say the ABF "
        "material itself is in short supply, or is the bottleneck actually the "
        "substrate makers' own capacity and yield, not the raw material?",
        (24, 12, 6, 28, 29),
        "cross_document",
        "Added d29: Ajinomoto raising ABF film prices and expanding film capacity, the "
        "material side. Added d6 and d28: substrate makers at or close to full "
        "capacity, the capacity side.",
    ),
    _case(
        "H12",
        "I've never understood why AI server racks have to go to liquid cooling - aren't "
        "air-cooled heat sinks and fans already mature technology? What part does AVC "
        "make in liquid cooling, quick disconnects or cold plates?",
        (13,),
        "semantic",
    ),
    _case(
        "H13",
        "Power companies like Delta and uPI - in an AI rack, are they responsible for "
        "the stage converting utility power to DC, or for the step-down inside the "
        "rack? With rack power going from 480V straight to the chip, does the report "
        "discuss the conversion losses along the way?",
        (13, 15, 29),
        "cross_document",
        "Added d29: Delta's update covers the move to +-400V and 800V HVDC, and the same "
        "report covers a MOSFET for the 800V-to-50V step.",
    ),
    _case(
        "H14",
        "Do cleanroom engineering companies like L&K Engineering and Lintes Technology "
        "get analysis showing that the real schedule bottleneck in TSMC's fab expansion "
        "is not the equipment but the cleanroom civil and MEP work? I've built "
        "factories, and I know cleanroom HVAC and piping take longer than installing "
        "the tools.",
        (11, 28, 32),
        "lexical",
        "Added d28: United Integrated Services' backlog grew as the foundry sped up "
        "cleanroom building to clear advanced-node bottlenecks. Added d32: TSMC's "
        "advanced-node expansion is held back by cleanroom space.",
    ),
    _case(
        "H15",
        "Do PCB wet-process equipment makers like Machvision do inspection or actual "
        "etching tools? I don't really get why a fairly mature industry like PCB would "
        "still have equipment bottlenecks - is it because AI server boards have "
        "exploded in layer count and old equipment simply can't drill holes through "
        "that many layers?",
        (12, 31),
        "lexical",
        "Added d31: its Machvision coverage describes an mSAP inspection supplier to "
        "PCB makers.",
    ),
    _case(
        "H16",
        "What role do second- and third-tier foundries like UMC play in the AI supply "
        "chain - making power management ICs or analog ICs as supporting chips, or are "
        "they completely outside AI? Does the report force a link between mature "
        "processes and AI demand?",
        (9, 17),
        "cross_document",
    ),
    _case(
        "H17",
        "I'm curious why MLCC usage from Yageo, Holy Stone and the like has surged on AI "
        "server boards. Is it because current spikes need more capacitors to stabilize "
        "voltage, or simply because the boards got bigger so there are more pieces? Is "
        "it an electrical issue or just a size issue?",
        (14,),
        "semantic",
    ),
    _case(
        "H18",
        "On Lumentum's role in optical interconnect inside data centers, does the "
        "report explain why copper cables are no longer enough between racks - is it "
        "the physical limit of signal attenuation, or purely a bandwidth demand "
        "problem?",
        (16,),
        "lexical",
    ),
    _case(
        "H19",
        "For a power company like Delta, on the solid-state transformer or HVDC route in "
        "GPU racks, does the report say whether this means redesigning the whole data "
        "center's power system, rather than just swapping in a new power supply?",
        (13, 29),
        "semantic",
        "Added d29: Delta's update calls the HVDC transition a major upgrade of data "
        "center power architecture.",
    ),
    _case(
        "H20",
        "I'd like to know where GaAs foundries like WIN Semiconductors and Skytech sit "
        "in the AI supply chain - epitaxy for the lasers in AI server optical "
        "communications, or for other RF components? Do they have any direct "
        "connection to data centers at all?",
        (16, 12, 28),
        "cross_document",
        "Added d28: Skytech's update describes its equipment lines, the same ground d12 "
        "was labelled for.",
    ),
    _case(
        "H21",
        "Compared with Taiwanese makers like Tripod and Gold Circuit Electronics, does "
        "the report analyze whether Chinese PCB makers such as Ampoc, Victory Giant and "
        "Kinwong can reach the same layer counts and hole precision on AI server "
        "boards, or whether advanced AI boards are still held by Taiwanese makers for "
        "now?",
        (12, 32),
        "cross_document",
        "Removed d7: it has no English version and left the corpus. Added d32: NVIDIA "
        "moved Vera Rubin board orders away from Victory Giant to Unimicron and Zhen "
        "Ding.",
    ),
    _case(
        "H22",
        "I want to check how the report positions Unimicron and Nan Ya PCB in ABF "
        "substrates - is the difference between the two about capacity scale, or about "
        "yield and technology generation?",
        (17, 12),
        "cross_document",
    ),
    _case(
        "H23",
        "On liquid cooling: if the report says both AVC and Delta benefit, how does it "
        "separate their roles - one does thermal modules and one does power, or is "
        "there overlap?",
        (13,),
        "semantic",
    ),
    _case(
        "H24",
        "How does the report explain the pass-through between PCB and CCL - would price "
        "increases or shortages at an upstream materials maker like EMC directly hold "
        "up the shipment pace of downstream PCB makers like Tripod and Gold Circuit "
        "Electronics?",
        (9,),
        "semantic",
    ),
    _case(
        "H25",
        "If power consumption keeps rising on NVIDIA's next-generation platform, does "
        "the report's discussion of the power chain - Delta, uPI, STL Technology - "
        "focus on efficiency gains in power semiconductors, or on a shift in the whole "
        "power architecture?",
        (13, 15, 29, 32),
        "cross_document",
        "Added d29: covers uPI and Delta's HVDC architecture shift. Added d32: STL "
        "Technology's update covers BBUs for +-400VDC and 800V HVDC power racks.",
    ),
    _case(
        "H26",
        "For OSATs like Powertech and Greatek, how does the report position them in "
        "this advanced packaging wave - completely shut out of high-end packaging like "
        "CoWoS, or do they get a part, such as testing?",
        (12, 9, 32),
        "cross_document",
        "Added d32: Greatek's update describes its shift to QFN and flip-chip, AI "
        "server PMIC orders and the onsemi plant purchase.",
    ),
    _case(
        "H27",
        "I want to check how the report describes the link between HDI and flexible "
        "board makers like Compeq and Zhen Ding Technology-KY and the AI server main "
        "line - do they get more from server orders themselves, or mostly from the "
        "smartphone and consumer electronics line?",
        (12, 9, 6, 32),
        "cross_document",
        "Added d6 and d32: Zhen Ding entering AI server motherboard supply chains and "
        "taking over Vera Rubin board orders.",
    ),
    _case(
        "H28",
        "For a semiconductor carrier and FOUP maker like Gudeng, does the report "
        "classify it under advanced packaging or advanced process, and what's the "
        "logic?",
        (20, 27, 31),
        "semantic",
        "Added d27 and d31: both tie Gudeng Precision's EUV Pods to advanced-node fabs "
        "and also report CoWoS carriers for OSATs, so they cover both lines.",
    ),
    _case(
        "H29",
        "How does the report view compound semiconductor makers like WIN "
        "Semiconductors - how does their role in this AI wave differ from the logic of "
        "pure-silicon players like TSMC and UMC?",
        (16,),
        "semantic",
    ),
    _case(
        "H30",
        "For equipment makers like Fittech and Machvision, when the report talks about "
        "advanced packaging equipment demand, does it position them as inspection "
        "gatekeepers for CoWoS yield, or more in the process itself, like bonding?",
        (12, 31),
        "semantic",
        "Added d31: its Machvision coverage places it in wafer inspection at flip-chip "
        "and bumping steps.",
    ),
]

ENGLISH_DOCUMENT_IDS = frozenset(ENGLISH_FILES)


def check_cases(cases: list[RetrievalCase], chinese: list[RetrievalCase]) -> None:
    """Refuse a set that drifted from the Chinese one it translates."""

    chinese_by_id = {case.id: case for case in chinese if case.split == "holdout"}

    if [case.id for case in cases] != list(chinese_by_id):
        raise ValueError(
            "The English set must hold exactly the Chinese holdout ids, in order."
        )

    for case in cases:
        if CJK.search(case.query):
            raise ValueError(f"{case.id} still contains Chinese.")

        if case.query_type != chinese_by_id[case.id].query_type:
            raise ValueError(f"{case.id} changed its query type in translation.")

        if case.query_type not in QUERY_TYPES:
            raise ValueError(f"{case.id} has unknown query_type {case.query_type!r}.")

        if not case.expected_document_ids:
            raise ValueError(f"{case.id} expects no document.")

        if len(set(case.expected_document_ids)) != len(case.expected_document_ids):
            raise ValueError(f"{case.id} repeats an expected document.")

        missing = set(case.expected_document_ids) - ENGLISH_DOCUMENT_IDS
        if missing:
            raise ValueError(
                f"{case.id} expects documents {sorted(missing)} that are not in the "
                "English corpus; recall on it could never reach 1."
            )

        dropped = set(chinese_by_id[case.id].expected_document_ids) - set(
            case.expected_document_ids
        )
        if dropped - (
            set(chinese_by_id[case.id].expected_document_ids) - ENGLISH_DOCUMENT_IDS
        ):
            raise ValueError(
                f"{case.id} dropped {sorted(dropped)}, which the English corpus still "
                "holds. A translation does not change what a document answers."
            )

        if case.rationale != UNCHANGED and not case.rationale.strip():
            raise ValueError(f"{case.id} records no rationale.")

        if case.expected_document_ids != chinese_by_id[
            case.id
        ].expected_document_ids and (case.rationale == UNCHANGED):
            raise ValueError(f"{case.id} changed its labels without saying why.")


check_cases(HOLDOUT_CASES_EN, RETRIEVAL_CASES)
