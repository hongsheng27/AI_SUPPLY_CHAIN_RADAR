# Week 10 — Thesis 端到端：敘事 → 拆解 → 確認 → 批次證據對應

> 定位：功能 MVP 下半場。把 Week 7 的「手寫 seed + 單筆 mapping 腳本」升級成
> 使用者可在 UI 完成的完整流程：貼一段 raw narrative → AI 拆成 assumptions（draft）
> → 使用者確認（confirmed）→ 對定錨語料批次 mapping → per-assumption 證據與缺口報告。
> 不需要改 SSOT schema：raw_narrative、thesis_status、ThesisAssumption、ThesisImpact 都已存在。
> 硬邊界不變：不產生整體 verdict；「驗證理論」= per-assumption 證據對應 + 缺口報告。
>
> **狀態（2026-08-05）：本週未實作。專案暫停於 Week 9 基準（commit `737174e`）。**
> 本文件已依 2026-08-05 的完整設計討論修訂，§2 的每項定案都附了理由。
> 接手時直接照本文件做，不需要重新推導。候選策略的完整論證篇幅較長，
> 移至 `docs/future-iterations.md`（§14）。

## 1. 本週目標

一個使用者真的能用的理論驗證迴圈：以定錨語料為證據池，
從一段自然語言敘事走到每條 assumption 的證據狀態畫面。

## 2. 定案的設計

### 2.1 assumption 證據狀態：五態，讀取時計算，絕不落庫

補完 SSOT §7.2 的註解。**只看 `impact=support` / `weaken` 的方向列；
`neutral` / `unclear` 僅在明細呈現，不影響 1–4 的判定。**

| enum 成員 | JSON 值 | 條件 | 意思 |
|---|---|---|---|
| `MISSING` | `missing_evidence` | 完全沒有 `ThesisImpact` 列 | 沒掃到 / 還沒對應過。不代表被反駁 |
| `SUPPORTED` | `supported_by_current_evidence` | 有 `support`、無 `weaken` | 目前只有一致方向的證據 |
| `CHALLENGED` | `challenged_by_current_evidence` | 有 `weaken`、無 `support` | 目前只有反向的證據 |
| `MIXED` | `mixed_evidence` | `support` 與 `weaken` 並存 | 兩邊都有，要讀明細 |
| `INCONCLUSIVE` | `inconclusive_evidence` | 有列，但全部是 `neutral`/`unclear` | **掃過了，但沒有任何方向性證據** |

判定順序即上表 1→5（early return）。實作已存在：
`backend/app/services/thesis_service.py` 的 `derive_assumption_evidence_state`。

**為什麼是五態而不是四態**：本文件早期版本把「只有 neutral/unclear」併入 `missing`，
那個定義作廢 —— 它與 SSOT §7.2、現有 code、`docs/evaluation.md`、
`docs/frontend-ui-regeneration-prompt.md`、`week-07.md`、`week-08.md` 及
`test_workspace_api.py` 共六處衝突。更重要的是語義：**「完全沒掃到」與「掃了上千筆
但全部無方向」對使用者的下一步動作完全不同** —— 前者是去補資料，後者是懷疑假設寫得
太模糊、或語料真的不談這件事。批次 mapping 上線後 `ThesisImpact` 會從 1 列變成上千列，
這個區別更重要。

命名以 code 為準。`by_current_evidence` 後綴是刻意的邊界宣告（強調這是「目前證據的
組成」而非「這條假設成立」），不要改掉。

**API 與 UI 必須用同一條規則。** 目前同一條 missing 計數在三處各自實作：

```text
backend/app/services/thesis_read_service.py:63   theses 列表 missing_evidence_count
backend/app/services/dashboard_service.py:59     首頁 missing_assumption_count
backend/app/services/weekly_report_service.py:83 週報 "Assumptions missing evidence"
```

本週要抽成共用函式（放 `thesis_service.py`，與 `derive_assumption_evidence_state`
同層），三處改呼叫。批次 mapping 會第一次讓這些數字從 1 變成上千，現在統一最便宜。

順帶要修的前端 bug（與態數無關）：`frontend/app/theses/[thesisId]/page.tsx:86`
每個 impact chip 硬寫 `semantic-chip--support`，所以 `weaken`/`neutral`/`unclear`
全部顯示成綠色。目前只有 1 筆 impact 剛好是 support 所以還沒暴露，批次上線後畫面會
一片綠，看起來像 AI 在說「全部支持」。次要：同檔 `:10-16` 的 `evidenceClass()`
把 `mixed_evidence` 也套 missing 配色。

### 2.2 敘事拆解的輸出契約

拆解結果的 Pydantic 格式同時是三樣東西：給 Claude 的 tool schema（由
`model_json_schema()` 生成，只有一份真相）、寫入 DB 前的驗證關卡、以及邊界宣告
（格式裡沒有 verdict 欄位，AI 就沒有地方寫結論）。

```text
拆解結果
  title        AI 產生草稿，使用者可在確認畫面編輯（見 §2.4）
  assumptions  1~6 條，每條包含：
                 description        那句假設本身
                 related_node_name  對應的供應鏈節點名稱（字串，可為 null）
                 importance         high / medium / low（沿用既有 ImpactWeight enum）
```

`model_config = ConfigDict(extra="forbid")`，與既有 `ThesisImpactMappingResult` 一致
—— Claude 若自己多加 `verdict` / `recommendation` 之類欄位會直接驗證失敗，
而不是被靜靜吞掉。

**明確不放的欄位**：任何整體 thesis 的 verdict / score / probability / status、
buy/sell/target price、`evidence_state`（讀取時推導）、`thesis_id` / `assumption_id`
（寫入時由程式決定）。

**節點為什麼用名稱字串而不是 id**：`related_node_id` 是資料庫內部數字，AI 猜一定會
猜錯，而猜錯的後果是外鍵指到別的節點、錯得無聲無息。沿用抽取那邊已在用的做法：
AI 給名字，程式用精確比對換 id（`services/graph_mapping.py` 的 `find_node_exact`）。

節點欄位有具體用途 —— 就是 §2.5 的候選過濾。**假設沒有對應節點時，那個過濾就只剩
語意相似一項**，品質會掉。所以這不是裝飾欄位。

**`importance` 不是投資判斷**：它描述的是使用者自己那段敘事的內部結構（哪一條塌了
整個理論就塌），不是「這個機會多好」。用途是畫面排序與缺口優先級。

**thesis 的 `description` 本週不用**：保持可空、AI 不寫。使用者原話已存在
`raw_narrative`，那本身就是最好且最真實的說明；多一個 AI 自由文字欄位只是多開一個
越界的口子（自由文字最容易長出「這個理論的邏輯鏈相當完整」這種變相整體判斷）。
畫面改成顯示 `raw_narrative`（目前 `theses/[thesisId]/page.tsx:49` 顯示
`description`，永遠是 fallback 文字）。

**條數：下界 1、上界 6。** 上界是硬性驗證，保護的是使用者的注意力 —— 使用者必須真的
看完拆解才按確認，AI 拆出 15 條就會退化成無腦按鈕，而 confirm 是這個產品的核心動作。

**下界刻意放到 1，不是筆誤。** 硬性下界 3 等於鼓勵編造：使用者若貼了單薄的敘事
（「揚博應該會漲」），格式規定最少 3 條會迫使 AI 生出空話或塞入外部知識，而那些
編造的假設會一路往下污染 —— 被拿去對應語料、產生 ThesisImpact、最後以「有證據支持」
的樣子出現在畫面上，但根本不是使用者想的。prompt 裡建議 3~6 條並明文禁止湊數；
使用者看到只有 1~2 條的拆解，本身就是有用的回饋：「你的想法還不夠具體」。

格式規定與 prompt 指示不能互相打架 —— 若 prompt 說「不要湊數」但格式要求最少 3 條，
AI 誠實回 2 條就會被驗證擋掉，使用者看到系統錯誤，那更糟。

**節點名稱對不到資料庫時**：`related_node_id` 留 null，**不做模糊比對**（沿用抽取的
「只做精確比對」規則）。decompose 的回應要列出無法對應的節點名稱，讓使用者知道
這幾條假設的候選過濾會退化成只靠語意相似。不因此擋掉整個拆解。

**thesis 的 `related_node_id` 由程式推導**，不讓 AI 多給一個欄位：取假設中出現次數
最多的節點；平手時取 importance 最高那條的節點；推不出來就 null。（此欄位用途是
`calculate_graph_distance`；null 時 graph_distance 全部退化成 `unclear`，可接受。）

### 2.3 拆解 prompt（本週核心 AI 邏輯）

機械規則：

```text
- 節點只能用 <allowed_supply_chain_nodes> 清單中的 exact name，或 null；
  不得自創節點標籤（與抽取共用 ai/prompts/extract_signal.py 的 ALLOWED_SUPPLY_CHAIN_NODES）
- 禁止產生整體 thesis 判斷、買賣建議、目標價、機率
- assumption 用繁體中文（與語料和使用者敘事一致），專有名詞保留英文
  （NVIDIA、Micron、CoWoS、ABF、HDI…）
- title 要貼近使用者原文用語，不要改寫成分析報告口吻
- 只能使用使用者提供的敘事；不得用外部知識補充未提及的公司關係或事實
- enum 欄位必須使用 schema 允許的英文值
- 僅透過指定 tool 回傳符合 schema 的結果
```

#### 核心：什麼叫「可檢驗的假設」

**這是整個 Week 10 最關鍵的一段 prompt。** 拆解的價值完全取決於拆出來的句子能不能
被證據判定。

```text
不可檢驗：「揚博是一家體質良好的公司」
  沒有任何一篇報告能支持或反駁 → 永遠停在 inconclusive 或 missing，
  而使用者會以為是語料不夠

不可檢驗：「PCB 產業前景看好」
  「看好」是誰的判斷？什麼時間範圍？多好算好？無法對照

可檢驗：「臻鼎、勝宏等 PCB 廠在 2026 年持續擴充高階板產能」
  支持的證據長相：「臻鼎新增兩條 HDI 產線」
  反駁的證據長相：「臻鼎延後 2026 年擴產計畫」
  → 兩個方向都有明確的證據形狀
```

如果 AI 拆出的是前兩種句子，**整個產品就空了** —— 後面的批次對應、五態畫面、缺口
報告全部照樣會跑，但每條都是 missing 或 inconclusive，而使用者無法分辨那是「語料
不夠」還是「假設本身寫壞了」。

採用的寫法是**正反例 + 自我檢查規則，兩者並用**：

```text
1. prompt 裡放 2–3 組「壞句子 → 好句子」對照。
   LLM 對具體例子的反應遠強於抽象規則。
   例子要刻意跨不同產業，否則拆別的產業時會硬套例子的句型。

2. 要求逐條自我檢查：「對每一條假設，先自問『什麼樣的一段文字會支持它、
   什麼樣的會反駁它』。任一邊想不出來，就重寫或刪掉這條假設。」
   教的是原則，不受例子的產業偏見影響。
```

**未採用但更好的第三種寫法**：讓每條假設多兩個輸出欄位（「支持它的證據長什麼樣」、
「反駁它的證據長什麼樣」），把自我檢查強迫寫出來。這是唯一**可驗證**的做法 ——
寫不出來的假設會當場暴露，使用者在確認畫面也能直接判斷拆解品質。但它需要在
`ThesisAssumption` 加兩個欄位 → 動 schema，本週不做。已列入
`docs/future-iterations.md` 並註明它優於現行做法。

`PromptVersion` 新增 `task_type=thesis_decomposition`，並補上 Week 7 到現在一直沒存的
`thesis_impact` prompt 列（兩個 AI 任務對稱）。**這是 prompt 文字註冊表，沒有任何 FK
指向它，不構成 run provenance** —— 見 §2.7。

mock provider 加對應的固定拆解輸出（boilerplate）。

### 2.4 寫入流程與狀態機

目前 theses 路由是純讀（`api/routes/theses.py` 只有兩支 GET）。

使用者流程：

```text
畫面 1 ── 新增 thesis 的表單
  貼上敘事（必填，最少 20 字）
  [ 建立並拆解 ]  ⚠ 標明會呼叫 Claude 與 provider 模式
        ↓ 前端依序呼叫 POST /theses → POST /theses/{id}/decompose
畫面 2 ── 拆解確認畫面（status = draft）
  標題       [ AI 草稿，可編輯 ]
  你的原文   （raw_narrative，唯讀）
  AI 拆出的假設（唯讀，本週不做逐條編輯）
  [ 重新拆解 ]   [ 確認，開始追蹤 ]
        ↓ POST /theses/{id}/confirm（可帶選填的 title）
畫面 3 ── thesis detail（status = confirmed）
  每條假設顯示 missing
  [ 對語料批次對應證據 ]  ⚠ 標明會呼叫 Claude
```

**title 必填欄位的處理**：`POST /theses` 時 title 還不存在（AI 尚未讀過敘事），
所以先用**使用者原文的截斷**當佔位（純截斷，不呼叫 AI），拆解成功後覆寫成 AI 版本，
使用者在畫面 2 再改。任何時刻 title 都有值，而佔位值就是使用者自己的話，不會憑空
生成東西。

**後端保持兩支 API 而不合成一支**：若 Claude 拆解失敗（超時、驗證不通過），thesis 列
已存在，使用者不用重打那段話，直接按「重新拆解」。前端一顆按鈕連續呼叫兩支即可，
使用者感覺是一次點擊。

API 與合法狀態轉換：

```text
POST /theses                      只收 raw_narrative（必填，>=20 字）。
                                  title 由程式截斷填佔位，status 一律 draft，
                                  不接受前端指定 title / status / related_node_id
POST /theses/{id}/decompose       只允許 draft。需要 X-Confirm-Provider-Action
POST /theses/{id}/confirm         只允許 draft → confirmed。可帶選填 title。
                                  純狀態切換，不呼叫 provider
POST /theses/{id}/archive         draft 或 confirmed → archived。不呼叫 provider
POST /theses/{id}/map-evidence    只允許 confirmed。需要 X-Confirm-Provider-Action

合法轉換：
  draft     → confirmed
  draft     → archived
  confirmed → archived
  archived  → 任何狀態   ✗ 終態
  confirmed → draft      ✗ 要改就 archive 再建新的
其他組合一律 409，附明確訊息
```

`confirm` 是使用者工作流狀態，**絕不能由 AI 寫入** —— 否則 AI 變成在替使用者認可
自己的輸出。

**重新拆解的語義**：只允許 `status=draft`。刪掉該 thesis 全部 assumptions 再重寫，
同一個交易。防呆：若已有任何 `ThesisImpact` 指向該 thesis 就拒絕（409）—— draft
狀態不該有 impact，有的話代表流程被繞過，這時刪除 assumptions 會孤兒化證據。

**archived 的行為**：保留全部 assumptions 與 impacts（歷史證據不刪）。不能 decompose
/ confirm / map-evidence。列表用既有的 `Workflow · {status}` 標籤標示。

**本週不做逐條編輯 assumption 文字。**「修改」= 改標題 + 重新拆解。完整編輯流程屬
future-iterations。

### 2.5 批次證據對應

#### 候選 signal 策略

**先講結論**：候選生成必須是一個「有名字、有版本、會被記錄」的步驟，
`full_scan` 只是其中一種策略；本週首次即用 `retrieval_v1`，不做全掃。

```text
retrieval_v1 = 同節點 + 圖上 1 跳
             ∪ 語意檢索 top-30
             ∪ 同公司 / 同別名的 signal（全收）
聯集去重，每條 assumption 上限 80 筆
策略名稱與參數要一起回在 API 回應裡（日後落進 PipelineRun）
```

**為什麼不是全掃（本文件早期版本的 v1 設計，作廢）**：這是一個
`|assumption| × |signal|` 的稀疏矩陣，4 條 assumption × 333 筆 signal = 1,332 格，
但真正有方向的只有約 12–60 格 —— 96–99% 的格子是 neutral 或無關。全掃等於為了找出
幾十格而付錢評估上千格（實測：每次呼叫 2,235 input tokens，1,332 次約 $11–17）。

更關鍵的是規模：語料長到 3,330 筆時，使用者建一個新理論就要 16,650 次呼叫、
$140–200、跑約 14 小時。**「每貼一段新敘事就要 $150」不是貴，是產品不能用。**
而一個跑不完的完整掃描實際結果是根本沒跑（使用者看到費用估算就放棄），那條假設
永遠停在 missing —— 這比「有明確過濾規則的 missing」更不誠實，因為它假裝自己是完整的。

專案已有現成的候選生成層：**Week 6 的 Ask 管線就是這個東西。** 一條 assumption 本質上
就是一個問題，`assumption → 圖擴展 → pgvector 檢索` 與 `question → 公司偵測 →
圖擴展 → 檢索` 是同一形狀。全掃設計等於把檢索問題改用枚舉解。

候選集刻意設計成**保守的聯集**而非精巧的篩選：候選生成只需要高召回、不需要高精準
（精準度是後面 LLM 的工作）。放進 80 筆而其中只有 10 筆有方向完全沒問題；唯一不能
犯的錯是漏掉真正有方向的那 10 筆。

完整論證（稀疏矩陣、blocking 的標準解法結構、規模爆炸表）見
`docs/future-iterations.md` §14。

實作細節：`ExtractedSignal` **沒有** embedding 欄位（只有 `DocumentChunk` 有）。
批次跑時在記憶體即時計算 signal 摘要的 embedding 即可，不落庫（333 筆約 33k tokens，
Voyage 成本約 $0.006）。**不需要改 schema。**

**UI 上的 `missing` 措辭必須從一開始就寫成「在候選規則 `retrieval_v1` 下無證據」**，
不要寫成「無證據」，也不要等以後再改。

#### 判斷單位：永遠逐對

一條 assumption × 一筆 signal = 一次 LLM 呼叫 = 一列 `ThesisImpact`。
沿用既有的 `create_thesis_impact`。

**為什麼不把 K 筆一次丟進去**（那樣呼叫數會與 signal 數脫鉤，永遠只要
|assumption| 次、約 $0.05）：

```text
一、判斷互相污染
   K 筆同時在 context 裡，LLM 對第一筆的判斷不再獨立，它會互相權衡
   （「第三筆說延後擴產，那第一筆說新增產線就沒那麼有力」）
   → 這正是 SSOT v0.4 changelog 明文說 LLM 不可靠、要避開的多證據綜合

二、出錯無法定位
   一次呼叫生出 K 列。第 2 列判錯時，無法分辨是 prompt 問題，還是因為第 1 筆和
   第 7 筆剛好一起出現才干擾。逐對模式下一列對一次呼叫、對一組明確輸入。

三、增量會壞掉（最硬的理由）
   新增一筆 signal D 之後：
     逐對 → 呼叫 1 次，舊的 K 列完全不動
     一次全給 → 重跑則舊判斷可能全變且要重付費；不重跑則 D 是在「有 D」情境下
                判的、舊的是在「沒有 D」情境下判的 → 判斷基準不同，不可比
   → 「定期追蹤新報告如何改變證據狀態」這個功能在批次判斷下沒有乾淨的語義
```

#### 重複檢查

⚠ **`create_thesis_impact`（`thesis_service.py:149`）本身沒有任何重複檢查。**
那段檢查在 `backend/scripts/map_thesis_impacts.py:74-84`，是腳本層的 query。
本文件早期版本寫「沿用既有 app-level 重複檢查」會誤導實作者。

```text
1. 抽進 thesis_service.py 成共用函式，批次服務與既有腳本都改呼叫它（一份規則）
2. 迴圈外一次 query 撈出該 thesis 已存在的 (assumption_id, signal_id) 放進 set
   —— 照 batch_extraction_service.py:32 的既有形狀，不要每對各發一次 SQL
3. 命中即 skip，不重新呼叫 provider
```

**檢查必須在呼叫 provider 之前**，這是省錢的唯一機制。也是讓「定期追蹤」可行的關鍵：
每個 `(assumption, signal)` 配對一輩子只付一次錢，新增報告時只有新配對要付費。

DB unique constraint `(thesis_id, assumption_id, signal_id)` 才是根治（app 層擋不住
併發），但 SSOT §7.3 沒有這條約束，列入 future-iterations。單人本機不會踩到併發。

其餘沿用既有形狀：`graph_distance` 由應用程式計算（不讓 LLM 決定）、逐筆失敗隔離、
回傳 mapped / skipped / failed 統計。

#### 費用

實測基礎（2026-08-05）：每次 mapping 呼叫 **2,235 input tokens**；模型
`claude-sonnet-5`（`claude_provider.py:11`），2026-08-31 前折扣價 input $2/M、
output $10/M。

`retrieval_v1` 下 4 條 assumption 約 80–320 次呼叫，約 $1。真跑之前**先花 3 次呼叫
測真實 output tokens** —— 因為 Sonnet 5 省略 `thinking` 參數等於開啟 adaptive
thinking，thinking token 按 output 價計費，這是估算中最大的不確定項（見
`docs/future-iterations.md`）。

### 2.6 UI 與「本次影響摘要」

沿用既有形狀：server component 讀取、server action 觸發 provider 動作、按鈕旁顯示
provider 模式（照 `components/extraction-button.tsx` / `indexing-button.tsx`）、
loading/error 照 `components/batch-source-operations.tsx`。新增三個元件：敘事表單、
拆解確認畫面、批次對應按鈕。

⚠ 前端是 non-standard Next.js —— 動手前先讀 `node_modules/next/dist/docs/`
（見 `frontend/AGENTS.md`）。

**「本次影響摘要」**（plan §10.5 唯一新增的功能項，來自 2026-07-28 使用者模擬結論）：

批次開始前先用既有 `derive_assumption_evidence_state` 算一次每條假設的五態
（純讀、零成本），批次結束後再算一次，回應只回傳有變化的：

```text
changed_assumptions: [
  { assumption_id, description,
    before: "missing_evidence", after: "supported_by_current_evidence" }
]
```

**不落庫**（符合五態不落庫原則）。前端顯示「本批改變了 N 條假設的證據狀態」。
這是「定期追蹤」的產品功能本體，不是裝飾。

thesis detail 沿用既有 per-assumption evidence 讀取畫面，加上缺口強調。

### 2.7 誠實記錄已知妥協（寫進 docs，不改 schema）

```text
1. decomposition 與 mapping 沒有專屬 run table。
   PromptVersion 那兩列是 prompt 文字註冊表，沒有任何 FK 指向它 ——
   ThesisAssumption 與 ThesisImpact 都沒有欄位指向「哪次執行、哪一版 prompt」。
   不要在 README 或履歷上聲稱本週的 AI 產出與抽取一樣可追溯。
   完整 provenance 屬 future-iterations Iteration 1（該用 SSOT §8.2 既有的
   PipelineRun，不要自創新表；run 顆粒度問題見 future-iterations）。
   raw output 寫進 Python logging。

2. ThesisImpact 的方向判斷（support/weaken/neutral/unclear）沒有任何 golden cases
   —— 評估 harness 目前只覆蓋抽取。因此不得聲稱這一層的準確度。
   列入評估軌（與 20+ golden cases、citation coverage 同批），不列入本週。

3. 候選過濾一旦上線，「這條 assumption 在什麼候選規則下被判定沒有證據」就必須被記錄，
   否則 missing 不可解釋。候選選擇器與掃描帳本（PipelineRun）必須一起做 ——
   先做選擇器而沒有帳本會製造不可解釋的 missing。

4. thesis 回應與畫面的 boundary_note 除了「不產生整體 verdict」之外，必須補上
   封閉語料與時效邊界：證據池限於已上傳來源，時間停在這些來源的 published_at。
```

## 3. 我需要理解的概念

```text
為什麼拆解（decomposition）與對應（mapping）是兩個分開的 AI 任務
  —— 拆解的輸入是使用者的話、不碰語料；對應的輸入是語料、不碰敘事。
     混成一個 prompt 就會變成「AI 讀完全部證據後給你結論」，那正是 SSOT v0.4 禁止的

為什麼 confirm 是使用者工作流狀態，絕不能由 AI 寫入

一次只判斷「一個 signal 對一個 assumption」的可靠性理由（SSOT v0.4 changelog）

missing = 沒有任何 ThesisImpact 指向該 assumption，不等於被削弱；
  且與 inconclusive（掃過但沒有方向性證據）是不同的資訊

為什麼「可檢驗的假設」是整個產品的地基（§2.3）——
  拆出不可檢驗的句子，後面所有機制照樣會跑，但輸出全是無法解讀的 missing

稀疏矩陣 + 候選生成的成本模型：為什麼 |A|×|S| 全掃在產品運作時不可行（§2.5）
```

## 4. AI 可以代做的部分

```text
theses 寫入路由與 schema boilerplate
UI 表單、確認畫面、按鈕與 loading/error 狀態
mock provider 的固定輸出
批次迴圈與統計回報 boilerplate
候選集聯集去重的實作（策略邏輯已在 §2.5 定案）
```

## 5. 我不能跳過的部分

```text
decompose_narrative prompt 的「可檢驗假設」那一段（§2.3）—— 這段寫壞，整個產品空掉
missing 計數統一成共用函式時要參與（§2.1，三個呼叫點）
真實 Claude 批次 mapping 由使用者親自執行（先測 3 次呼叫的 output tokens 再跑全批）
用一段真實的定錨-based 敘事跑完整流程並檢查拆解品質
抽樣召回率測量（見 §7）—— 這是履歷數字的解鎖條件
```

## 6. 補知識方向

```text
無新工具。回讀 SSOT §0 changelog 與 §7.1-7.3，確認拆解輸出不越界。
候選策略的完整論證見 docs/future-iterations.md §14。
```

## 7. 完成標準

```text
在 UI 貼一段真實敘事（例如：PCB 廠擴產潮將帶動濕製程設備廠揚博的訂單與營收）
→ AI 拆出 draft assumptions
→ 使用者改標題或重新拆解後確認 → confirmed
  （「修改」= 改標題 + 重新拆解；本週不做逐條編輯 assumption 文字）
→ 一鍵對語料批次對應證據（mock 全通過；真實 Claude 由使用者跑一次）
→ thesis detail 顯示每條 assumption 的五態之一（§2.1 的讀取時推導規則）
→ map-evidence 回應顯示「本批改變了哪些 assumption 的證據狀態」
→ 全程沒有任何整體 verdict 出現在 API 或 UI
```

額外的收尾項（不是功能，但是履歷數字的解鎖條件）：

```text
抽樣召回率測量 —— 挑 1–3 條 assumption 對全部 signal 逐對判斷當真值（$3–9），
對比 retrieval_v1 漏掉哪幾筆，得到實測召回率。

沒有這個數字 → 只能說「我設計了候選檢索」（沒有說服力）
有這個數字   → 「候選檢索將 LLM 呼叫量降低一個數量級，實測召回率 9x%」
```
