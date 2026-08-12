"""Frozen retrieval evaluation set.

One case is a Chinese research question plus the source documents that can
actually answer it. Expected documents were determined by reading the corpus and
grepping every document discussing the topic, then excluding documents that
mention it without answering.

Splits are separated by who wrote the question, not at random.

    dev   34 cases   written by someone who had read the corpus, and already
                     measured during the Week 9.5/9.6 spike, so their results
                     are known and cannot serve as held-out evidence
    test  17 cases   written without knowledge of the corpus contents:
                     5 by the product owner, 12 by persona agents that made
                     zero tool calls and were told the scope but never the
                     document list

Why the split is drawn there. A question written after reading the corpus tends
to reuse its vocabulary, which makes retrieval artificially easy, and it can
never reveal what the corpus is missing. The test half was authored first and
labeled afterwards; labeling requires reading the corpus by definition, and does
not compromise the question's independence. What matters is that labels were
frozen before any retrieval ran on these queries.

Question phrasing is kept verbatim, including parts the corpus cannot answer and
one typo (U2 writes 楊博 for 揚博). Real queries carry that noise, and stripping
it would make the set easier than reality.

Queries are frozen: outputs/eval/query-embeddings.json keys on the query string.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class RetrievalCase:
    id: str
    query: str
    expected_document_ids: tuple[int, ...]
    query_type: str
    split: str
    # Who wrote the question. Determines which split it may belong to.
    provenance: str
    rationale: str


RETRIEVAL_CASES = [
    # ================= dev: authored after reading the corpus ==============
    # --- lexical ---
    RetrievalCase(
        id="R01",
        query="哪些記憶體廠商正在轉進 1-gamma 製程？",
        expected_document_ids=(20, 21),
        query_type="lexical",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "全語料只有 doc20、doc21 含 '1-gamma'。doc20 由 ASML 角度描述客戶製程轉進，doc21 為"
            "Micron 自述。"
        ),
    ),
    RetrievalCase(
        id="R02",
        query="EMIB-T 產線的設備供應商有哪些？",
        expected_document_ids=(24, 22),
        query_type="lexical",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "只有 doc24、doc22 列出 ASMPT／Toray／群翊／敘豐／長廣。doc12 提到EMIB-T 達 40"
            "次但談的是封裝技術與 MTK TPU，答不出供應商，故排除。"
        ),
    ),
    RetrievalCase(
        id="R03",
        query="TGV 雷射改質設備由哪家廠商供應？",
        expected_document_ids=(24, 17),
        query_type="lexical",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "doc24 指名鈦昇供應 TGV 雷射改質設備；doc17"
            "討論東捷、雷科的設備生產效率不足，以及載板廠不自行採購，同屬供應關係的回答。"
        ),
    ),
    RetrievalCase(
        id="R04",
        query="Micron SCA 合約的剩餘履約義務 RPO 金額是多少？",
        expected_document_ids=(21,),
        query_type="lexical",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "全語料只有 doc21 含 'SCA' 與 'RPO'，金額約 1,000 億美元。"
        ),
    ),
    RetrievalCase(
        id="N01",
        query="GB300 機櫃的電源規格是什麼？",
        expected_document_ids=(13,),
        query_type="lexical",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d13 電源架構專章 12 處討論 GB300；d14、d19 各僅一處帶過，未說明規格。"
        ),
    ),
    RetrievalCase(
        id="N02",
        query="Nexperia 供貨問題影響哪些產品？",
        expected_document_ids=(15, 17),
        query_type="lexical",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d15 功率元件專章 10 處、d17 QA 4 處討論；d8 僅一處提及。"
        ),
    ),
    RetrievalCase(
        id="N03",
        query="X7R 與 X6S 這兩種 MLCC 溫度特性規格差在哪裡？",
        expected_document_ids=(14,),
        query_type="lexical",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "全語料只有 d14 被動元件專章討論這兩個規格。"
        ),
    ),
    RetrievalCase(
        id="N04",
        query="CoPoS 封裝與 CoWoS 的差異是什麼？",
        expected_document_ids=(12, 17),
        query_type="lexical",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d12 先進封裝專章 12 處、d17 QA 7 處；其餘文件未提 CoPoS。"
        ),
    ),
    RetrievalCase(
        id="N05",
        query="SoIC 的產能規劃如何？",
        expected_document_ids=(12, 8),
        query_type="lexical",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d12 22 處討論 SoIC 技術與產能；d8 4 處為台積電 SoIC 擴產的週報記載。"
        ),
    ),
    RetrievalCase(
        id="N06",
        query="Fab 22 的建廠進度如何？",
        expected_document_ids=(11,),
        query_type="lexical",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "全語料只有 d11 廠務專章討論各 Fab 建廠進度。"
        ),
    ),
    RetrievalCase(
        id="N07",
        query="AMD MI450 Helios 機櫃的規格為何？",
        expected_document_ids=(8,),
        query_type="lexical",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d8 週報 7 處；d9 僅一處帶過。"
        ),
    ),
    RetrievalCase(
        id="N08",
        query="DrMOS 的供應商有哪些？",
        expected_document_ids=(15, 17),
        query_type="lexical",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d15 功率元件專章 8 處、d17 QA 2 處。"
        ),
    ),
    RetrievalCase(
        id="N09",
        query="OCS 光交換器的導入進度如何？",
        expected_document_ids=(16,),
        query_type="lexical",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "全語料只有 d16 光通訊專章討論 OCS，共 22 處。"
        ),
    ),
    RetrievalCase(
        id="N10",
        query="SP-CAP 在 AI 伺服器的應用是什麼？",
        expected_document_ids=(14,),
        query_type="lexical",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "全語料只有 d14 被動元件專章討論 SP-CAP。"
        ),
    ),
    # --- semantic ---
    RetrievalCase(
        id="R05",
        query="載板廠為什麼在 2026~2028 年進入擴產循環？",
        expected_document_ids=(24,),
        query_type="semantic",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "doc24 是此主題的專題報告，標題即為該問題。"
        ),
    ),
    RetrievalCase(
        id="R06",
        query="AI 伺服器導入 800V HVDC 之後，電源架構如何改變？",
        expected_document_ids=(13,),
        query_type="semantic",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "doc13 專章「800V HVDC 帶動 AI 伺服器電源架構改變」。doc14、doc15"
            "談的是它對被動元件與功率元件的需求影響，不是電源架構本身，故排除。"
        ),
    ),
    RetrievalCase(
        id="R07",
        query="Micron 如何解釋 DRAM 與 NAND Flash 的供給短缺？",
        expected_document_ids=(21,),
        query_type="semantic",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "刻意加上公司限定，避免與 doc9、doc19 的記憶體產業報導混淆；只有 doc21 是 Micron 自己的說明。"
        ),
    ),
    RetrievalCase(
        id="R08",
        query="玻璃核心載板的製作流程包含哪些步驟？",
        expected_document_ids=(24, 12, 17),
        query_type="semantic",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "doc24 描述完整製程鏈與參與廠商，doc12 談量產技術難度，doc17 說明雷射改質由上游玻璃廠負責的分工。"
        ),
    ),
    RetrievalCase(
        id="N11",
        query="AI 伺服器的液冷散熱架構怎麼配置？",
        expected_document_ids=(13,),
        query_type="semantic",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d13 電源架構專章討論 In-row CDU、Sidecar 等散熱配置。"
        ),
    ),
    RetrievalCase(
        id="N12",
        query="光通訊模組進入 1.6T 世代的技術瓶頸是什麼？",
        expected_document_ids=(16,),
        query_type="semantic",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d16 光通訊專章 40 處討論 1.6T；d8、d23 各一處帶過。"
        ),
    ),
    RetrievalCase(
        id="N13",
        query="聯準會政策對雲端業者資本支出有什麼影響？",
        expected_document_ids=(10,),
        query_type="semantic",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d10 總經專章討論 FOMC、Warsh 與 CSP 資本支出的關係。"
        ),
    ),
    RetrievalCase(
        id="N14",
        query="800V 架構對功率元件帶來哪些技術挑戰？",
        expected_document_ids=(15,),
        query_type="semantic",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d15 功率元件專章 14 處討論 800V 下的 MOSFET、GaN、SiC 選擇。"
        ),
    ),
    RetrievalCase(
        id="N15",
        query="記憶體合約價近期的走勢如何？",
        expected_document_ids=(9, 21),
        query_type="semantic",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d9 週報 6 處、d21 美光法說 3 處討論合約價漲幅。"
        ),
    ),
    RetrievalCase(
        id="N16",
        query="HBM4 的量產進度到哪裡？",
        expected_document_ids=(9, 21),
        query_type="semantic",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d9 討論 SK Hynix HBM4 進度；d21 記載美光 1-beta 製程 HBM4 已放量出貨。"
        ),
    ),
    RetrievalCase(
        id="N17",
        query="FOPLP 面板級封裝的進展如何？",
        expected_document_ids=(9, 12),
        query_type="semantic",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d9 5 處、d12 4 處；d8 2 處僅為背景提及。"
        ),
    ),
    RetrievalCase(
        id="N18",
        query="低容量 eMMC 市場的供應變化是什麼？",
        expected_document_ids=(21, 9),
        query_type="semantic",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d21 記載旺宏鎖定記憶體原廠退出的 32GB 以下 eMMC 市場；d9 為旺宏營收佐證。"
        ),
    ),
    RetrievalCase(
        id="N19",
        query="NP0 電容的需求來自哪裡？",
        expected_document_ids=(14,),
        query_type="semantic",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d14 被動元件專章 3 處；d19、d9 各為出口統計的背景提及。"
        ),
    ),
    RetrievalCase(
        id="N20",
        query="先進製程廠務工程的投資規模有多大？",
        expected_document_ids=(11,),
        query_type="semantic",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d11 廠務專章 20 處，含無塵室與機電的單廠投資金額區間。"
        ),
    ),
    # --- cross_document ---
    RetrievalCase(
        id="R09",
        query="Anthropic 規劃部署多少規模的算力？",
        expected_document_ids=(23, 8),
        query_type="cross_document",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "doc23 為 Broadcom 合作的 1GW 與 2027 年起額外 5GW；doc8 為 AMD 合作的最高"
            "2GW。doc10 提到 Anthropic 但只談現金流，不含規模，故排除。"
        ),
    ),
    RetrievalCase(
        id="R10",
        query="哪些來源指出無塵室空間限制了記憶體或晶圓廠的擴產？",
        expected_document_ids=(21, 11),
        query_type="cross_document",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "doc21 明述無塵室空間受限導致供需短缺；doc11 標題即「無塵室成為瓶頸」。doc22 談的是資本支出配置、doc18"
            "談興建需求，皆非瓶頸陳述，故排除。"
        ),
    ),
    RetrievalCase(
        id="N21",
        query="哪些來源提到 CoWoS 先進封裝產能持續擴充？",
        expected_document_ids=(12, 8, 24),
        query_type="cross_document",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d12 24 處、d8 7 處、d24 5 處皆直接描述 CoWoS 擴產；d9、d13、d17 僅背景提及。"
        ),
    ),
    RetrievalCase(
        id="N22",
        query="CPO 共同封裝光學的導入時程如何？",
        expected_document_ids=(16, 17),
        query_type="cross_document",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d16 光通訊專章 25 段、d17 QA 5 段討論 CPO 遞延；d8 僅提及晶片採用 SoIC，非 CPO 時程。"
        ),
    ),
    RetrievalCase(
        id="N23",
        query="被動元件廠商在 AI 伺服器有什麼機會？",
        expected_document_ids=(14, 17),
        query_type="cross_document",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d14 專章 5 段、d17 QA 4 段（含立隆電牛角電容）；d13 僅交叉引用 05-被動元件。"
        ),
    ),
    RetrievalCase(
        id="N24",
        query="載板供應是否成為先進封裝產能的瓶頸？",
        expected_document_ids=(22, 24),
        query_type="cross_document",
        split="dev",
        provenance="corpus_derived",
        rationale=(
            "d22 經營層明述先進封裝產能受限載板供應；d24 為載板供應面專題。"
        ),
    ),

    # ============ test: authored without knowing the corpus ===============
    # --- user ---
    RetrievalCase(
        id="U1",
        query="揚博最近股票漲幅很高，我看他營收創新高，主要訂單來源為何，他是切入哪一塊市場",
        expected_document_ids=(7, 12),
        query_type="cross_document",
        split="test",
        provenance="user",
        rationale=(
            "d7 整份是揚博，點名訂單來源（勝宏下修、臻鼎-KY／深南／景旺填補、景碩與南電洽談）與在手金額；d12 定位它為 HDI"
            "濕製程設備、橫跨載板與 PCB。股價漲幅與月營收語料沒有，該部分本題不可能答出，保留在問句中作為真實雜訊。"
        ),
    ),
    RetrievalCase(
        id="U2",
        query="勝宏科 是大陸廠商嗎，聽說最近掉單？是真的嗎？那會影響到楊博產線出貨嗎？",
        expected_document_ids=(8, 7, 12),
        query_type="cross_document",
        split="test",
        provenance="user",
        rationale=(
            "d8 記勝宏因誠信問題遭 NVIDIA 砍單、並說明轉單對揚博為中性；d7 記勝宏設備訂單下修與空缺由誰填補；d12"
            "記勝宏大幅擴產（與砍單形成張力，時點較早）。問句誤寫為「楊博」，刻意保留 —— 真實輸入含錯字。"
        ),
    ),
    RetrievalCase(
        id="U3",
        query="美光財報後表示簽訂了長約？代表有機會突破長年記憶體類股景氣循環嗎",
        expected_document_ids=(21, 9),
        query_type="semantic",
        split="test",
        provenance="user",
        rationale=(
            "d21 記 SCA 合約、RPO 1000 億美元，並同時給出反面論點（前一波 LTA"
            "在景氣反轉時被協商展延而非執行違約金）；d9 記 SK Hynix 與 Samsung 的 LTA 覆蓋率作對照。"
        ),
    ),
    RetrievalCase(
        id="U4",
        query="台達電2026q2營收如何，公司佈局方向有變嗎，有的話告訴我原本的佈局跟最新的佈局",
        expected_document_ids=(9, 13),
        query_type="semantic",
        split="test",
        provenance="user",
        rationale=(
            "d9 記 2026Q2 營收 1,832 億與 ±400VDC／800V HVDC 導入時程；d13"
            "記其安規優勢來自儲能櫃經驗與 Computex 展出內容。「原本 vs"
            "最新」的對照語料無歷史切片，該部分答不出，保留在問句中。"
        ),
    ),
    RetrievalCase(
        id="U5",
        query="我想開始佈局日月光，介紹一下他所在的產業，以及他在產業裡面的定位",
        expected_document_ids=(8, 12, 9),
        query_type="cross_document",
        split="test",
        provenance="user",
        rationale=(
            "d8 記台積電 CoWoS 產能外溢至日月光與擴產規模；d12 記與矽品的分工及受惠的兩個結構性原因；d9 記 2026Q2"
            "財務與產能利用率。原問句另要求計算合理股價區間，屬設計上拒答的範圍，已移除。"
        ),
    ),
    # --- persona_civil_servant ---
    RetrievalCase(
        id="P1",
        query="我記得去年有聽人說做那個 AI 伺服器要用的載板，欣興跟南電一直缺料、產能排到很滿。報告裡有講到現在到底還缺不缺嗎？",
        expected_document_ids=(9, 24),
        query_type="semantic",
        split="test",
        provenance="persona_civil_servant",
        rationale=(
            "d9 記欣興 2026Q2 載板產能利用率維持滿載；d24 記「現階段載板廠產能皆已滿載」。d12 的 ABF CAPEX"
            "投影片與 d17 的 TGV 設備問答均非產能緊俏的陳述，故排除。"
        ),
    ),
    RetrievalCase(
        id="P3",
        query="奇鋐跟台達電這兩家，報告裡有沒有講到它們各自負責的是哪一段？是水冷還是風扇那種？",
        expected_document_ids=(13,),
        query_type="lexical",
        split="test",
        provenance="persona_civil_servant",
        rationale=(
            "d13 電源架構專章對奇鋐（3017）與台達電（2308）各有專節。d8"
            "談液冷滲透率與組裝廠分工，不回答這兩家的分段，故排除。"
        ),
    ),
    RetrievalCase(
        id="P4",
        query="報告裡有沒有寫到全新或穩懋是在供應給誰？我聽說是給國外那幾家大廠。",
        expected_document_ids=(23, 16),
        query_type="lexical",
        split="test",
        provenance="persona_civil_servant",
        rationale=(
            "d23 記 Broadcom 接收端 EPI Wafer 委外全新代工、晶圓段交穩懋；d16"
            "光通訊專章多處提及兩家。d8、d9 僅背景提及。"
        ),
    ),
    RetrievalCase(
        id="P5",
        query="國巨最近好像有講到什麼漲價還是產能調整的事情。報告裡有沒有記錄它法說會說的話？順便問一下有沒有提到 Murata 那邊的狀況作對照。",
        expected_document_ids=(9, 14),
        query_type="cross_document",
        split="test",
        provenance="persona_civil_servant",
        rationale=(
            "d9 記國巨 2026/7/29 法說會（Book-to-Bill 由 1.3 升至 2.2、客戶願付溢價鎖產能）；d14"
            "被動元件專章記 Murata 與台廠供應順位。"
        ),
    ),
    RetrievalCase(
        id="P6",
        query="台灣的景氣燈號那個東西，報告裡有沒有解釋為什麼最近數字看起來不錯、但傳統產業的人都說很慘？",
        expected_document_ids=(19,),
        query_type="semantic",
        split="test",
        provenance="persona_civil_servant",
        rationale=(
            "d19 景氣指標報告討論 AI 相關出口暢旺與消費性電子需求下修並存的結構落差。"
        ),
    ),
    # --- persona_civil_engineer ---
    RetrievalCase(
        id="P7",
        query="美國亞利桑那那個廠，報告裡有沒有講到熟練工班、配管配電技師不夠的問題？",
        expected_document_ids=(11,),
        query_type="lexical",
        split="test",
        provenance="persona_civil_engineer",
        rationale=(
            "d11 廠務專章是全語料唯一討論 Arizona／Fab21 與工班人力的文件。"
        ),
    ),
    RetrievalCase(
        id="P8",
        query="漢唐跟亞翔，報告裡有沒有提到在手工程量或是說接單排到什麼時候？有沒有講到人力吃緊、外包比重上升？",
        expected_document_ids=(11,),
        query_type="lexical",
        split="test",
        provenance="persona_civil_engineer",
        rationale=(
            "d11 廠務專章是唯一同時討論漢唐與亞翔的文件。"
        ),
    ),
    RetrievalCase(
        id="P9",
        query="記憶體那幾家的擴產，報告裡是講蓋新廠還是只是舊廠改機台？有沒有提到廠房本體其實早就蓋好了？",
        expected_document_ids=(21, 11),
        query_type="semantic",
        split="test",
        provenance="persona_civil_engineer",
        rationale=(
            "d21 逐一列出美光維吉尼亞、愛達荷 ID1／ID2、紐約、廣島、銅鑼各廠的性質與時程；d11"
            "廠務專章討論記憶體客戶的廠務擴充與階段。"
        ),
    ),
    RetrievalCase(
        id="P10",
        query="報告裡有沒有提到銅、變壓器這類料件缺貨或交期拉長，會不會拖到擴產進度？",
        expected_document_ids=(18,),
        query_type="lexical",
        split="test",
        provenance="persona_civil_engineer",
        rationale=(
            "d18 記重電設備、變壓器、發電機需求升溫且未完成訂單遠高於客戶存貨。d13 與 d15"
            "出現「變壓器」是在描述電力架構與產品實拍，非缺貨陳述，故排除。"
        ),
    ),
    # --- persona_software_engineer ---
    RetrievalCase(
        id="P11",
        query="HBM4 的部分，報告有沒有寫到 SK Hynix、美光、Samsung 三家誰通到誰的認證、誰落後？",
        expected_document_ids=(9, 21),
        query_type="lexical",
        split="test",
        provenance="persona_software_engineer",
        rationale=(
            "d9 記 SK Hynix HBM4 於 2026Q2 量產出貨與 Samsung 的產品組合調整；d21 記美光"
            "1-beta 製程 HBM4 累計超過 10 億美元、HBM4E 於 2027 年導入。"
        ),
    ),
    RetrievalCase(
        id="P12",
        query="800G 跟 1.6T 光模組的世代交替，報告有沒有提到 EML 或 CW laser 缺不缺貨？穩懋、全新那邊有沒有被點到產能吃緊？",
        expected_document_ids=(16,),
        query_type="lexical",
        split="test",
        provenance="persona_software_engineer",
        rationale=(
            "d16 光通訊專章是唯一系統性討論 EML／CW laser 與 1.6T 世代交替的文件（88 處命中）。"
        ),
    ),
    RetrievalCase(
        id="P13",
        query="MLCC 跟被動元件那塊，報告裡有沒有寫到 AI server 單機用量比一般 server 多幾倍？國巨或禾伸堂有沒有被點名說高階品在漲價或供給緊？",
        expected_document_ids=(14, 9),
        query_type="cross_document",
        split="test",
        provenance="persona_software_engineer",
        rationale=(
            "d14 被動元件專章記各規格的台廠供應順位與市占；d9 記國巨法說會的漲價與Vera Rubin 機櫃 MLCC 搭載數量。"
        ),
    ),
]
