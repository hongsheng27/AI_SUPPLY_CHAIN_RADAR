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
| AI Chip Demand | `related_to` | HBM | Source #9 |
| CoWoS / Advanced Packaging | `depends_on` | ABF Substrate | Source #8 |
| PCB Wet Process Equipment | `upstream_of` | PCB / CCL | Source #8 |
| Semiconductor & Advanced Packaging Equipment | `supplier_to` | CoWoS / Advanced Packaging | Source #9 |
| Semiconductor Packaging & Testing (OSAT) | `related_to` | CoWoS / Advanced Packaging | Source #9 |
| Passive Components / MLCC | `supplier_to` | Power / Cooling | Source #9 |
| Power Semiconductors / Power IC | `supplier_to` | Power / Cooling | Source #9 |
| Mature / Specialty Foundry | `supplier_to` | Power Semiconductors / Power IC | Source #9 |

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
