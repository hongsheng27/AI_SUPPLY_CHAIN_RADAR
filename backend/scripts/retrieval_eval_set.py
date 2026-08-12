"""Frozen retrieval evaluation set.

One case is a Chinese research question plus the source documents that can
actually answer it. Expected documents were determined by reading the corpus and
grepping every document discussing the topic, then excluding documents that
mention it without answering.

Splits are drawn by whether the question's author had read the corpus, not at
random:

    dev      34 cases  corpus_informed -- written with knowledge of the contents
    test     34 cases  corpus_blind, but no longer clean: every configuration was
                       measured on it, and two fusion defects were diagnosed from
                       it, so the winner is its own argmax. Now a development set.
    holdout  30 cases  corpus_blind. Written after the configuration was already
                       chosen on dev+test, so that exactly two configurations --
                       the baseline and the choice -- are measured on it, once.
                       One case is worth 3.3 points.

Three figures are reported together, declared before the holdout was measured,
because a single recall number hides which kind of improvement happened: macro
recall (mean over cases, the headline), micro recall (total hits over total
expected, which weights multi-document cases by their size), and hit rate (the
share of questions retrieving at least one correct source). On the test split the
chosen configuration raised macro recall by 12.7 points while leaving hit rate
unchanged, so the gain there was entirely in completing two-source answers.

Why that boundary. A question written after reading the corpus tends to reuse its
vocabulary, which makes retrieval easier than it would be in use, and such a
question can never reveal what the corpus is missing. Labelling happens after the
question is written and does require reading the corpus, which is unavoidable and
does not compromise the question's independence; what matters is that labels were
frozen before any retrieval ran.

`provenance` is enforced, not advisory: a corpus_informed case cannot sit in the
test split.

Query mix drifted from the 40/40/20 lexical/semantic/cross-document target that
was declared before labelling: the test half lands at 29/41/29. Authors asked to
avoid demanding precise statistics naturally produced fewer identifier-bearing
questions. Lexical queries are where BM25 has an advantage, so its measured
contribution here will read lower than on a mix with the declared share -- an
artefact of composition, not of BM25 performing worse.

Queries are frozen. outputs/eval/query-embeddings.json keys on the query string,
so editing one discards an embedding already paid for.
"""

from dataclasses import dataclass

# Splits whose numbers are reported. dev is for choosing what to build, so a
# question written with the corpus in hand is allowed there and nowhere else.
FROZEN_SPLITS = ("test", "holdout")
QUERY_TYPES = ("lexical", "semantic", "cross_document")


@dataclass(frozen=True)
class RetrievalCase:
    id: str
    query: str
    expected_document_ids: tuple[int, ...]
    query_type: str
    split: str
    # Whether the author had read the corpus. Gates which split a case
    # may belong to; see the module docstring.
    provenance: str
    rationale: str


RETRIEVAL_CASES = [
    # ============ dev: authored with knowledge of the corpus ==============
    # --- lexical ---
    RetrievalCase(
        id="R01",
        query="哪些記憶體廠商正在轉進 1-gamma 製程？",
        expected_document_ids=(20, 21),
        query_type="lexical",
        split="dev",
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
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
        provenance="corpus_informed",
        rationale=(
            "d22 經營層明述先進封裝產能受限載板供應；d24 為載板供應面專題。"
        ),
    ),

    # ============ test: authored without knowledge of the corpus ==========
    RetrievalCase(
        id="U1",
        query="揚博最近股票漲幅很高，我看他營收創新高，主要訂單來源為何，他是切入哪一塊市場",
        expected_document_ids=(7, 12),
        query_type="cross_document",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d7 整份是揚博，點名訂單來源（勝宏下修、臻鼎-KY／深南／景旺填補、景碩與南電洽談）與在手金額；d12 定位它為 HDI"
            "濕製程設備、橫跨載板與 PCB。股價漲幅與月營收語料沒有，該部分本題不可能答出，保留在問句中作為真實雜訊。"
        ),
    ),
    RetrievalCase(
        id="U2",
        query="勝宏科 是大陸廠商嗎，聽說最近掉單？是真的嗎？那會影響到揚博產線出貨嗎？",
        expected_document_ids=(8, 7, 12),
        query_type="cross_document",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d8 記勝宏因誠信問題遭 NVIDIA 砍單，並說明轉單對揚博為中性；"
            "d7 記勝宏設備訂單下修與空缺由臻鼎-KY、深南、景旺填補；"
            "d12 記勝宏大幅擴產，與砍單形成張力，時點較早。"
        ),
    ),
    RetrievalCase(
        id="U3",
        query="美光財報後表示簽訂了長約？代表有機會突破長年記憶體類股景氣循環嗎",
        expected_document_ids=(21, 9),
        query_type="semantic",
        split="test",
        provenance="corpus_blind",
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
        provenance="corpus_blind",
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
        provenance="corpus_blind",
        rationale=(
            "d8 記台積電 CoWoS 產能外溢至日月光與擴產規模；d12 記與矽品的分工及受惠的兩個結構性原因；d9 記 2026Q2"
            "財務與產能利用率。原問句另要求計算合理股價區間，屬設計上拒答的範圍，已移除。"
        ),
    ),
    RetrievalCase(
        id="P1",
        query="我記得去年有聽人說做那個 AI 伺服器要用的載板，欣興跟南電一直缺料、產能排到很滿。報告裡有講到現在到底還缺不缺嗎？",
        expected_document_ids=(9, 24),
        query_type="semantic",
        split="test",
        provenance="corpus_blind",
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
        provenance="corpus_blind",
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
        provenance="corpus_blind",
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
        provenance="corpus_blind",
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
        provenance="corpus_blind",
        rationale=(
            "d19 景氣指標報告討論 AI 相關出口暢旺與消費性電子需求下修並存的結構落差。"
        ),
    ),
    RetrievalCase(
        id="P7",
        query="美國亞利桑那那個廠，報告裡有沒有講到熟練工班、配管配電技師不夠的問題？",
        expected_document_ids=(11,),
        query_type="lexical",
        split="test",
        provenance="corpus_blind",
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
        provenance="corpus_blind",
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
        provenance="corpus_blind",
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
        provenance="corpus_blind",
        rationale=(
            "d18 記重電設備、變壓器、發電機需求升溫且未完成訂單遠高於客戶存貨。d13 與 d15"
            "出現「變壓器」是在描述電力架構與產品實拍，非缺貨陳述，故排除。"
        ),
    ),
    RetrievalCase(
        id="P11",
        query="HBM4 的部分，報告有沒有寫到 SK Hynix、美光、Samsung 三家誰通到誰的認證、誰落後？",
        expected_document_ids=(9, 21),
        query_type="lexical",
        split="test",
        provenance="corpus_blind",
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
        provenance="corpus_blind",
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
        provenance="corpus_blind",
        rationale=(
            "d14 被動元件專章記各規格的台廠供應順位與市占；d9 記國巨法說會的漲價與Vera Rubin 機櫃 MLCC 搭載數量。"
        ),
    ),
    RetrievalCase(
        id="N25",
        query="你們報告裡有沒有講到水冷的 quick disconnect 或冷板是誰在供？奇鋐之外還有點到哪幾家？",
        expected_document_ids=(13,),
        query_type="lexical",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d13 電源架構專章七段討論水冷板數量隨平台變化、分歧管潔淨度要求提高導致產能吃緊，並列出合格供應商。"
        ),
    ),
    RetrievalCase(
        id="N26",
        query="雲端大廠資本支出那份，有沒有明講哪些錢是花在土地、機電、變電、冷卻這些基礎設施？漢唐、亞翔那種廠務工程有被連起來講嗎？",
        expected_document_ids=(11,),
        query_type="cross_document",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d11 廠務專章是唯一同時討論建廠投資結構與漢唐、亞翔的文件。"
        ),
    ),
    RetrievalCase(
        id="N27",
        query="AI 伺服器電源那塊，報告裡有沒有提到台達電以外的第二供應來源？像是誰在切進去、有沒有寫已經過認證？",
        expected_document_ids=(13,),
        query_type="lexical",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d13 記 5.5kW BBU 由順達與新盛力供應、高壓 25kW 新盛力進度稍好並已導出架構給台達驗證。"
        ),
    ),
    RetrievalCase(
        id="N28",
        query="奇鋐跟雙鴻，報告裡有沒有分開講他們在冷水板和 CDU 的角色？誰吃 cold plate、誰吃 CDU、誰吃 manifold？",
        expected_document_ids=(13, 8),
        query_type="cross_document",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d13 電源架構專章對散熱分工有專節；d8 記 AMD MI450 機櫃每台搭載 102 片 cold plate"
            "與供應商。"
        ),
    ),
    RetrievalCase(
        id="N29",
        query="記憶體報告裡對 HBM4 的量產時間點，SK Hynix、Samsung、美光三家自己講的跟研調機構的看法有沒有落差？",
        expected_document_ids=(9, 21),
        query_type="cross_document",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d9 記 SK Hynix HBM4 於 2026Q2 量產出貨與 Samsung 產品組合調整；d21 記美光"
            "1-beta HBM4 累計超過 10 億美元、HBM4E 於 2027 導入。"
        ),
    ),
    RetrievalCase(
        id="N30",
        query="液冷跟氣冷的配比，報告裡有給 2026 到 2027 的滲透率數字嗎？是講整體 AI 伺服器出貨的百分比，還是只講 NVIDIA 那幾個平台？",
        expected_document_ids=(13, 8),
        query_type="semantic",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d13 電源架構專章討論液冷配置與各平台；d8 記 AMD MI450 Helios 機櫃液冷散熱滲透率約 80%。"
        ),
    ),
    RetrievalCase(
        id="N31",
        query="封測那份有沒有提到日月光的先進封裝產能利用率？還有力成或矽格有沒有被寫進來當分流的第二家？",
        expected_document_ids=(9, 12),
        query_type="semantic",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d9 記日月光 2026Q2 封測產能利用率提升至 80~85%；d12 記日月光與矽品的前後段分工及受惠原因。"
        ),
    ),
    RetrievalCase(
        id="N32",
        query="台灣景氣指標那份報告，有沒有把電子零組件的出口訂單或外銷訂單成長率拆出來？有沒有提到跟半導體資本支出的領先落後關係？",
        expected_document_ids=(19,),
        query_type="semantic",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d19 景氣指標報告討論外銷訂單、次產業出口成長率與領先指標的關係。"
        ),
    ),
    RetrievalCase(
        id="N33",
        query="報告裡有沒有寫到 2026 年 GB300 或後續那個 rack 級平台，單櫃功耗到底是抓多少 kW？我要的是報告裡明確寫的數字。",
        expected_document_ids=(13,),
        query_type="lexical",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d13 電源架構專章大量討論各平台單櫃功耗與電源規格；其他文件僅背景提及。"
        ),
    ),
    RetrievalCase(
        id="N34",
        query="光通訊那塊，報告怎麼解釋為什麼資料中心內部要從銅線換成光？有沒有寫到銅在什麼距離或速率之後就撐不住？",
        expected_document_ids=(23,),
        query_type="semantic",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d23 記 Broadcom 在 scale up 架構提供 DAC 與 CPC 銅連接方案、並說明 224G 至 448G"
            "SerDes 世代的適用範圍。"
        ),
    ),
    RetrievalCase(
        id="N35",
        query="ASML 在報告裡有被引用嗎？如果有，是它自己的法說會說法，還是別人轉述的？",
        expected_document_ids=(20, 19),
        query_type="semantic",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d20 是 ASML 法說會摘要（一手轉錄）；d19 景氣指標報告中對 ASML 的提及屬第三方轉述。"
        ),
    ),
    RetrievalCase(
        id="N36",
        query="台灣景氣指標那部分的判斷，報告是引用官方數據還是研究機構自己做的解讀？",
        expected_document_ids=(19, 10),
        query_type="semantic",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d19 同時包含官方出口統計與定錨的解讀；d10 總經專章為研究機構自身的分析。"
        ),
    ),
    RetrievalCase(
        id="N37",
        query="我聽到一個比較負面的消息，說被動元件今年被砍單，國巨那邊標準品的價格撐不住。報告裡有寫到被動元件的需求狀況嗎？",
        expected_document_ids=(9, 8),
        query_type="cross_document",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d9 記國巨法說會訂單出貨比由 1.3 升至 2.2 且客戶願付溢價鎖產能，與砍單傳聞相反；d8 記轉單邏輯。"
        ),
    ),
    RetrievalCase(
        id="N38",
        query="我聽說功率元件那邊 Nexperia、Infineon 這些不太好，但台半、富鼎這種台廠反而有轉單進來。報告裡對功率元件的狀況有寫嗎？",
        expected_document_ids=(15, 9),
        query_type="cross_document",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d15 功率元件專章討論 Nexperia、Infineon 與台廠的分工與轉單；d9 記富鼎 2026Q2 營收受惠 AI"
            "伺服器電源需求。"
        ),
    ),
    RetrievalCase(
        id="N39",
        query="報告有沒有提到 AI 晶片用的載板或封裝基板，尺寸做大之後會出現什麼新問題？我直覺想到熱膨脹或翹曲。",
        expected_document_ids=(24,),
        query_type="semantic",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d24 記 EMIB-T 載板因矽橋鍵合產生 NCF 殘膠溢出、需冷雷射清除且影響良率，以及面積層數增加導致良率下滑。"
        ),
    ),
    RetrievalCase(
        id="N40",
        query="ASML 的 High-NA EUV 報告裡有沒有講到它換來什麼、又付出什麼代價？我聽說曝光視野會變小。",
        expected_document_ids=(20, 22),
        query_type="semantic",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d20 記 High-NA EXE:5200B 已導入 Intel 18A 量產，以及台積電 A14 不導入 High-NA"
            "而改以光罩護膜延長 Low-NA 壽命；d22 記 Intel 14A 可望導入更多 High-NA。"
        ),
    ),
    RetrievalCase(
        id="N41",
        query="記憶體這邊，報告裡有沒有寫他們是把舊產線改機去做新規格，還是真的開新產能？",
        expected_document_ids=(21, 9),
        query_type="semantic",
        split="test",
        provenance="corpus_blind",
        rationale=(
            "d21 逐一列出美光維吉尼亞、愛達荷、紐約、廣島、銅鑼各廠的性質與時程；d9 記 Samsung 與 SK Hynix"
            "以製程轉進增加位元數產出。"
        ),
    ),
    # ===== holdout: authored blind, measured once, two configurations =====
    RetrievalCase(
        id="H01",
        query=(
            "TSMC那個先進封裝CoWoS，聽說產能一直吃緊，報告裡有沒有講到底是哪裡卡住，是設備不夠還是人力不夠？這個會不會拖累到台積電接單？"
        ),
        expected_document_ids=(12, 24),
        query_type="cross_document",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d12 指 CMP 是 SoIC 良率的關鍵瓶頸站點，磨太多或太少都失敗，窗口很窄；"
            "d24 記 AI 晶片尺寸放大使載板層數增加、良率下滑而耗損更多產能。兩份都答「卡在"
            "製程良率而非單純設備」。"
        ),
    ),
    RetrievalCase(
        id="H02",
        query=(
            "我聽廣播說HBM現在很搶手，SK Hynix跟三星在搶這塊，報告有沒有比較這兩家誰比較有優勢？台廠像南亞科有沒有機會分到一杯羹？"
        ),
        expected_document_ids=(9, 21),
        query_type="cross_document",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d9 記 HBM4 於 2026Q2 量產、HBM4E 送樣，並記南亞科與 Qual"
            "comm 合作開發客製化堆疊式 DRAM；d21 記 HBM 迭代消耗更多產能導致供"
            "需短缺。"
        ),
    ),
    RetrievalCase(
        id="H03",
        query=(
            "欣興跟南電這兩家做ABF載板的，現在報告怎麼看，之前疫情缺貨那種盛況還會不會回來，還是產能都過剩了？"
        ),
        expected_document_ids=(24, 12),
        query_type="cross_document",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d24 記載板廠產能皆已滿載、陸續上修資本支出加速擴產，直接回答「不是過剩」；d12"
            " 列 ABF Supplier CAPEX（欣興 200→480 億）。"
        ),
    ),
    RetrievalCase(
        id="H04",
        query=(
            "我看新聞說Intel在苦撐，報告有沒有提到Intel的先進製程到底進度如何，還有它跟台積電的差距有沒有縮小一點？"
        ),
        expected_document_ids=(22,),
        query_type="lexical",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d22 為英特爾財報電話會議摘要，Intel 出現 42 次，含 18A 產能爬坡與"
            " 14A 開發進度。"
        ),
    ),
    RetrievalCase(
        id="H05",
        query=(
            "健鼎跟台光電這種PCB跟CCL的，是不是因為AI伺服器規格提高才跟著沾光，報告有講這個邏輯嗎？"
        ),
        expected_document_ids=(9,),
        query_type="lexical",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d9 記 M8 規格 CCL 板材出貨佔比提高改善產品組合，M9 將應用於 HGX "
            "準系統 UBB 底板，正是「規格提高帶動」的邏輯。健鼎全語料 0 次，台光電僅 d9"
            " 出現。"
        ),
    ),
    RetrievalCase(
        id="H06",
        query=(
            "力成跟日月光這兩家做封測的，現在CoWoS跟先進封裝這麼夯，他們兩家在裡面扮演什麼角色，是搶食那塊還是被台積電自己吃掉了？"
        ),
        expected_document_ids=(12, 9),
        query_type="cross_document",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d12 的 OSAT 段落記日月光與矽品受惠台積電擴大委外 CoWoS，並列力成 F"
            "OPLP 良率約 95%；d9 記超豐擴充 Flip Chip / Bumping "
            "產能與 FOPLP 試產時程。"
        ),
    ),
    RetrievalCase(
        id="H07",
        query=(
            "我聽說做散熱的奇鋐跟營邦最近很紅，是因為AI伺服器發熱量太大要用液冷，報告裡有沒有具體講這個轉變，還是只是題材？"
        ),
        expected_document_ids=(13,),
        query_type="lexical",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d13 有奇鋐（3017）專節與財測，並記 VR 平台導入更完整的 Fanless "
            "液冷架構、液冷從 GPU 擴展至 Switch。"
        ),
    ),
    RetrievalCase(
        id="H08",
        query=(
            "鴻海現在也跳下去做AI伺服器，跟廣達緯穎這些老牌ODM比起來，報告怎麼看鴻海這個新兵的位置？"
        ),
        expected_document_ids=(19,),
        query_type="lexical",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d19 記鴻海、廣達的 GB300 NVL72 機櫃出貨量持續爬坡並將迭代至 Ver"
            "a Rubin。語料未直接評價鴻海的競爭定位，僅記兩家並列出貨，所以只標這一份。"
        ),
    ),
    RetrievalCase(
        id="H09",
        query=(
            "家登做EUV的載具，聽起來很小眾但很賺，報告有沒有講它跟ASML之間的關係穩不穩，訂單會不會被卡脖子？"
        ),
        expected_document_ids=(20,),
        query_type="lexical",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d20 記家登 EUV Pod 出貨量隨台系晶圓代工廠擴充先進製程同步成長、台南樹谷"
            "二期已開始出貨，並記其 High-NA EUV Pod 供應。"
        ),
    ),
    RetrievalCase(
        id="H10",
        query=(
            "CoWoS那個中介層interposer產能一直被講成瓶頸，可是我蓋過廠房，廠房蓋好就是蓋好了，為什麼台積電不能像蓋一棟新樓一樣把CoWoS產能快速衝上去？報告裡有沒有解釋是設備交期的問題，還是製程良率爬升本身就快不了？"
        ),
        expected_document_ids=(12, 17),
        query_type="cross_document",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d12 記 hybrid bonding 完全無空隙、無法容忍任何 particle"
            "，潔淨度與 CMP 窗口決定良率；d17 的 Q1 直接回答更大面積不會採用整片 i"
            "nterposer 而改用有機材質加 RDL 增層。"
        ),
    ),
    RetrievalCase(
        id="H11",
        query=(
            "欣興跟南電做ABF載板，報告會不會提到ABF這個材料本身供應吃緊，還是說瓶頸其實是在載板廠自己的產能跟良率，不是原料端？"
        ),
        expected_document_ids=(24, 12),
        query_type="cross_document",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d24 記 EMIB-T 載板在 ABF 增層結構挖溝槽、矽橋鍵合後 NCF 殘膠溢"
            "出需冷雷射清除導致良率受影響 —— 瓶頸在製程不在原料；d12 列各家 ABF 產能"
            "與資本支出。"
        ),
    ),
    RetrievalCase(
        id="H12",
        query=(
            "我一直不懂，為什麼AI伺服器機櫃要衝到液冷，氣冷的散熱片跟風扇不是已經很成熟的技術嗎？奇鋐在液冷這塊的角色是做什麼零件，快接頭還是冷板？"
        ),
        expected_document_ids=(13,),
        query_type="semantic",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d13 列 switch tray 水冷板數量與單價（GB300 四片約 800 U"
            "SD 對 VR200 單一大模組約 1500 USD），並記 VR200 分歧管合格"
            "供應商台廠含奇鋐 —— 同時答「哪個零件」。"
        ),
    ),
    RetrievalCase(
        id="H13",
        query=(
            "台達電跟力智這種做電源的公司，在AI機櫃裡負責的是市電轉直流那一段，還是機櫃內部再分壓的那一段？機櫃供電從480V直接送到晶片旁邊，中間的降壓損耗報告有沒有討論？"
        ),
        expected_document_ids=(13, 15),
        query_type="cross_document",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d13 以 800V HVDC 推動電源與 BBU 規格升級為主軸；d15 記力智於"
            " 800V HVDC 電源架構所扮演的供應鏈角色。"
        ),
    ),
    RetrievalCase(
        id="H14",
        query=(
            "亞翔跟嘉基科技這種做無塵室工程的公司，報告會不會分析台積電擴廠的實際工期瓶頸不是設備而是無塵室這種土建加機電的部分？畢竟我蓋過廠房，知道無塵室的空調跟管路施工比機台安裝還花時間。"
        ),
        expected_document_ids=(11,),
        query_type="lexical",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d11 標題即為「先進製程與廠務｜Agentic AI 引發先進製程短缺，無塵室成為"
            "瓶頸」，列台灣與美國建廠的廠務金額拆解，並記訂單從嫡系外溢至亞翔。問句提到的嘉基科技"
            "實為 d16 的光引擎 socket 廠，與無塵室無關。"
        ),
    ),
    RetrievalCase(
        id="H15",
        query=(
            "PCB濕製程設備商像牧德做的是檢測還是真的蝕刻設備？我不太懂為什麼PCB這種相對成熟的產業還會有設備瓶頸，是不是因為AI伺服器板子層數暴增，舊設備根本鑽不了那麼多層的孔？"
        ),
        expected_document_ids=(12,),
        query_type="lexical",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d12 的 PCB 設備供應鏈表把牧德列為 AOI 檢測、揚博列為濕製程，並記新一代"
            " AI 伺服器板子規格與層數提升不少，對良率與產能消耗變大。"
        ),
    ),
    RetrievalCase(
        id="H16",
        query=(
            "聯電這種二三線晶圓廠在AI供應鏈裡角色是什麼，是做電源管理IC還是類比IC這種輔助晶片，還是完全沾不到AI這塊，報告會不會把成熟製程跟AI需求硬掰在一起？"
        ),
        expected_document_ids=(9, 17),
        query_type="cross_document",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d17 直接回答聯電那種成熟製程其實比較沒有那麼直接的相關性；d9 記聯電 2026"
            "Q2 營運數字與成長原因。"
        ),
    ),
    RetrievalCase(
        id="H17",
        query=(
            "我很好奇MLCC像國巨、禾伸堂這些在AI伺服器板子上用量暴增的原因，是因為電流暴衝需要更多電容穩壓，還是純粹板子面積變大所以顆數變多？這是電性問題還是純粹尺寸問題？"
        ),
        expected_document_ids=(14,),
        query_type="semantic",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d14 先列三類被動元件的功能（電容穩定電壓、儲能、濾波），再以 VR200 逐 t"
            "ray 列 MLCC 用量與機櫃功耗對照 —— 恰好同時回答電性與數量兩面。"
        ),
    ),
    RetrievalCase(
        id="H18",
        query=(
            "Lumentum在資料中心內部光纖互連的角色，報告會不會解釋為什麼銅纜在機櫃之間已經不夠用，是訊號衰減的物理限制，還是純粹頻寬需求問題？"
        ),
        expected_document_ids=(16,),
        query_type="lexical",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d16 列光模組各環節供應商（Lumentum 屬 EML）並記雷射供給缺口由 25"
            "~30% 擴大至超過 30%。銅纜距離極限這一段語料未涵蓋，所以只標這一份。"
        ),
    ),
    RetrievalCase(
        id="H19",
        query=(
            "台達電這種做電源的，在GPU機櫃裡的固態變壓器或是HVDC那條路線，報告有沒有提到這是不是要整棟資料中心的供電系統重新設計，而不只是換個電源供應器就好？"
        ),
        expected_document_ids=(13,),
        query_type="semantic",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d13 以 800V HVDC 帶動 AI 伺服器電源架構改變為主軸，並記新盛力從 "
            "±400V 往 800V 認證、緯穎與台達合作展出 HVDC。"
        ),
    ),
    RetrievalCase(
        id="H20",
        query=(
            "我想知道穩懋跟天虹這種砷化鎵代工廠在AI供應鏈裡卡在哪個環節，是給AI伺服器的光通訊雷射用的磊晶，還是給其他射頻元件用，跟資料中心到底有沒有直接關係？"
        ),
        expected_document_ids=(16, 12),
        query_type="cross_document",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d16 記 GaAs 1060nm VCSEL 與 CW Laser 磊晶代工，並說"
            "明可槓桿成熟 GaAs 供應鏈以避開 InP 瓶頸；d12 提及天虹的設備布局。"
        ),
    ),
    RetrievalCase(
        id="H21",
        query=(
            "揚博、勝宏、景旺這幾家中國PCB廠跟健鼎、金像電這些台廠比起來，報告會不會分析他們在AI伺服器板子上能不能做到相同的層數跟孔徑精度，還是說先進AI板子目前還是卡在台廠手上？"
        ),
        expected_document_ids=(12, 7),
        query_type="cross_document",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d12 記牧德受惠大客戶勝宏與臻鼎擴產、揚博 HDI 濕製程設備出貨，並記板子層數提"
            "升；d7 同時出現揚博、勝宏、景旺。"
        ),
    ),
    RetrievalCase(
        id="H22",
        query=(
            "想確認一下欣興跟南電在ABF substrate這塊，報告是怎麼定位兩家的差異的——是產能規模的問題，還是良率跟技術世代的問題？"
        ),
        expected_document_ids=(17, 12),
        query_type="cross_document",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d17 的 Q2 把欣興、景碩、南電並列討論玻璃核心載板分工（載板廠不買 TGV 設"
            "備，等核心層做好才做 ABF 增層）；d12 列三家的資本支出差距。"
        ),
    ),
    RetrievalCase(
        id="H23",
        query=(
            "液冷這件事，如果報告討論到奇鋐跟台達電同時受惠，它是怎麼切開兩家角色的——一個做thermal module一個做power，還是有重疊的地方？"
        ),
        expected_document_ids=(13,),
        query_type="semantic",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d13 同時有奇鋐的散熱專節與台達的 BBU / HVDC 討論，且記 VR200 "
            "分歧管合格供應商含奇鋐與台達 —— 兩家在分歧管上確實重疊。"
        ),
    ),
    RetrievalCase(
        id="H24",
        query=(
            "想問報告怎麼解釋PCB跟CCL的傳導關係——像台光電這種上游材料廠，它的漲價或缺貨會不會直接卡住健鼎、金像電這些下游PCB廠的出貨節奏？"
        ),
        expected_document_ids=(9,),
        query_type="semantic",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d9 記為反映銅箔、玻纖布、樹脂、膠片等原材料成本上升而於 2026Q2 調漲產品報"
            "價、將成本轉嫁給客戶 —— 直接是上游漲價往下游傳導的機制。"
        ),
    ),
    RetrievalCase(
        id="H25",
        query=(
            "如果NVIDIA下一代平台的功耗持續往上，報告對電源這條線像台達電、力智、新盛力的討論重點是放在power semiconductor的效率提升，還是整個power architecture的轉換？"
        ),
        expected_document_ids=(13, 15),
        query_type="cross_document",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d13 的主軸是架構轉換（800V HVDC 與 BBU 規格升級），並列新盛力在 "
            "5.5kW 與 25kW 的 share；d15 記功率元件端的需求與力智角色。"
        ),
    ),
    RetrievalCase(
        id="H26",
        query=(
            "力成跟超豐這種OSAT，在先進封裝這波裡報告怎麼定位它們——是完全被排除在CoWoS這種高階封裝之外，還是有分到一部分像testing的角色？"
        ),
        expected_document_ids=(12, 9),
        query_type="cross_document",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d12 記力成 FOPLP 良率約 95% 但初期只封裝結構較簡單的晶片，並列日月光"
            "與矽品的 CoPoS / FOPLP 分工；d9 記超豐擴充 Flip Chip /"
            " Bumping 與封裝測試產能接近滿載。"
        ),
    ),
    RetrievalCase(
        id="H27",
        query=(
            "想確認華通、臻鼎-KY這些做HDI軟板的廠商，跟AI server這條主線的關聯度報告怎麼講的——它們吃到的比較多是伺服器本體訂單，還是靠手機消費性電子那條線比較多？"
        ),
        expected_document_ids=(12, 9),
        query_type="cross_document",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d12 把臻鼎列入 ABF Supplier CAPEX（60→160 億），即從軟"
            "板跨入載板；d9 記臻鼎-KY 量產品質問題被市場放大檢視。華通與「軟板」二詞全語料"
            " 0 次。"
        ),
    ),
    RetrievalCase(
        id="H28",
        query=(
            "家登這種做半導體載具FOUP的公司，報告裡把它歸類在先進封裝還是先進製程那條線上，邏輯是什麼？"
        ),
        expected_document_ids=(20,),
        query_type="semantic",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d20 把家登放在先進製程脈絡：EUV Pod 出貨隨台系晶圓代工廠擴充先進製程產能"
            "成長，並隨美系 IDM 先進製程爬坡受惠。FOUP 一詞全語料 0 次。"
        ),
    ),
    RetrievalCase(
        id="H29",
        query=(
            "想問報告怎麼看穩懋這類化合物半導體廠，它們在AI這波裡的角色跟純矽的邏輯像台積電、聯電有什麼不同？"
        ),
        expected_document_ids=(16,),
        query_type="semantic",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d16 說明 EML 需多次磊晶而供應商集中於少數美系 IDM 與日系廠，CW La"
            "ser 降低磊晶次數讓更多具磊晶能力的廠商得以承接 —— 化合物半導體的邏輯是材料與"
            "磊晶能力，不是製程節點。"
        ),
    ),
    RetrievalCase(
        id="H30",
        query=(
            "惠特跟牧德這種設備廠，報告在講先進封裝設備需求時，是把它們定位成CoWoS良率把關檢測的角色，還是製程本身像bonding的角色比較重？"
        ),
        expected_document_ids=(12,),
        query_type="semantic",
        split="holdout",
        provenance="corpus_blind",
        rationale=(
            "d12 的 OSAT 段落記今年初開始擴產、切入相關站點的檢測設備商會持續受惠客戶建"
            "置產能，PCB 設備表也把牧德列為 AOI 檢測 —— 定位在檢測。"
        ),
    ),
]


def _check() -> None:
    """The docstring called provenance enforced; this is what enforces it.

    It said so for a while with nothing behind it, which is the same failure as a
    comment describing an intention the code does not carry out.
    """

    seen: set[str] = set()

    for case in RETRIEVAL_CASES:
        if case.id in seen:
            raise ValueError(f"Duplicate case id {case.id!r}.")

        seen.add(case.id)

        if case.split in FROZEN_SPLITS and case.provenance != "corpus_blind":
            raise ValueError(
                f"{case.id} sits in the {case.split!r} split with provenance "
                f"{case.provenance!r}. A question written by someone who had read "
                "the corpus reuses its vocabulary, so it measures how well the "
                "retriever handles the author, not the reader."
            )

        if not case.expected_document_ids:
            raise ValueError(
                f"{case.id} expects no document. A question the corpus cannot "
                "answer has no recall to measure and belongs in the unanswerable "
                "set, where the behaviour to check is an honest refusal."
            )

        if len(set(case.expected_document_ids)) != len(case.expected_document_ids):
            raise ValueError(f"{case.id} repeats an expected document.")

        if case.query_type not in QUERY_TYPES:
            raise ValueError(f"{case.id} has unknown query_type {case.query_type!r}.")

        if not case.rationale.strip():
            raise ValueError(
                f"{case.id} records no rationale. An expected-document list with "
                "no stated evidence cannot be re-checked, and a label nobody can "
                "re-check is indistinguishable from one fitted to a result."
            )


_check()
