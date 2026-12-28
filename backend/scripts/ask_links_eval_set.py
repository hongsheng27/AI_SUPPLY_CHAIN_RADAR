"""The questions of the last test of the graph on Ask, and what they should find.
(docs/learning/week-12-ask-registration.md)

Each question names a company that the graph places at a step, and asks about its
supply relations: the kind of question the graph is meant for. An AI wrote them
from company names and the topic alone. Two AI readers labelled them separately
from all 26 documents, a third settled where they differed, and the user checked
ten. The user's three corrections set a stricter standard, and every other
question was read again by it. All of that came before any search.

A document counts when it answers the question or a part of what was asked. Being
about the company is not enough. The notes are in our own words.

compare_ask_links.py checks a hash of the questions and document numbers, so
changing either one makes the test refuse to run.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class AskLinkCase:
    id: str
    question: str
    # Document id, and which part of the question it answers.
    documents: tuple[tuple[int, str], ...]

    @property
    def expected(self) -> frozenset[int]:
        return frozenset(document_id for document_id, _ in self.documents)


@dataclass(frozen=True)
class DroppedCase:
    id: str
    question: str
    reason: str


ASK_LINK_CASES = (
    AskLinkCase(
        "S02",
        (
            "Which customers lean on Macronix for NOR flash, and would they struggle to "
            "switch if it ran short?"
        ),
        (
            (
                9,
                (
                    "Customer half: AI server buyers drove NOR purchases; also says NOR "
                    "is short with prices rising."
                ),
            ),
            (
                17,
                (
                    "Switching half: names Winbond and GigaDevice as the other two main "
                    "NOR makers."
                ),
            ),
            (
                25,
                (
                    "Customer half: Macronix is the main NOR source on NVIDIA LPU boards "
                    "and beside its network chips."
                ),
            ),
            (
                31,
                (
                    "Switching half: Winbond has its own fabs and over half the expected "
                    "NOR share in Vera Rubin."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S03",
        (
            "Can customers who give up on getting older DRAM from Nanya Technology just "
            "go to Winbond, or are both sold out?"
        ),
        (
            (
                9,
                (
                    "Both-short half: older DRAM stays tight until new Nanya and Winbond "
                    "fabs arrive in 2027."
                ),
            ),
            (
                31,
                (
                    "Both-short half: buyers still report DDR4 shortages; relief waits on "
                    "new capacity at both makers in late 2027."
                ),
            ),
            (
                32,
                (
                    "Nanya supply is tight and DDR4 short; rebalancing depends on new "
                    "lines at both Nanya and Winbond."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S04",
        (
            "Gudeng Precision makes pods for EUV masks, so does its business simply rise "
            "and fall with what TSMC orders?"
        ),
        (
            (
                20,
                (
                    "Partly yes: pods follow Taiwanese foundry expansion, but a US "
                    "chipmaker buys too and memory makers are being added."
                ),
            ),
            (
                22,
                (
                    "Goes against the premise: Gudeng also gains from Intel's expansion "
                    "through High-NA pods."
                ),
            ),
            (
                27,
                (
                    "Foundry spending drives pods, while Chinese, Korean and packaging "
                    "customers and wafer carriers widen the base."
                ),
            ),
            (
                31,
                (
                    "Taiwanese foundries and a US chipmaker both drive pods; packaging "
                    "carriers and other customers add more."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S05",
        (
            "Where does WIN Semiconductors get its epitaxial wafers, and could trouble at "
            "that supplier hold up its output?"
        ),
        (
            (
                8,
                (
                    "WIN has epitaxy capacity of its own and offers it together with "
                    "fabrication and testing."
                ),
            ),
            (
                23,
                (
                    "For Broadcom's receiver parts, epitaxial wafers come from Visual "
                    "Photonics Epitaxy and WIN does the fabrication."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S06",
        (
            "Who buys power supplies for AI server racks from Delta, the cloud companies "
            "directly or the firms that assemble the servers?"
        ),
        (
            (
                13,
                (
                    "Covers Delta's rack power products and its work with server maker "
                    "Wiwynn and other assemblers."
                ),
            ),
            (
                29,
                (
                    "Cloud companies with custom chips adopt Delta's high-voltage power "
                    "first, with NVIDIA platforms following later."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S07",
        (
            "Does Ampoc Far-East make its own machines or mostly resell foreign ones, and "
            "which kinds of factories are its regular customers?"
        ),
        (
            (
                6,
                (
                    "Both halves: 60% of sales are its own equipment, the rest mostly "
                    "distributed goods; names board and substrate customers."
                ),
            ),
            (
                8,
                (
                    "Customer half: circuit board makers, with Ampoc able to win orders "
                    "whichever one expands."
                ),
            ),
            (
                12,
                (
                    "Customer half: sells wet-process machines to expanding board makers, "
                    "two of them named, and to substrate makers."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S08",
        (
            "AP Memory doesn't run its own fab as far as I know, so who makes its chips "
            "and can it always get capacity?"
        ),
        (
            (
                22,
                (
                    "Capacity half only: gives planned silicon capacitor volumes through "
                    "2027, with later growth tied to demand. No foundry named."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S09",
        (
            "Could Quanta miss server deliveries because NVIDIA can't send it enough "
            "GPUs, or is some other part more likely to be late?"
        ),
        (
            (
                19,
                (
                    "Other-part half: names redesigned cooling hardware as what could "
                    "slow Quanta's next rack ramp."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S13",
        (
            "What sort of chip designers still rely on UMC for mature process wafers, and "
            "do they have anywhere else to go?"
        ),
        (
            (
                9,
                (
                    "Both halves: display driver, power, sensor and controller chips; "
                    "rivals leaving mature nodes narrows the alternatives."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S14",
        (
            "Is there anything Intel has to buy from outside suppliers that limits how "
            "many server CPUs it can ship?"
        ),
        (
            (
                22,
                (
                    "Yes: management says tight substrates, glass cloth and memory hold "
                    "back packaging and shipments, besides its own fab limits."
                ),
            ),
            (
                32,
                (
                    "Goes against the premise: puts the limit on Intel's own "
                    "advanced-node capacity, not on a purchased input."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S15",
        (
            "Where does ASE buy the machines for its packaging and testing lines, and do "
            "slow deliveries from those toolmakers ever hold up its new plants?"
        ),
        (
            (
                8,
                (
                    "Supplier half: names two inspection makers and a die-bonding maker "
                    "set to gain from ASE's expansion."
                ),
            ),
            (
                31,
                (
                    "Supplier half: Machvision's wafer inspection machines are already in "
                    "ASE's flip-chip and bumping steps."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S17",
        (
            "Do chip companies that need large FC-BGA substrates see Toppan as a real "
            "alternative to Ibiden, or just as a backup supplier?"
        ),
        (
            (
                12,
                (
                    "Toppan is developing glass-core substrates with Broadcom for a "
                    "coming switch chip."
                ),
            ),
            (
                24,
                (
                    "Broadcom and Toppan share a substrate plant for glass core, while "
                    "NVIDIA tests with Ibiden and Unimicron."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S19",
        (
            "With AI racks moving to higher voltage power, who is Infineon selling its "
            "power chips to and who is it fighting for those orders?"
        ),
        (
            (
                15,
                (
                    "Rival half mainly: Advanced Power Electronics' matching parts are "
                    "replacing Infineon's at many server makers as Infineon runs short."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S20",
        (
            "Whose chips does Sigurd Microelectronics test, and would a slowdown at one "
            "big client leave its testers idle?"
        ),
        (
            (
                16,
                (
                    "Client half: several Marvell products and a Taiwanese mobile chip "
                    "designer's AI chip, with US optical firms in talks."
                ),
            ),
            (
                30,
                (
                    "Both halves: several AI chip and optical clients, new space already "
                    "reserved, and capacity rather than demand is the limit."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S23",
        (
            "Lelon Electronics makes aluminium capacitors, but do any power supply or "
            "server makers in the AI business really buy from them?"
        ),
        (
            (
                14,
                (
                    "Yes on NVIDIA server and power boards; still being qualified at "
                    "power supply maker Lite-On."
                ),
            ),
            (
                17,
                (
                    "Yes: all six large capacitors on a Delta voltage conversion board "
                    "came from Lelon."
                ),
            ),
            (
                19,
                (
                    "Power supply half: Taiwanese makers are qualifying and starting to "
                    "ship, with Lelon named among those to watch."
                ),
            ),
            (
                25,
                (
                    "Server half: Lelon is one of two main capacitor sources on NVIDIA's "
                    "LPU boards."
                ),
            ),
            (
                27,
                (
                    "Server half: Lelon negotiates quarterly prices with Taiwanese server "
                    "assemblers, so they are buyers."
                ),
            ),
            (
                30,
                (
                    "Power supply half: large capacitors are being developed with "
                    "Lite-On, with adoption expected but not yet made."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S25",
        (
            "For AI racks, which parts does Foxconn make itself and which ones does it "
            "still have to wait on outside suppliers for?"
        ),
        (
            (
                13,
                (
                    "Own-parts half: Foxconn showed its own tray cooling modules and is a "
                    "qualified manifold supplier."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S26",
        (
            "As AI servers switch to liquid cooling, which server makers or cloud "
            "companies are ordering cold plates from AVC?"
        ),
        (
            (
                8,
                (
                    "Server-maker part: AVC is expected to gain from cold plates in AMD "
                    "racks built by Wiwynn, Jabil and Flextronics."
                ),
            ),
            (
                13,
                (
                    "Cloud part: names Google and Amazon among AVC's custom-chip "
                    "customers."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S27",
        (
            "Are chipmakers waiting in line for machines from ASML, and does that waiting "
            "slow down anyone's new fab?"
        ),
        (
            (
                20,
                (
                    "Queue half: EUV output is nearly sold out through 2027 and many 2028 "
                    "orders are in. Nothing on fab delays."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S28",
        (
            "Besides Broadcom, who else does Google rely on to get its TPUs designed, "
            "built and put into servers?"
        ),
        (
            (
                6,
                (
                    "Build part: Victory Giant and Zhen Ding supply boards or substrates "
                    "for TPU generations."
                ),
            ),
            (
                12,
                (
                    "Design and packaging parts: MediaTek's TPU versions, one using Intel "
                    "packaging and another TSMC stacking."
                ),
            ),
            (
                17,
                (
                    "Packaging part: explains why Google had MediaTek use Intel's "
                    "packaging rather than TSMC's."
                ),
            ),
            (
                22,
                (
                    "Design and packaging parts: MediaTek handles input-output die design "
                    "and packaging services, testing with Intel."
                ),
            ),
            (
                24,
                (
                    "Design part: MediaTek is developing a TPU with Google that may use "
                    "bridge packaging."
                ),
            ),
            (
                32,
                (
                    "Packaging part: states that Google's coming TPU adopts Intel's "
                    "packaging."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S29",
        (
            "Can anyone tell me which power semiconductor companies send their chips to "
            "GEM Services for packaging, and whether it leans on just one of them?"
        ),
        (
            (
                15,
                (
                    "Both halves: names Advanced Power Electronics and Sinopower, plus "
                    "overseas chipmakers, so more than one customer."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S30",
        (
            "Could a shortage of indium phosphide wafers from AXT keep Lumentum from "
            "making enough lasers for its customers?"
        ),
        (
            (
                9,
                (
                    "AXT half: shipments hinge on Chinese export approval; also shows "
                    "Lumentum developing lasers on another material."
                ),
            ),
            (
                16,
                (
                    "Lumentum half: its laser shortage is widening, high-power lasers use "
                    "more indium phosphide, and one design avoids it."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S31",
        (
            "Every time a chipmaker puts up a new fab, does Taiwan Puritic get the gas "
            "and chemical piping work, or do rivals usually win it?"
        ),
        (
            (
                11,
                (
                    "Puritic nearly monopolises gas systems at its main foundry client, "
                    "bids for memory fabs, and does little chemical work."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S32",
        (
            "Do L&K Engineering and United Integrated Services end up bidding for the "
            "same cleanroom projects, and who are the clients handing them out?"
        ),
        (
            (
                11,
                (
                    "Both halves: TSMC overflow reaches L&K, and a Micron job expected "
                    "for L&K went to United Integrated."
                ),
            ),
            (
                28,
                (
                    "Client half: United Integrated's work comes from a Taiwanese foundry "
                    "and a US memory maker's Taiwan fab."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S33",
        (
            "I came across Eclat Forever Machinery as an equipment maker. Which chip or "
            "packaging companies are actually placing orders with it?"
        ),
        (
            (
                12,
                (
                    "Main wet-process supplier for bridge-type substrates, with Taiwanese "
                    "and Japanese customers and full capacity."
                ),
            ),
            (
                22,
                (
                    "Intel specifies Eclat's wet-process tools for its bridge packaging "
                    "substrate lines."
                ),
            ),
            (
                24,
                (
                    "Substrate makers building Intel-type bridge lines must use Eclat's "
                    "wet-process tools."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S35",
        (
            "AMD needs a lot of substrates. Is AT&S one of the companies it buys from, "
            "and is another supplier ready to step in?"
        ),
        (
            (
                29,
                (
                    "Both halves: AT&S says it has AMD orders; Unimicron and Ibiden are "
                    "expanding, Ibiden opening a plant to more customers."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S36",
        (
            "Does Nexperia package its own diodes and transistors, or does it rely on "
            "outside assembly companies to finish them?"
        ),
        (
            (
                15,
                (
                    "Nexperia mostly assembles and tests in its own plants; rivals taking "
                    "its orders are the ones outsourcing."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S37",
        (
            "Who uses the laser and plasma machines from E&R Engineering, and would "
            "orders dry up if packaging companies stopped expanding?"
        ),
        (
            (
                20,
                (
                    "Intel's next process will use E&R's spectrometers, so demand is not "
                    "only from packaging firms."
                ),
            ),
            (
                22,
                (
                    "Intel is a customer for inspection tools, and its packaging "
                    "expansion could add laser and plasma orders."
                ),
            ),
            (
                24,
                (
                    "E&R's lasers serve glass-core substrate projects and downstream "
                    "steps at substrate makers."
                ),
            ),
            (
                32,
                (
                    "Orders come from Chinese and Taiwanese packaging firms, with Intel "
                    "packaging and glass substrates as further drivers."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S38",
        (
            "Now that MediaTek is designing AI chips for cloud customers, who does it "
            "depend on to get them manufactured and packaged?"
        ),
        (
            (
                12,
                (
                    "MediaTek's TPU work uses Intel packaging for one chip and TSMC "
                    "stacking for a later one."
                ),
            ),
            (
                17,
                (
                    "Explains that MediaTek uses Intel's packaging at Google's request "
                    "because TSMC capacity and size fall short."
                ),
            ),
            (
                22,
                (
                    "MediaTek is testing Intel's packaging and gets silicon capacitors "
                    "from AP Memory."
                ),
            ),
            (
                24,
                (
                    "MediaTek's TPU may use bridge packaging on substrate lines whose "
                    "equipment Intel specifies."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S39",
        (
            "Is Eris Technology mostly working for one larger diode company, or does it "
            "sell its parts to lots of different buyers?"
        ),
        (
            (
                15,
                (
                    "Orders come largely through parent Diodes, but it also reaches cloud "
                    "and Taiwanese power supply customers."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S40",
        (
            "Does Global Communication Semiconductors compete with WIN Semiconductors for "
            "the same customers, or do they each serve different kinds of chip designers?"
        ),
        (
            (
                8,
                (
                    "WIN's side: a US phone customer, satellite and base station work, "
                    "and a growing optical business."
                ),
            ),
            (
                16,
                (
                    "Both sides: both make optical receiver chips from overflow orders, "
                    "while GCS adds lasers and cuts radio-frequency work."
                ),
            ),
            (
                23,
                (
                    "WIN's side: it fabricates receiver chips tied to Broadcom's optical "
                    "business."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S41",
        (
            "Of all the suppliers behind TSMC, which would be hardest to replace if they "
            "couldn't keep up with its advanced packaging expansion?"
        ),
        (
            (
                12,
                (
                    "Points to polishing as a key bottleneck and to foreign toolmakers' "
                    "hold on metal deposition at TSMC."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S42",
        (
            "How do Broadcom and NVIDIA share out the same limited packaging capacity, "
            "and who loses when there isn't enough to go around?"
        ),
        (
            (
                17,
                (
                    "Who-loses half: NVIDIA alone could absorb TSMC's early panel output, "
                    "leaving Google to use Intel. Broadcom's share is not covered."
                ),
            ),
        ),
    ),
    AskLinkCase(
        "S43",
        (
            "When an AI server maker can't get enough boards from Victory Giant, would it "
            "turn to WUS or to someone else?"
        ),
        (
            (
                8,
                (
                    "Someone-else part: lost orders must pass to another board maker; "
                    "Zhen Ding already makes the same NVIDIA boards."
                ),
            ),
            (
                32,
                (
                    "Direct answer: when Victory Giant slipped, NVIDIA gave the work to "
                    "two Taiwanese makers; a third is still qualifying."
                ),
            ),
        ),
    ),
)

# Left out before any search, because no document answers them.
DROPPED = (
    DroppedCase(
        "S01",
        (
            "When glass cloth gets tight, does Elite Material still get enough of it to "
            "keep its board-making customers supplied?"
        ),
        "its document was removed in the recheck",
    ),
    DroppedCase(
        "S10",
        (
            "Is Micron up against SK Hynix for the same packaging tools and materials "
            "when both are trying to make more HBM?"
        ),
        "no document answers it",
    ),
    DroppedCase(
        "S11",
        (
            "When Microsoft raises its data centre spending, which of its hardware "
            "suppliers feel it first?"
        ),
        "its document was removed in the recheck",
    ),
    DroppedCase(
        "S12",
        (
            "Is anyone in the AI server world actually dependent on Panasonic for circuit "
            "board materials, and could they replace it easily?"
        ),
        "no document answers it",
    ),
    DroppedCase(
        "S16",
        (
            "Which server or switch makers buy boards from Gold Circuit, and are any of "
            "them big enough to hurt it by leaving?"
        ),
        "no document answers it",
    ),
    DroppedCase(
        "S18",
        (
            "Which chip companies buy their substrates from Nan Ya PCB, and is it chasing "
            "the same customers as Unimicron and Kinsus?"
        ),
        "no document answers it",
    ),
    DroppedCase(
        "S21",
        (
            "Does Qualcomm have to queue behind AI chip companies for advanced wafers at "
            "TSMC, or does it still get what it needs?"
        ),
        "no document answers it",
    ),
    DroppedCase(
        "S22",
        (
            "Who has been buying HBM from Samsung lately, and are those customers only "
            "there because they can't get enough elsewhere?"
        ),
        "its document was removed in the recheck",
    ),
    DroppedCase(
        "S24",
        (
            "If SK Hynix had a production problem, how badly would NVIDIA be stuck for "
            "memory on its AI accelerators?"
        ),
        "no document answers it",
    ),
    DroppedCase(
        "S34",
        (
            "If Micron kept more of its packaging and testing in house, would Powertech "
            "Technology lose a big part of its work?"
        ),
        "no document answers it",
    ),
    DroppedCase(
        "S44",
        (
            "Who ends up buying the cables and power harnesses that BizLink makes for AI "
            "racks, and does it have much competition there?"
        ),
        "its document was removed in the recheck",
    ),
)
