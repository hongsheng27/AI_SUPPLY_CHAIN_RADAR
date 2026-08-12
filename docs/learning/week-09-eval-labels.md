# Week 9 Evaluation Labels — Reference

> 這是 Week 9.5／9.6 spike 標註出來的評測資料，**判斷成本最高的部分**。
> 重做時不要重新標註：重標會浪費時間，而且新舊標註不一致會讓數字不可比。
>
> **段落與問句自 2026-08-07 起凍結。** `outputs/eval/` 裡的抽取 dump 以
> `(source_document_id, input_text)` 為鍵，改動任一段落就會讓已付費的 API 結果失效。
> 標籤（七個欄位的答案）可在有原則的理由下修改，段落與問句不要動。
>
> 原始定義保存在 `feat/week-9-5-evaluation-track` 的
> `backend/scripts/seed_golden_cases.py` 與 `backend/scripts/retrieval_eval_set.py`。

## A. Extraction golden cases（20 筆 / 9 group / 5 份文件）

`case_set = week11_real_corpus`。`input_text` 以 `(doc_id, 段落索引)` 從 `raw_text`
切出並以 anchor 斷言，不手動轉錄中文全形標點 —— grounding 是逐字比對，
一個半形逗號就會讓整筆 case 失效。


### doc 20 / 段落 30

anchor：`家登EUV Pod出貨量可望同步成長`

| # | company | node | signal_type | sentiment | ev.level | directness | salience |
|---|---|---|---|---|---|---|---|
| 1 | 家登 | Adv Pkg Equipment | demand_increase | positive | secondary | direct | high |
| 2 | **null** | Advanced Node | capacity_expansion | positive | secondary | direct | high |

- 原文直述家登EUV Pod出貨量可望成長、台南樹谷二期已開始出貨、並切入美系與韓系記憶體廠商放量，屬設備需求增加且直接描述家登自身。
- 原文兩處描述先進製程產能擴張（台系晶圓代工廠加速擴充、美系IDM廠產能爬坡）皆未指名個別公司，company 留空；兩處 company/node/signal_type 相同，依 distinct rule 合併為一筆。

### doc 20 / 段落 42

anchor：`根據定錨研調，近期Intel積極推動`

| # | company | node | signal_type | sentiment | ev.level | directness | salience |
|---|---|---|---|---|---|---|---|
| 3 | Intel | Advanced Node | capacity_expansion | positive | tertiary | direct | high |
| 4 | 家登 | Adv Pkg Equipment | demand_increase | positive | tertiary | indirect | medium |
| 5 | 鈦昇 | Adv Pkg Equipment | demand_increase | positive | tertiary | indirect | medium |

- 「Intel 18A」製程產能爬坡並開發「Intel 14A」，屬先進製程產能擴張。段落以「根據定錨研調」開頭，為研究機構二手解讀，故 tertiary。
- 家登供應High-NA EUV Pod的需求來自客戶Intel的製程推進，非直接描述家登自身事件，故 directness 為 indirect。
- 鈦昇拉曼雷射光譜儀2026年交付2台至實驗線，需求由Intel製程導入驅動，屬間接證據；僅2台且尚未進量產線，salience 為 medium。

### doc 21 / 段落 38

anchor：`FY2026年資本支出從250億美元上修至270億美元`

| # | company | node | signal_type | sentiment | ev.level | directness | salience |
|---|---|---|---|---|---|---|---|
| 6 | Micron | Memory (DRAM/NAND/NOR) | capex_increase | positive | secondary | direct | high |
| 7 | Micron | Memory (DRAM/NAND/NOR) | capacity_expansion | positive | secondary | direct | high |

- 資本支出由250億美元上修至270億美元、FY2027各季高於FY2026Q4，為明確的 capex guidance 上修。段落主詞為「公司」，須由 source metadata 的標題「美光(MU)」判定為 Micron。
- 「加速擴充無塵室空間，滿足長期擴產需求」為明確的產能擴張，與 capex_increase 是同一公司同一節點的不同 signal_type，依 docs/evaluation.md 的 capex 與 capacity 區分規則分開標註。

### doc 22 / 段落 22

anchor：`2026年資本支出將從「與2025年持平」上修至「高於2025年」`

| # | company | node | signal_type | sentiment | ev.level | directness | salience |
|---|---|---|---|---|---|---|---|
| 8 | Intel | Advanced Node | capex_increase | positive | secondary | direct | high |
| 9 | Intel | Advanced Node | capacity_constraint | negative | secondary | direct | high |
| 10 | Intel | Advanced Node | capacity_expansion | positive | secondary | direct | high |

- 2026年資本支出上修至高於2025年、預期超過200億美元，且2027年顯著高於2026年，為明確的資本支出增加。
- 「Granite Rapids採用「Intel 3」製程，產能供給最為吃緊」為現有產能不足，sentiment 為 negative。
- 「持續擴產「Intel 3」製程，並推動「Intel 18A」製程產能爬坡」是對前述產能瓶頸的應對行動，依規則與 capacity_constraint 並存。

### doc 23 / 段落 34

anchor：`本季AI半導體業務新增訂單金額超過300億美元`

| # | company | node | signal_type | sentiment | ev.level | directness | salience |
|---|---|---|---|---|---|---|---|
| 11 | Broadcom | AI Chip Demand | demand_increase | positive | secondary | direct | high |
| 12 | Broadcom | AI Chip Demand | revenue_growth | positive | secondary | direct | high |

- 新增訂單超過300億美元且維持供不應求，屬訂單與需求成長。段落主詞為「公司」，由標題「博通(AVGO)」判定為 Broadcom。
- 「2026下半年AI半導體業務營收將較去年同期倍增」為營收成長，與訂單需求是不同 signal_type，分開標註。

### doc 23 / 段落 42

anchor：`接收端EPI Wafer則委外全新代工`

| # | company | node | signal_type | sentiment | ev.level | directness | salience |
|---|---|---|---|---|---|---|---|
| 13 | 全新 | DC Optical Interconnect | demand_increase | positive | tertiary | indirect | medium |
| 14 | 穩懋 | DC Optical Interconnect | demand_increase | positive | tertiary | indirect | medium |

- 全新承接接收端EPI Wafer代工，需求隨客戶Broadcom 200G EML 出貨成長而受惠，屬間接證據。段落含「根據定錨研調」故 tertiary。
- 穩懋承接晶圓段製程代工，同樣受惠於Broadcom出貨成長，與全新是不同公司，依 distinct rule 分開標註。

### doc 24 / 段落 2

anchor：`衍生晶圓代工廠、封測廠持續擴充CoWoS先進封裝產能的需求`

| # | company | node | signal_type | sentiment | ev.level | directness | salience |
|---|---|---|---|---|---|---|---|
| 15 | **null** | CoWoS / Advanced Packaging | capacity_expansion | positive | secondary | direct | high |
| 16 | **null** | ABF Substrate | capacity_constraint | negative | secondary | direct | high |

- 原文指出晶圓代工廠、封測廠持續擴充CoWoS先進封裝產能，未指名個別公司故 company 留空。
- 「載板面積、層數也顯著增加，製造複雜度大幅提高、良率下滑，將會耗損更多產能」描述載板端可用產能被侵蝕，屬產能限制。

### doc 24 / 段落 8

anchor：`現階段載板廠產能皆已滿載`

| # | company | node | signal_type | sentiment | ev.level | directness | salience |
|---|---|---|---|---|---|---|---|
| 17 | **null** | ABF Substrate | capacity_constraint | negative | secondary | direct | high |
| 18 | **null** | ABF Substrate | capex_increase | positive | secondary | direct | high |
| 19 | **null** | ABF Substrate | capacity_expansion | positive | secondary | direct | high |

- 「載板廠產能皆已滿載」為現有產能不足的明確描述。
- 「陸續上修資本支出」為原文明示的 capex 上修，不是由擴產推論而來，符合 docs/evaluation.md 的 capex 判準。
- 「加速擴產規劃」與上修資本支出是兩個不同 signal_type，本段同時提供兩者的明確文字支持。

### doc 24 / 段落 32

anchor：`近期Broadcom與Toppan密切合作開發玻璃核心載板`

| # | company | node | signal_type | sentiment | ev.level | directness | salience |
|---|---|---|---|---|---|---|---|
| 20 | Toppan | ABF Substrate | capacity_expansion | positive | secondary | direct | medium |

- Toppan與Broadcom在新加坡合資建立載板廠、2026年底前建置首條玻璃核心載板實驗線，屬新增產線。仍為實驗線而非量產產能，salience 標為 medium。

## B. Retrieval eval set（34 題 / dev 22 / test 12）

**test 12 題只量過一次。** 原 10 題 pilot 永久屬 dev —— 它們的檢索結果在決定
加標題前綴與 BM25 時被檢視過，不能同時充當 held-out 證據。

題型配比在標註前宣告：lexical 40% / semantic 40% / cross-document 20%。
`expected` 由閱讀語料加 grep 全語料確認，並排除「提到主題但答不出問題」的文件。


### dev（22 題）

| id | type | query | expected |
|---|---|---|---|
| R01 | lexical | 哪些記憶體廠商正在轉進 1-gamma 製程？ | 20, 21 |
| R02 | lexical | EMIB-T 產線的設備供應商有哪些？ | 24, 22 |
| R03 | lexical | TGV 雷射改質設備由哪家廠商供應？ | 24, 17 |
| R04 | lexical | Micron SCA 合約的剩餘履約義務 RPO 金額是多少？ | 21 |
| R05 | semantic | 載板廠為什麼在 2026~2028 年進入擴產循環？ | 24 |
| R06 | semantic | AI 伺服器導入 800V HVDC 之後，電源架構如何改變？ | 13 |
| R07 | semantic | Micron 如何解釋 DRAM 與 NAND Flash 的供給短缺？ | 21 |
| R08 | semantic | 玻璃核心載板的製作流程包含哪些步驟？ | 24, 12, 17 |
| R09 | cross_document | Anthropic 規劃部署多少規模的算力？ | 23, 8 |
| R10 | cross_document | 哪些來源指出無塵室空間限制了記憶體或晶圓廠的擴產？ | 21, 11 |
| N01 | lexical | GB300 機櫃的電源規格是什麼？ | 13 |
| N03 | lexical | X7R 與 X6S 這兩種 MLCC 溫度特性規格差在哪裡？ | 14 |
| N05 | lexical | SoIC 的產能規劃如何？ | 12, 8 |
| N07 | lexical | AMD MI450 Helios 機櫃的規格為何？ | 8 |
| N09 | lexical | OCS 光交換器的導入進度如何？ | 16 |
| N11 | semantic | AI 伺服器的液冷散熱架構怎麼配置？ | 13 |
| N13 | semantic | 聯準會政策對雲端業者資本支出有什麼影響？ | 10 |
| N15 | semantic | 記憶體合約價近期的走勢如何？ | 9, 21 |
| N17 | semantic | FOPLP 面板級封裝的進展如何？ | 9, 12 |
| N19 | semantic | NP0 電容的需求來自哪裡？ | 14 |
| N21 | cross_document | 哪些來源提到 CoWoS 先進封裝產能持續擴充？ | 12, 8, 24 |
| N23 | cross_document | 被動元件廠商在 AI 伺服器有什麼機會？ | 14, 17 |

### test（12 題）

| id | type | query | expected |
|---|---|---|---|
| N02 | lexical | Nexperia 供貨問題影響哪些產品？ | 15, 17 |
| N04 | lexical | CoPoS 封裝與 CoWoS 的差異是什麼？ | 12, 17 |
| N06 | lexical | Fab 22 的建廠進度如何？ | 11 |
| N08 | lexical | DrMOS 的供應商有哪些？ | 15, 17 |
| N10 | lexical | SP-CAP 在 AI 伺服器的應用是什麼？ | 14 |
| N12 | semantic | 光通訊模組進入 1.6T 世代的技術瓶頸是什麼？ | 16 |
| N14 | semantic | 800V 架構對功率元件帶來哪些技術挑戰？ | 15 |
| N16 | semantic | HBM4 的量產進度到哪裡？ | 9, 21 |
| N18 | semantic | 低容量 eMMC 市場的供應變化是什麼？ | 21, 9 |
| N20 | semantic | 先進製程廠務工程的投資規模有多大？ | 11 |
| N22 | cross_document | CPO 共同封裝光學的導入時程如何？ | 16, 17 |
| N24 | cross_document | 載板供應是否成為先進封裝產能的瓶頸？ | 22, 24 |

### 判定理由

- **R01**　全語料只有 doc20、doc21 含 '1-gamma'。doc20 由 ASML 角度描述客戶製程轉進，doc21 為 Micron 自述。
- **R02**　只有 doc24、doc22 列出 ASMPT／Toray／群翊／敘豐／長廣。doc12 提到EMIB-T 達 40 次但談的是封裝技術與 MTK TPU，答不出供應商，故排除。
- **R03**　doc24 指名鈦昇供應 TGV 雷射改質設備；doc17 討論東捷、雷科的設備生產效率不足，以及載板廠不自行採購，同屬供應關係的回答。
- **R04**　全語料只有 doc21 含 'SCA' 與 'RPO'，金額約 1,000 億美元。
- **R05**　doc24 是此主題的專題報告，標題即為該問題。
- **R06**　doc13 專章「800V HVDC 帶動 AI 伺服器電源架構改變」。doc14、doc15 談的是它對被動元件與功率元件的需求影響，不是電源架構本身，故排除。
- **R07**　刻意加上公司限定，避免與 doc9、doc19 的記憶體產業報導混淆；只有 doc21 是 Micron 自己的說明。
- **R08**　doc24 描述完整製程鏈與參與廠商，doc12 談量產技術難度，doc17 說明雷射改質由上游玻璃廠負責的分工。
- **R09**　doc23 為 Broadcom 合作的 1GW 與 2027 年起額外 5GW；doc8 為 AMD 合作的最高 2GW。doc10 提到 Anthropic 但只談現金流，不含規模，故排除。
- **R10**　doc21 明述無塵室空間受限導致供需短缺；doc11 標題即「無塵室成為瓶頸」。doc22 談的是資本支出配置、doc18 談興建需求，皆非瓶頸陳述，故排除。
- **N01**　d13 電源架構專章 12 處討論 GB300；d14、d19 各僅一處帶過，未說明規格。
- **N02**　d15 功率元件專章 10 處、d17 QA 4 處討論；d8 僅一處提及。
- **N03**　全語料只有 d14 被動元件專章討論這兩個規格。
- **N04**　d12 先進封裝專章 12 處、d17 QA 7 處；其餘文件未提 CoPoS。
- **N05**　d12 22 處討論 SoIC 技術與產能；d8 4 處為台積電 SoIC 擴產的週報記載。
- **N06**　全語料只有 d11 廠務專章討論各 Fab 建廠進度。
- **N07**　d8 週報 7 處；d9 僅一處帶過。
- **N08**　d15 功率元件專章 8 處、d17 QA 2 處。
- **N09**　全語料只有 d16 光通訊專章討論 OCS，共 22 處。
- **N10**　全語料只有 d14 被動元件專章討論 SP-CAP。
- **N11**　d13 電源架構專章討論 In-row CDU、Sidecar 等散熱配置。
- **N12**　d16 光通訊專章 40 處討論 1.6T；d8、d23 各一處帶過。
- **N13**　d10 總經專章討論 FOMC、Warsh 與 CSP 資本支出的關係。
- **N14**　d15 功率元件專章 14 處討論 800V 下的 MOSFET、GaN、SiC 選擇。
- **N15**　d9 週報 6 處、d21 美光法說 3 處討論合約價漲幅。
- **N16**　d9 討論 SK Hynix HBM4 進度；d21 記載美光 1-beta 製程 HBM4 已放量出貨。
- **N17**　d9 5 處、d12 4 處；d8 2 處僅為背景提及。
- **N18**　d21 記載旺宏鎖定記憶體原廠退出的 32GB 以下 eMMC 市場；d9 為旺宏營收佐證。
- **N19**　d14 被動元件專章 3 處；d19、d9 各為出口統計的背景提及。
- **N20**　d11 廠務專章 20 處，含無塵室與機電的單廠投資金額區間。
- **N21**　d12 24 處、d8 7 處、d24 5 處皆直接描述 CoWoS 擴產；d9、d13、d17 僅背景提及。
- **N22**　d16 光通訊專章 25 段、d17 QA 5 段討論 CPO 遞延；d8 僅提及晶片採用 SoIC，非 CPO 時程。
- **N23**　d14 專章 5 段、d17 QA 4 段（含立隆電牛角電容）；d13 僅交叉引用 05-被動元件。
- **N24**　d22 經營層明述先進封裝產能受限載板供應；d24 為載板供應面專題。
