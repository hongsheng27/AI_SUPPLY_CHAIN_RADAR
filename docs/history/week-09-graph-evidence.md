# Week 9 Canonical Graph Evidence Notes

## Status and decision

This is a temporary human-readable evidence register for the Week 9 graph review.

- `Company`, `SupplyChainNode`, `CompanyNodeExposure`, and
  `SupplyChainNodeRelation` form a human-maintained canonical graph.
- `ExtractedSignal` does not automatically create or modify canonical graph edges.
- Adding a new corpus document does not require adding another copy of an existing
  graph edge.
- The register keeps one representative source per reviewed edge; it is not an
  accumulating list of every document that supports the same edge.
- Week 9 database attachment of `source_document_id` and `evidence_text` is
  deliberately deferred so the batch-ingestion lesson can continue.
- Until that deferred work is completed, this note is an audit aid, not a claim
  that the database edge itself is already source-backed.
- The authoritative data-model requirement has not been removed. If the product
  later decides that curated graph edges do not require database source backing,
  the data model must be updated explicitly before implementing that policy.

## Representative source documents

| Local ID | Title | Published | Stable source |
|---|---|---|---|
| Source #8 | 台股產業週報 2026-7-26 | 2026-07-26 | https://investanchors.com/user/vip_contents/17845464411601 |
| Source #9 | 台股產業週報 2026-8-2 | 2026-08-02 | https://investanchors.com/user/vip_contents/17851423381603 |
| Source #10 | 2026年線上產業分享會-01-總經 | — | — |
| Source #11 | 2026年線上產業分享會-02-廠務 | — | — |
| Source #12 | 2026年線上產業分享會-03-先進封裝 | — | — |
| Source #13 | 2026年線上產業分享會-04-電源架構 | — | — |
| Source #14 | 2026年線上產業分享會-05-被動元件 | — | — |
| Source #15 | 2026年線上產業分享會-06-功率元件 | — | — |
| Source #16 | 2026年線上產業分享會-07-光通訊 | — | — |
| Source #17 | 2026年線上產業分享會-08-QA | — | — |
| Source #19 | 台灣景氣燈號與領先、同時指標 2026-06 | — | — |
| Source #20 | 艾斯摩爾(ASML)：財報電話會議摘要 | — | — |
| Source #21 | 美光(MU)：財報電話會議摘要 | — | — |
| Source #22 | 英特爾(INTC)：財報電話會議摘要 | — | — |
| Source #23 | 博通(AVGO)：財報電話會議摘要 | — | — |
| Source #24 | 載板產業將在2026~2028年進入擴產循環 | — | — |
| Source #26 | Computex 2026 Special Report 2 - AMD MI450 Helios Rack | — | — |
| Source #27 | 台股產業週報 2026-6-7 | 2026-06-07 | — |
| Source #28 | 台股產業週報 2026-6-14 | 2026-06-14 | — |
| Source #29 | 台股產業週報 2026-6-21 | 2026-06-21 | — |
| Source #30 | 台股產業週報 2026-6-28 | 2026-06-28 | — |
| Source #31 | 台股產業週報 2026-7-5 | 2026-07-05 | — |

The local numeric ID is included only as a convenience for the current database.
The title, published date, and source URL are the portable identity. Any future
database attachment must select an exact excerpt from the stored
`SourceDocument.raw_text`; canonical seed code does not store corpus excerpts.

## Reviewed company-to-node exposures

| Company | Canonical node | Representative source |
|---|---|---|
| AMD | AI Chip Demand | Source #8 |
| TSMC | Advanced Node | Source #9 |
| TSMC | CoWoS / Advanced Packaging | Source #8 |
| ASE | CoWoS / Advanced Packaging | Source #8 |
| ASE | Semiconductor Packaging & Testing (OSAT) | Source #9 |
| Wiwynn | AI Server ODM | Source #8 |
| 奇鋐 | Power / Cooling | Source #8 |
| Qualcomm | AI Chip Demand | Source #9 |
| 欣興 | ABF Substrate | Source #9 |
| 欣興 | PCB / CCL | Source #9 |
| Delta | Power / Cooling | Source #9 |
| Elite Material | PCB / CCL | Source #9 |
| 臻鼎-KY | PCB / CCL | Source #8 |
| 揚博 | PCB Wet Process Equipment | Source #8 |
| SK Hynix | Memory (DRAM / NAND / NOR) | Source #9 |
| SK Hynix | HBM | Source #9 |
| Samsung | Memory (DRAM / NAND / NOR) | Source #9 |
| Samsung | HBM | Source #9 |
| 南亞科 | Memory (DRAM / NAND / NOR) | Source #9 |
| 旺宏 | Memory (DRAM / NAND / NOR) | Source #9 |
| 國巨 | Passive Components / MLCC | Source #9 |
| 禾伸堂 | Passive Components / MLCC | Source #9 |
| 力成 | Semiconductor Packaging & Testing (OSAT) | Source #9 |
| 超豐 | Semiconductor Packaging & Testing (OSAT) | Source #9 |
| 天虹 | Semiconductor & Advanced Packaging Equipment | Source #8 |
| 志聖 | Semiconductor & Advanced Packaging Equipment | Source #8 |
| 政美應用 | Semiconductor & Advanced Packaging Equipment | Source #9 |
| AXT | Data Center Optical Interconnect | Source #9 |
| 穩懋 | Data Center Optical Interconnect | Source #8 |
| 富鼎 | Power Semiconductors / Power IC | Source #9 |
| 聯電 | Mature / Specialty Foundry | Source #9 |
| Intel | Advanced Node | Source #20 |
| Intel | AI Chip Demand | Source #22 |
| Intel | CoWoS / Advanced Packaging | Source #22 |
| ASML | Semiconductor & Advanced Packaging Equipment | Source #20 |
| Micron | Memory (DRAM / NAND / NOR) | Source #21 |
| Micron | HBM | Source #21 |
| NVIDIA | AI Chip Demand | Source #19 |
| 漢唐 | Semiconductor Facility Engineering / Cleanroom | Source #11 |
| Broadcom | AI Chip Demand | Source #23 |
| Lumentum | Data Center Optical Interconnect | Source #16 |
| Meta | CSP Capex | Source #19 |
| 台半 | Power Semiconductors / Power IC | Source #15 |
| 德微 | Power Semiconductors / Power IC | Source #15 |
| 新盛力 | Power / Cooling | Source #13 |
| 矽格 | Semiconductor Packaging & Testing (OSAT) | Source #16 |
| 立隆電 | Passive Components / MLCC | Source #17 |
| 鈦昇 | Semiconductor & Advanced Packaging Equipment | Source #22 |
| MediaTek | AI Chip Demand | Source #22 |
| Microsoft | CSP Capex | Source #10 |
| 全新 | Data Center Optical Interconnect | Source #16 |
| 力智 | Power Semiconductors / Power IC | Source #15 |
| 家登 | Semiconductor & Advanced Packaging Equipment | Source #20 |
| 金山電 | Passive Components / MLCC | Source #14 |
| 鈺邦 | Passive Components / MLCC | Source #14 |
| Amazon | CSP Capex | Source #10 |
| AT&S | ABF Substrate | Source #24 |
| Coherent | Data Center Optical Interconnect | Source #16 |
| Infineon | Power Semiconductors / Power IC | Source #15 |
| Murata | Passive Components / MLCC | Source #9 |
| Nexperia | Power Semiconductors / Power IC | Source #15 |
| Panasonic | Passive Components / MLCC | Source #14 |
| SEMCO | Passive Components / MLCC | Source #24 |
| Toppan | ABF Substrate | Source #24 |
| 亞翔 | Semiconductor Facility Engineering / Cleanroom | Source #11 |
| 嘉基科技 | Data Center Optical Interconnect | Source #16 |
| 愛普 | Passive Components / MLCC | Source #22 |
| 滬電 | PCB / CCL | Source #12 |
| 貿聯-KY | Power / Cooling | Source #23 |
| 貿聯-KY | Data Center Optical Interconnect | Source #23 |
| 鴻海 | AI Server ODM | Source #19 |
| 鴻騰精密 | Data Center Optical Interconnect | Source #23 |

These mappings describe direct products or services. A downstream beneficiary
relationship alone is not sufficient to add another company exposure.

## Reviewed node addition

| Node | Category | Representative source | Decision |
|---|---|---|---|
| Semiconductor Facility Engineering / Cleanroom | infrastructure | Source #11 | approved |

This node represents fab facility engineering, cleanrooms, and utility-system
integration. It is kept separate from `Power / Cooling`, which describes server
and data-center power and thermal products rather than semiconductor-fab EPC
services. The source applies the layer repeatedly to 漢唐, 亞翔, 和淞, and other
facility contractors, so it is not a one-company category.

## Reviewed node-to-node relations

| From node | Relation | To node | Representative source |
|---|---|---|---|
| AI Chip Demand | `depends_on` | Advanced Node | Source #8 |
| AI Chip Demand | `related_to` (`depends_on` since week 12) | HBM | Source #9 |
| CoWoS / Advanced Packaging | `depends_on` | ABF Substrate | Source #8 |
| PCB Wet Process Equipment | `upstream_of` | PCB / CCL | Source #8 |
| Semiconductor & Advanced Packaging Equipment | `supplier_to` | CoWoS / Advanced Packaging | Source #9 |
| Semiconductor Packaging & Testing (OSAT) | `related_to` | CoWoS / Advanced Packaging | Source #9 |
| Passive Components / MLCC | `supplier_to` | Power / Cooling | Source #9 |
| Power Semiconductors / Power IC | `supplier_to` | Power / Cooling | Source #9 |
| Mature / Specialty Foundry | `supplier_to` | Power Semiconductors / Power IC | Source #9 |

## Week 12: more links between the nodes

After week 9 the graph had 9 links between nodes, and 5 of the 18 nodes had none. On
2026-12-28 the project's owner approved 32 more, and a new type for one old link. That
makes 41, and every node has at least one. AI models proposed and reviewed the list;
no one from the industry has checked it.

Each link says who supplies whom in general. A named purchase or a stated step of the
work stands behind it, but not every company in the two nodes does business with
every other.

| From node | Relation | To node | Source |
|---|---|---|---|
| CSP Capex | `customer_of` | AI Server ODM | Source #8 |
| CSP Capex | `customer_of` | AI Chip Demand | Source #10 |
| CSP Capex | `customer_of` | Data Center Optical Interconnect | Page A |
| CSP Capex | `customer_of` | Memory (DRAM / NAND / NOR) | Page B |
| AI Server ODM | `depends_on` | AI Chip Demand | Source #13 |
| PCB / CCL | `supplier_to` | AI Server ODM | Source #31 |
| Power / Cooling | `supplier_to` | AI Server ODM | Source #13 |
| Memory (DRAM / NAND / NOR) | `supplier_to` | AI Server ODM | Source #9 |
| Passive Components / MLCC | `supplier_to` | AI Server ODM | Source #28 |
| Power Semiconductors / Power IC | `supplier_to` | AI Server ODM | Source #31 |
| AI Chip Demand | `depends_on` | CoWoS / Advanced Packaging | Source #12 |
| AI Chip Demand | `depends_on` | Semiconductor Packaging & Testing (OSAT) | Source #30 |
| Advanced Node | `upstream_of` | CoWoS / Advanced Packaging | Page C |
| HBM | `supplier_to` | CoWoS / Advanced Packaging | Source #12 |
| ABF Substrate | `supplier_to` | Semiconductor Packaging & Testing (OSAT) | Page D |
| Mature / Specialty Foundry | `upstream_of` | Semiconductor Packaging & Testing (OSAT) | Page E |
| Semiconductor Packaging & Testing (OSAT) | `supplier_to` | Memory (DRAM / NAND / NOR) | Page F |
| Semiconductor Packaging & Testing (OSAT) | `supplier_to` | Power Semiconductors / Power IC | Source #31 |
| Mature / Specialty Foundry | `supplier_to` | Data Center Optical Interconnect | Page G |
| HBM | `related_to` | Memory (DRAM / NAND / NOR) | Source #9 |
| Semiconductor & Advanced Packaging Equipment | `supplier_to` | Advanced Node | Source #20 |
| Semiconductor & Advanced Packaging Equipment | `supplier_to` | Memory (DRAM / NAND / NOR) | Source #20 |
| Semiconductor & Advanced Packaging Equipment | `supplier_to` | HBM | Page H |
| Semiconductor & Advanced Packaging Equipment | `supplier_to` | Semiconductor Packaging & Testing (OSAT) | Source #9 |
| Semiconductor & Advanced Packaging Equipment | `supplier_to` | Mature / Specialty Foundry | Page I |
| Semiconductor & Advanced Packaging Equipment | `supplier_to` | Data Center Optical Interconnect | Page J |
| Semiconductor & Advanced Packaging Equipment | `supplier_to` | Power Semiconductors / Power IC | Page K |
| PCB Wet Process Equipment | `upstream_of` | ABF Substrate | Source #12 |
| Semiconductor Facility Engineering / Cleanroom | `supplier_to` | Advanced Node | Source #11 |
| Semiconductor Facility Engineering / Cleanroom | `supplier_to` | CoWoS / Advanced Packaging | Source #9 |
| Semiconductor Facility Engineering / Cleanroom | `supplier_to` | Memory (DRAM / NAND / NOR) | Source #11 |
| Semiconductor Facility Engineering / Cleanroom | `supplier_to` | Mature / Specialty Foundry | Page L |

**The changed link.** AI Chip Demand and HBM were `related_to`, which says nothing about
who supplies whom. It is now `depends_on`: HBM sits in the same package as the
processor (page M).

Where no document in the corpus states a link, a public page does. The pages were
opened on 2026-12-28, by an AI reading tool:

| Page | What it is used for | What it is | Address |
|---|---|---|---|
| A | CSP Capex buys optical links | Lightwave, Lumentum's CEO on datacom growth, 2025-09-04 | https://lightwaveonline.com/home/article/55314305/lumentums-ceo-says-cloud-is-driving-datacom-growth |
| B | CSP Capex buys memory | TrendForce, Samsung's long-term agreements, 2026-07-30. The customer list is passed on from the Korean press | https://www.trendforce.com/news/2026/07/30/news-samsung-targets-60-70-capacity-under-ltas-five-key-customers-reportedly-include-aws-microsoft-google/ |
| C | Advanced Node feeds CoWoS | TrendForce, how CoWoS is made, 2023-08-08 | https://www.trendforce.com/news/2023/08/08/an-in-depth-explanation-of-advanced-packaging-technology-cowos/ |
| D | ABF Substrate goes to OSAT | ASE Technology, Form 20-F for 2019. It says IC substrates, not ABF by name, and makes about a tenth of them itself | https://www.sec.gov/Archives/edgar/data/1122411/000095010320006422/dp121474_20f.htm |
| E | Mature foundry feeds OSAT | Semiconductor Engineering, foundries and OSATs, 2026-10-22. It describes the usual order of work, not one order | https://semiengineering.com/foundries-and-osats-increasingly-overlap/ |
| F | OSAT serves memory makers | TrendForce, memory packaging prices, 2026-01-12 | https://www.trendforce.com/news/2026/01/12/news-memory-osat-prices-reportedly-jump-30-led-by-powertech-microns-key-supplier/ |
| G | Mature foundry makes optical chips | TrendForce, foundries for silicon photonics, 2026-07-30 | https://www.trendforce.com/news/2026/07/30/news-mass-production-and-capacity-expansion-accelerate-reshaping-the-foundry-landscape-in-silicon-photonics/ |
| H | Equipment goes to HBM | TrendForce, SK hynix orders bonders from Hanmi, 2026-06-09 | https://www.trendforce.com/news/2026/06/09/news-sk-hynix-reportedly-places-44-2bn-won-tc-bonder-order-with-hanmi-accelerating-hbm4-ramp-up/ |
| I | Equipment goes to mature foundry | UMC, Form 6-K, equipment bought from Tokyo Electron, 2026-05-22 | https://www.sec.gov/Archives/edgar/data/1033767/000119312526235406/umc-ex99.htm |
| J | Equipment goes to optical makers | TrendForce, Lumentum orders from Aixtron, 2026-05-29 | https://www.trendforce.com/news/2026/05/29/news-aixtron-received-multiple-orders-from-lumentum-due-to-ai-optical-communication-boom/ |
| K | Equipment goes to power chip makers | Aixtron and Nexperia, press release, 2024-07-16 | https://finanzwire.com/article/aixtron-se-etr-aixa-nexperia-partners-with-aixtron-for-200mm-sic-and-gan-power-jQ06mb5p7YV |
| L | Facility engineering builds for mature foundry | UMC, Form 6-K, facilities bought from L&K Engineering, 2026-11-27 | https://www.sec.gov/Archives/edgar/data/1033767/000119312526487665/umc-ex99.htm |
| M | AI chips need HBM | TrendForce, SK Group and TSMC, 2026-06-04 | https://www.trendforce.com/news/2026/06/04/news-sk-group-chair-chey-tae-won-meets-tsmc-chairman-c-c-wei-after-two-years-hbm-and-advanced-packaging-in-focus/ |

No signal is ever stored on Semiconductor Facility Engineering / Cleanroom, because the
extraction prompt does not list that node. Its four links show on the pages and find
no evidence.

## Week 12: ten more companies

Added after the links, by the same approval. Each is named by at least four signals and
fits a node that was already there. Oracle and 營邦 were in the graph without a node.

| Company | Canonical node | Representative source |
|---|---|---|
| Google | CSP Capex | Source #10 |
| 家碩 | Semiconductor & Advanced Packaging Equipment | Source #28 |
| 聯亞 | Data Center Optical Interconnect | Source #29 |
| 環宇-KY | Data Center Optical Interconnect | Source #16 |
| 捷敏-KY | Semiconductor Packaging & Testing (OSAT) | Source #15 |
| 金居 | PCB / CCL | Source #27 |
| 敘豐 | PCB Wet Process Equipment | Source #12 |
| 和淞 | Semiconductor Facility Engineering / Cleanroom | Source #11 |
| 華邦電 | Memory (DRAM / NAND / NOR) | Source #31 |
| 博盛半導體 | Power Semiconductors / Power IC | Source #29 |
| Oracle | CSP Capex | Source #10 |
| 營邦 | AI Server ODM | Source #26 |

Names and tickers of the nine Taiwan-listed companies come from the exchanges' company
data (MOPS), read on 2026-12-28. Google's come from Alphabet's
[Form 10-K for 2024](https://www.sec.gov/Archives/edgar/data/1652044/000165204425000014/goog-20241231.htm).
家碩 (Gudeng Equipment) and 家登 (Gudeng Precision) are two listed companies, so
"Gudeng" alone finds neither.

## Deferred follow-up

Do not block Week 9 batch extraction on these items:

1. Decide whether canonical graph edges will continue to require database-level
   `source_document_id` and `evidence_text` under the authoritative data model.
2. If yes, attach one reviewed representative source per edge through an explicit,
   idempotent maintenance workflow; do not infer edges automatically from signals.
3. If no, amend the authoritative data model first and record canonical graph
   changes through human review and Git history.
4. Keep corpus excerpts out of canonical seed code so it cannot become a
   corpus-sized evidence list.
