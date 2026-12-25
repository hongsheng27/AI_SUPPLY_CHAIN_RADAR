# Week 10 — 版本切分與進度

> 設計在 `week-10.md`，這份只記「切成哪幾版、做到哪裡」。
> 每版一個 commit，subject 帶版本號，例如 `feat(10.01): …`。
> 要找某一版的 commit：`git log --oneline --grep '(10.01)'`。

## 工作方式

```text
每版做完就停，交付五樣東西：
  1. 位置：在 week-10.md §1.3 架構圖的哪一層、哪一條資料流
  2. 讀檔順序：從入口讀到細節
  3. 為什麼這樣寫：每個設計決定一兩句
  4. 自己驗證：一條指令，或畫面上的一個動作
  5. 下一版預告：要改哪些檔、為什麼

讀完、問完，回「下一版」才繼續。預告已經說明要改什麼，所以「下一版」等於同意。
任何一版太大，就再切。
標 ⚠ 的版本會花 API 費用，做之前先問；10.08 的 migration 套用到本機資料庫之前也先問。
每一版都要維持：後端測試全過、前端 lint 乾淨。
```

## 分支

`feat/week-10-thesis-evidence`，從 `docs/week-10-v2-design` 的 tip 開出來，疊在 Week 9.7
上面。原因：Week 10 要用的 `current_extraction_run_ids()`、`CompanyResolver`、
`cache_prefix` 都只在 9.7 這條線上，main 還沒有。

9.7 merge 回 main 之後，整條 rebase 到 main。如果 9.7 剩下的 Unit 6、10 又加了 migration，
10.08 那支 migration 的 `down_revision` 要跟著改。

## 版本表

「層」對照 `week-10.md` §1.3 的架構圖。

R 階段（R1–R8）插在 10.01b 和 10.02 之間：接上 DeepInfra、改用英文語料重建資料。細節在
`week-10-r-stage.md`。表裡照實際執行順序排，所以 R4 排在 R5、R6 之後。

R9 是 R 階段留下的收尾，排在 10.19 和 10.20 之間：10.02–10.19 用 mock 開發，用不到這些資料修正。

### 階段一：確定性 baseline（約 4–5 天）

| 版本 | 內容 | 層 | 讀完會懂 | 狀態 |
|---|---|---|---|---|
| 10.00 | 開分支、寫這份版本表 | 文件 | — | 完成 2026-12-08 |
| 10.01 | 五態只算目前世代；missing 計數收成一個共用函式 | Service | 證據狀態怎麼在讀取時算出來 | 完成 2026-12-08 |
| 10.01b | 剩下的讀取路徑也只取目前世代：signal 清單、首頁 signal 數、Week 7 證據腳本 | Service | 一條規則怎麼套到所有讀取的地方 | 完成 2026-12-11 |
| R1 | 接上 DeepInfra：`DeepInfraProvider`、`ClaudeProvider` 可從外面傳入 client、設定與前端型別 | Provider | 換一家模型服務只要動哪幾處 | 完成 2026-12-12 |
| R1b | ⚠ 實測 Flash：強制指定工具、快取、關推理、多輪工具；查 Ask 按鈕（< $0.1，實際約 $0.09） | Provider | 相容入口跟原廠 API 差在哪 | 完成 2026-12-12 |
| R2 | 防混用檢查：`LLM_RUN_MODE`＋資料庫名稱＋模型白名單；建 `ai_radar_dev` | Provider | 怎麼在源頭擋住資料混用 | 完成 2026-12-13 |
| R3 | ⚠ 重建中文分段：換掉 id 6、加 8 份新文件、用 Sonnet 5 重新分段、對齊評估案例（≈ $1） | Data | 分段變了評估案例怎麼跟著走 | 完成 2026-12-13（實際 $0.58） |
| R5 | 英文資料庫 `ai_radar_en`：匯入 26 份、搬分段和評估案例 | Data | 兩種語言怎麼共用一套編號 | 完成 2026-12-13（$0） |
| R6 | ⚠ 英文 prompt：抽取（v1.9-en）和判斷 thesis 的 `map_thesis_impact`，用 Flash 試（< $1） | AI | 翻譯 prompt 時哪些地方不能動 | 完成 2026-12-13（實際約 $0.005） |
| R4 | ⚠ 英文比較三組：Sonnet 5、Flash 關推理、Flash 開推理，30 段各跑 3 次；跑完定 D4（≈ $1–4） | Offline | 怎麼用數字選模型 | 完成 2026-12-14（實際約 $0.83）；D4 = Flash 開推理 |
| R7 | ⚠ 英文完整抽取，模型照 D4（Flash ≈ $0.1–3；Sonnet 5 ≈ $4–14） | Offline | 整批抽取真實的成本與失敗率 | 完成 2026-12-14（Flash 開推理，上限約 $0.68）；26 份 → 1,052 訊號，grounding 擋下 5 |
| R8 | 英文重做檢索（免費額度） | Offline | 換語言後檢索要重做哪些 | 完成 2026-12-14（$0）；205 塊英文 chunk；英文 held-out recall@5 0.643 → 0.664（n = 30，分不出雜訊）；Ask 引用編號已從根源修正（30 題編號完全正確 121/171 → 199/199，約 $0.09） |
| 10.02 | 拆解的輸出格式、tool schema、mock 固定輸出 | Schema | 為什麼資料結構本身就是護欄 | 完成 2026-12-14；`ThesisDecompositionResult`（1–6 條假設、不接受多餘欄位）、`decompose_thesis` 工具（節點名稱列成 17 個名稱的 enum，型別仍是 `str | None`）、英文 mock 輸出；新增 12 個測試 |
| 10.03 | 拆解 prompt（可檢驗的假設）、PromptVersion 註冊；假設和 prompt 都寫英文，judge 註冊 R6 翻好的英文 `map_thesis_impact` | AI | 產品最關鍵的一段 prompt 怎麼寫 | 完成 2026-12-14；英文拆解 prompt（3 組「弱 → 可檢驗」改寫加自我檢查；節點清單和工具的 enum 來自同一個常數），工具的 importance 只列 high、medium、low；judge prompt 改成模板，163 組輸入的輸出與舊版逐字相同；`ai_radar_en` 登記 `thesis_decomposition` v1 和 `thesis_impact` v1-en，`--check` 四項都對上；新增 12 個測試 |
| 10.04 | 拆解服務：敘事 → 草稿假設、節點精確比對、重新拆解 | Service | 一次 forced tool 呼叫經過哪些關卡 | 完成 2026-12-14；`thesis_decomposition_service.py`：呼叫前檢查（draft、有敘事、沒有判斷），呼叫後鎖住 thesis 那一列再檢查一次；節點精確比對，對不到的存 null 並回傳名稱；thesis 節點由程式推導（出現最多 → importance 較高 → 先列出的）；只 flush，由呼叫端 commit；新增 16 個測試 |
| 10.05 | 狀態機與寫入路由：建立、拆解、確認、封存 | API | 為什麼只有使用者能按確認 | 完成 2026-12-14；四支 POST：建立（只收敘事，佔位標題取原文前 60 字）、拆解（缺 header 428、找不到 404、被拒 409、輸出驗證失敗 502）、確認（可帶標題，沒有假設不能確認）、封存；狀態轉換寫成一張表，改狀態前先鎖住那一列；新增 26 個測試 |
| 10.06 | 前端：敘事表單 | UI | server action 怎麼觸發 provider 動作 | 完成 2026-12-14；新頁 `/theses/new`：server action 先建草稿再拆解，確認 header 只在伺服器端加；拆解失敗時保留草稿、鎖住輸入、顯示 API 原文錯誤和草稿連結，避免重送多建一筆；清單頁加「New thesis」連結；瀏覽器驗過成功、缺金鑰 500、run guard 409 三條路 |
| 10.07 | 前端：拆解確認畫面 | UI | 流程 A 用 mock 走完一遍 | 完成 2026-12-14；draft 的詳情頁變成畫面 2：原文唯讀、每條假設標出節點或「沒對上節點」、模型提到但清單上沒有的節點名稱（隨網址帶過來，不存）、可改標題；重新拆解失敗時草稿不變；確認只在標題有改時才送 title；Enter 不會送出；清單和詳情頁的過時橫幅改寫；用 mock 在瀏覽器走完流程 A，並驗過 run guard 409 |
| 10.08 | PipelineRun 帳本表（model＋migration） | Data | 一次批次對應在資料庫裡留下什麼 | 完成 2026-12-14；新表 `pipeline_runs`（照資料模型 §8.2：整數主鍵，屬性 `run_metadata` 對應欄位 `metadata`，error_message 用 text）；migration 1855f5b9769a 只新增這張表；測試在 SQLite 上跑同一份 migration 再和模型逐欄比對；新增 6 個測試；migration 尚未套用到任何資料庫 |
| 10.09 | 候選生成①：策略介面、節點／一跳／公司三個通道、截斷規則 | Service | 為什麼不全掃，候選從哪裡來 | 完成 2026-12-14；`candidate_generation.py`：signal 池只取目前世代（含指紋）、node／node_1hop（雙向）／company 三個通道、超過 80 筆的截斷順序與 dropped、策略介面；`detect_companies_in_text`：名稱整個出現才算、英文對齊單字邊界、重疊時取較長的名稱；新增 16 個測試 |
| 10.10 | 候選生成②：語意通道、embedding 快取 | Service | 語意檢索怎麼補上規則漏掉的 | 完成 2026-12-14；語意通道：假設用 query、signal 摘要用 document 做 embedding，整個池子都打分、取 top-30（同分取 id 小的）；記憶體快取以（signal_id, 摘要 hash）為 key，只送沒算過的摘要；`RetrievalV1Strategy` 合併四個通道，參數 `{semantic_top_k: 30, cap: 80}`；新增 18 個測試 |
| 10.11 | judge 補強：呼叫前去重、cache_prefix | Service | 為什麼每一對只付一次錢 | 完成 2026-12-14；`existing_impact_ids`：呼叫模型前一次查出該 thesis 已判過的配對（含判斷 id），既有腳本改用同一個函式；judge 傳 `cache_prefix`：從 template 的 `<signal>` 標記切開，前段加後段等於原 prompt，沒標記或前段需要 signal 時不快取；新增 12 個測試 |
| 10.12 | trace：每次呼叫一筆 JSONL、價格表、摘要腳本 | Service | 怎麼看見每次呼叫花了多少、多久 | 完成 2026-12-14；`pricing.py`：價格只取 repo 內有紀錄的來源（Sonnet 5、DeepInfra Flash 牌價），沒有價格就不估、不算 0；`run_trace.py`：每個事件一行 JSONL（OTel span 欄位），`llm_call` 計時、失敗也記 usage、呼叫前清掉上一次的 usage；`summarize_trace.py`：每種 task 的 p50/p95 延遲、tokens、快取讀取比例、估計成本與未定價次數；新增 26 個測試 |
| 10.13 | 分步 API①：開 run（before 五態、候選計畫寫進帳本） | API | 長工作為什麼要切成小步 | 完成 2026-12-14；`POST /theses/{id}/map-evidence` 不帶 run_id 時開 run：只允許 confirmed、同一個 thesis 同時只能有一個開著的 run；先算完 before 五態與每條假設的候選，才寫入 PipelineRun 帳本（候選依排名順序、已判過的配對計入 skipped_existing）與 trace；開 run 不呼叫 judge；帶 run_id 暫時回 501；新增 21 個測試 |
| 10.14 | 分步 API②：judging 步驟 | Service | 冪等：同一步重送為什麼安全 | 完成 2026-12-14；帶 run_id 時判斷下一批配對，最多 max_pairs 對：每一步重新算「候選 − 已判 − 本 run 失敗過」，所以重送不會重判；逐對提交；單對失敗就回滾、計數、記下 id，不中斷整批，也不在同一個 run 重試；模型、judge prompt 或 thesis 狀態變了就把 run 關成 failed 並回 409，prompt 未登記只回 409 不關 run；找不到 run 回 404；每對寫 llm_call 與 pair trace；新增 20 個測試 |
| 10.15 | 分步 API③：收尾（after、changed、關 run） | Service | 「本批改變了什麼」怎麼算 | 完成 2026-12-14；判完最後一對的那一步就在同一個請求裡收尾：after 五態寫進帳本、status 設成 success（逐對失敗只計數）、寫入 ended_at，回 phase done；changed_assumptions 照 §2.6 回 {assumption_id, description, before, after}，從帳本的 before／after 比出來，判斷中為 null、沒有變化為空清單；已收尾的 run 重送時不呼叫模型、不做檢查，照帳本重回同樣的答案；收尾失敗時配對已存好，下一步會再收尾；新增 9 個測試 |
| 10.16 | GET runs、缺口說明 | API | missing 怎麼變得可以解釋 | 完成 2026-12-14；`GET /theses/{id}/runs` 列出歷次對應（最新在前）：狀態、時間、錯誤訊息、模型、策略與參數、prompt 版本、筆數、改變了幾條假設（收尾成功才有）；thesis 詳情裡 missing 與 inconclusive 的假設附 `evidence_gap`，從最近一次成功收尾的 run 帳本組出：各策略的各通道命中數、截斷後候選數、被截掉數、判斷／已判過／失敗數；沒有成功的 run 涵蓋時為 null；兩個既有測試檔補建 pipeline_runs 表；新增 10 個測試 |
| 10.17 | 前端：對應按鈕與分步進度 | UI | 前端迴圈怎麼驅動分步 API | 完成 2026-12-14；confirmed 的 thesis 詳情頁加「Map evidence」：勾選確認後照 batch-source-operations 的迴圈逐步呼叫 map-evidence 直到 done，顯示「已判斷 N / 共 M 對，失敗 K 對」與經過時間；可「做完這一步就停」；要續跑哪個 run 由伺服器讀出（GET runs），重新整理後按鈕會接著那個開著的 run；結束時列出本批改變的假設（before → after）；確認 header 只在伺服器端加；拿掉「尚未建好批次對應」的舊提示；mock provider＋暫存 SQLite 在瀏覽器實跑通過（停止、續跑、重新整理後續跑、跑完、API 斷線） |
| 10.18 | 前端：詳情頁（原文、五態與正反筆數（依權重分）、缺口說明、被排除筆數、本批變化、邊界說明） | UI | 使用者最後看到的畫面 | 完成 2026-12-14；每條假設的五態旁列出 support／weaken 筆數（依 high／medium／low 分開）與 neutral 或 unclear 筆數，從詳情的 impacts 算，不改 API；missing 與 inconclusive 的假設顯示缺口說明（最近一次成功收尾的 run：各策略的候選數、各通道命中數、被截掉數、判斷／已判過／失敗數，並註明只到那次 run 為止）；從沒被成功 run 涵蓋的 missing 假設寫明尚未對應過；顯示屬於已被取代抽取版本、未計入的判斷筆數；原文、本批變化（10.17）與邊界說明沿用；同時修正 trace 檔名撞號：開 run 時決定 `outputs/traces/{資料庫名}/run-{id}-{8 碼亂數}.jsonl` 並寫進帳本，之後每一步照帳本寫，`summarize_trace.py --run` 在資料庫資料夾裡找、找到多個檔就報錯；mock provider＋暫存 SQLite 在瀏覽器實跑通過；新增 9 個測試 |
| 10.19 | 前端：run 紀錄 | UI | 歷次對應怎麼回頭查 | 完成 2026-12-14；confirmed thesis 詳情頁底部加「Run records」，照 `GET /theses/{id}/runs` 列出歷次對應（最新在前）：狀態（開著的顯示為 open）、開始與結束時間、模型、策略與參數、prompt 版本、計畫／已判斷／失敗／先前已判過的筆數；開著的 run 寫出進度，成功的 run 寫出改變了幾條假設與留給下一次的失敗配對，失敗的 run 顯示停止原因；與對應按鈕共用同一個請求（Next 在同一次 render 合併相同的 GET）；mock provider＋暫存 SQLite 在瀏覽器實跑通過（成功、模型不符而關閉、停在中途三種 run） |
| R9 | R 階段收尾：補「-KY」別名並重新對應公司；沒有公司也沒有節點的訊號排到列表最後；`ai_radar_en` 的 4 條中文 thesis 假設，屆時還用就翻成英文；重新複製 `ai_radar_dev`（建資料庫前先問）；`source_index_service.py` 預設要不要改成 2,000/250（待決定） | Data | R 階段留下的資料問題怎麼收 | 完成 2026-12-14；補 3 個人工核對的別名：Zhen Ding Technology-KY → 臻鼎-KY、BizLink-KY → 貿聯-KY（上市英文名加上中文上市名的 -KY）、Samsung Electro-Mechanics → SEMCO（避免被認成名字裡的 Samsung）；新腳本 `resolve_signal_companies.py` 用 CompanyResolver 重新對應目前世代、還沒有公司的訊號，只補空的、不改已有的，預設只列出不寫入；首頁、週報與來源頁的訊號列表把沒有公司也沒有節點的訊號排到最後；`source_index_service.py` 切塊預設改成 2,000/250，跟 R8 的英文 chunk 一致；資料庫（每項先問）：備份 `ai_radar_en`、套用 migration 1855f5b9769a、寫入 3 個別名、11 個訊號補上公司（對不到的從 149 降到 138）、`ai_radar_dev` 從 `ai_radar_en` 重新複製；4 條 thesis 假設查過已是英文，不用翻；新增 12 個測試 |
| 10.19b | 實跑前整理：一次一步、步驟時間上限、供應商故障不算配對失敗、帳本記推理預算、頁面迴圈防護、過時文字與註解 | Polish | 真的花錢跑之前，哪裡會重複付費或白燒 | 完成 2026-12-14；同一個 thesis 一次只跑一步，前一步沒結束再送一步回 409（避免重新整理或兩個分頁重判同一批配對、付兩次錢，或開出兩個 run）；judging 一步跑滿 90 秒就不再開新配對（至少判一對），遠低於頁面 fetch 的 300 秒上限；供應商連線或 HTTP 錯誤不再記成該對失敗：這一步停下回 502，該對留給下一步，run 保持開啟（模型答錯仍算該對失敗）；帳本記下 `thinking_budget`，之後的步驟設定不同就關閉 run（跟換模型一樣）；頁面離開就停、Stop 有提示、一整步都失敗就停、進度改稱 done，逾時改說後端可能還在跑；`summarize_trace` 不再把沒拿到用量的失敗呼叫算成沒定價；清掉 3 處過時文字和 8 處過時註解，重複的 `describe()` 與 `plural` 各合成一份；新增 7 個測試；mock provider＋暫存 SQLite 在瀏覽器實跑通過（續跑與全新 run） |
| 10.20 | ⚠ 真實跑一次：先 3 次量 output tokens，再跑全批（Flash、1,052 筆英文訊號、`ai_radar_en` 用 final 模式；judge 開不開推理跑前定） | Run | 真實的成本、快取、延遲 | 完成 2026-12-14；範例 thesis 1（4 條假設）在 `ai_radar_en` 以 final 模式實跑 run 1：DeepInfra Flash-1017、judge 推理 budget 2,048（帳本有記）；開 run 505 秒（Voyage 為 1,052 筆摘要做 embedding，超過頁面 fetch 的 300 秒上限，所以從 API 開），每條假設收 80 個候選、截掉 37／196／192／195 個，共 320 對；先試判 3 對再跑全批，320 對全部判完、0 失敗、320 次都以 tool_use 結束；每次 input 約 1,224 tokens（設計估 2,235）、快取讀取 83%，output 平均 421 tokens（p95 707、最多 1,494），延遲 p50 3.2 秒、p95 5.8 秒、最長 11.4 秒，含開銷約 3.8 秒一對；成本 $0.096（`pricing.py` 的 Flash 價）；四條假設都從 missing_evidence 變成 mixed_evidence，weaken 分別只有 1、2、5、6 筆（一筆 weaken 就足以成為 mixed）；頁面驅動 200 對（含離開後回來續跑），瀏覽器窗格兩次自行跳回首頁，剩下 117 對改用 API 迴圈跑完；換算 10.22 oracle：3,156 次單線約 3.3 小時、約 $0.95 |

### 階段二：量尺（約 1.5–2 天）

| 版本 | 內容 | 層 | 讀完會懂 | 狀態 |
|---|---|---|---|---|
| 10.21 | 預先登記：使用者挑三條假設、定 D10 門檻（只報告）、D3 規則與觸發規則的 k | 使用者 | 為什麼要先寫下來 | 完成 2026-12-14；thesis 2（使用者敘事，6 條假設 #5–#10，Flash 拆解一次、原樣確認）；評估假設：直接型 7、多跳型 8、用詞落差型 6；D10 兩條件（只報告）、D3 含「幾乎沒漏 → 兩種都做」、k = 2、長 context N = 3、10.25 抽樣各至多 20 筆；固定設定與 signal 池指紋 (1052, 1385, 192605) 記在 `week-10-registration.md` |
| 10.22 | ⚠ oracle 腳本＋實跑（Flash：3,156 次，照 10.20 實測約 $0.95、單線約 3.3 小時，所以同時送出多個呼叫；試判要跨假設抽樣） | Offline | 「真值」怎麼建 | 完成 2026-12-14；新 `backend/scripts/build_oracle.py`（照 10.21 登記的設定，不符就拒跑；每個執行緒一個 provider；可接續、失敗重判；只寫 `outputs/eval/` 快照，不寫 ThesisImpact）＋25 個測試（全套 530，突變 22/22）；§2.10 改成 1,052 筆和新跑法。實跑：試判 6 對 $0.0019；全批 3,150 對、16 路同時、約 11 分鐘；合計 3,156 對 0 失敗，p50 3.2 秒、p95 5.0 秒，快取讀取 82%，約 $0.99。support／weaken：假設 7 為 101／7，8 為 140／7，6 為 57／0；有方向的配對共 312 筆，其中 weaken 14 筆（沒有 high）；unclear 每條 442–527 筆 |
| 10.23 | 比較①：retrieval_v1 recall、通道貢獻、截斷損失 | Offline | 候選漏了什麼、漏在哪個通道 | 完成 2026-12-14；新 `backend/scripts/compare_retrieval_v1.py`（離線用 RetrievalV1Strategy 同一套函式重建候選，測試保證一致；不寫 DB、不呼叫 judge；報告只有 id 和筆數）＋14 個測試（全套 544，突變 18/18）。實跑：Voyage voyage-4-lite 嵌入 1,052 筆約 9 分鐘。retrieval_v1（語意 top 30、上限 80）抓到：假設 7 為 39/108（截斷 14、沒有通道找到 55）、8 為 40/147（截斷 15、沒找到 92）、6 為 22/57（截斷 9、沒找到 26）；weaken 共漏 10/14。語意通道最準卻排最後、最先被截掉；節點與鄰近節點通道會擠掉更好的候選（拿掉後 7 從 39 升到 49、6 從 22 升到 28） |
| 10.24 | ⚠ 比較②：長 context baseline，跑 3 次算重疊率（先確認 Flash 的 context 上限） | Offline | 全部塞進 context 行不行 | 完成 2026-12-14；526c742。context 上限 1,048,576 tokens，prompt 59,388 tokens；9 次 0 失敗，約 $0.043。D 抓到 #7 70/50/59 of 108、#8 74/81/136 of 147、#6 28/15/42 of 57；平均 Jaccard 0.70、0.45、0.29；weaken 2–3 of 7 |
| 10.25 | judge 人工抽樣（使用者標 40–60 筆）→ precision；報告 D10 | 使用者＋Offline | oracle 的循環性怎麼補 | 完成 2026-12-24；抽樣：54 筆（judge 判 weaken 的 14 筆全抽，support 298 筆抽 20，neutral 或 unclear 2,844 筆抽 20），使用者一人盲標。judge 判 support 與人工一致 9/20（45%，95% 區間 26–66%），weaken 3/14（21%，8–48%）；判 neutral 或 unclear 的 20 筆人工都沒給方向（區間上限 16%，不能說 judge 很少漏）；沒有一筆方向相反。三組抽樣比例不同，不合併成一個準確率。D10（只報告，k = 2，對 retrieval_v1）：條件 1 成立，補回漏掉的配對後，假設 7（support／weaken 37／2 → 101／7）和假設 8（38／2 → 140／7）從「mixed，少數方向 ≤ k」變成「mixed，其他」，假設 6（22／0 → 57／0）不變；條件 2 成立，漏掉 weaken 10 筆（門檻 3）。登記之外的事後檢查：漏掉的這 10 筆，人工一筆都不同意；人工同意的 3 筆 retrieval_v1 都已抓到，把 14 筆 weaken 換成人工標籤後條件 1 不成立。D3：漏掉的 211 筆裡 weaken 10 筆，沒有 missing 的假設，落在「兩種都做」，和現行設定相同。oracle 由同一個 judge 判出。 |

### 階段三：agent（2026-12-14 起一定做，約 3 天）

| 版本 | 內容 | 層 | 讀完會懂 | 狀態 |
|---|---|---|---|---|
| 10.26 | provider.complete_turn、中立型別、mock 回合腳本（R1b 已確認 Flash 支援多輪工具呼叫） | Provider | 多輪 tool use 的訊息格式 | 完成 2026-12-14；76d542d。`providers/turns.py` 定義不分供應商的對話型別，送出前先檢查對話格式；`LLMProvider` 加 `complete_turn`，Claude 與 DeepInfra 共用同一份實作，mock 照腳本回覆；在 max_tokens 被截斷的回合算失敗。29 個測試，沒有呼叫 API |
| 10.27 | agent_runtime：迴圈、預算、停止原因 | Service | agent 迴圈的每一個細節 | 完成 2026-12-14；1872b00。`agent_runtime.py` 跑一條假設的 agent：五種停止原因，回合、工具、token、時間四種預算；agent 不寫入證據；工具呼叫與停止原因寫進 trace。20 個測試 |
| 10.28 | 三個唯讀工具、submit 驗證 | Service | agent 為什麼碰不到寫入 | 完成 2026-12-14；20f0f21。agent_tools.py：三個唯讀工具（search_passages、find_signals、graph_neighbors）加 submit 驗證。提名只收這一趟看過的 signal，丟棄原因分五種並記進帳本；公司或節點名字對不到時回說明，不算錯誤。49 個測試，突變檢查 44/44 |
| 10.29 | agent prompt、觸發規則、接進第二輪 | AI | agent 在流程裡的位置 | 完成 2026-12-14；12c1b30。agent prompt（system 加第一則訊息，登記成一個 PromptVersion；`ai_radar_en` 還沒登記）、觸發表（D12，k = 2；兩種模式都開，D3 還沒定）、分步 API 的 agent 階段：先判完欠的配對，再一步跑一個 agent，通過驗證的提名當成 agent_v1 計畫交給同一個 judge。§2.5 的重跑條件已做（signal 和 chunk 指紋）。`THESIS_AGENT` 預設關。含 10.28 審查的三項修正。全套 684，突變 63/63 |
| 10.30 | ⚠ 重跑指紋、用 oracle 量 agent 增益 | Offline | agent 到底多帶來什麼 | 完成 2026-12-15；858885d。`compare_agent_v1.py` 用 oracle 的答案離線量，開跑前先確認設定和 oracle 相同。3 條假設各跑 3 次，$0.071：8 次送出提名、1 次預算用完；多找到 2 筆有方向的配對，都是 support，要找的 weaken 是 0 筆；precision 3/34；沒有改變任何觸發判斷。試跑時 agent 從不主動送出，所以加了只能送出提名的收尾回合 |
| 10.31 | 前端：來源通道標示、agent 階段 | UI | — | 完成 2026-12-16；ccf548d。thesis 頁的每筆判斷標出是 agent 還是固定檢索找到的，從帳本讀回，不另存欄位；開 run 與分步回應加 `agent` 欄位，頁面分段顯示第一輪、agent 搜尋與提名判斷 |
| 收尾 1 | 存 signal embedding：新表 `signal_embeddings`（以 signal＋model 為鍵、存摘要 hash，migration 4ff792b69245）；開 run 和 `compare_retrieval_v1` 先讀已存的向量，只送新的或改過的摘要 | Service | 開 run 為什麼要 505 秒、存下來之後省在哪 | 完成 2026-12-22；新表 `signal_embeddings`（migration 4ff792b69245，已套用到 `ai_radar_en`，套用前備份 `ai_radar_en-before-wrapup1-20261222-203503Z.dump`）；`SignalEmbeddingCache` 有 session 時先讀已存向量，摘要 hash 對不上才重算並覆寫；開 run 的 route 與 `compare_retrieval_v1` 都傳 session。同一天量：`compare_retrieval_v1` 第一次 1,052 筆全送 Voyage，92.3 秒；第二次送 0 筆，2.2 秒。三條假設仍是 39/108、40/147、22/57，候選與截掉的集合和 10.23 相同，只有分數幾乎相同的候選前後對調（浮點微差：Voyage 每次回傳值略有不同，資料庫以 float32 儲存）。10.23 第一次跑花 527.2 秒，差在 Voyage 當時的速率，所以前後只比同一天的兩次。新增 9 個測試，全套 854；開 run 的修後時間留到收尾 3 量。 |
| 收尾 2 | `retrieval_v2`：截斷順序改成 semantic > company > node > node_1hop，其他沿用 v1；`compare_retrieval_v1` 加 `--strategy`，報告檔名跟著策略名；重量只當「沒變差」的檢查，通過才讓開新 run 改用 v2 | Service | 語意通道為什麼在 v1 的順序下沒有貢獻、為什麼改順序要換名稱 | 完成 2026-12-22；新策略 `retrieval_v2`（`RetrievalV2Strategy` 繼承 v1，只換 `channel_rank`：semantic > company > node > node_1hop），開新 run 的 route 改用 v2；`compare_retrieval_v1` 加 `--strategy`，報告寫到 `oracle-2026-12-14-retrieval_v2.json`。沒變差檢查（標準跑前定死：抓到數 ≥ 39、40、22，weaken ≥ 2、2、0）通過：抓到 42/108、49/147、28/57，weaken 2、2、0；截斷損失 14→11、15→6、9→3；送 Voyage 的摘要 0 筆，2.3 秒，結果和用 10.23 報告事先推算的一致。這個改動是看過同樣 3 條評估假設才決定的，只算「沒變差」，不寫成召回提升。run 1 已判的配對不受影響。新增 8 個測試（突變 10/10），route 層 4 個測試檔改成預期 `retrieval_v2`，全套 862。 |
| 收尾 3 | 並行判讀：judging 一步同時送出多對（預設 8，`THESIS_JUDGE_WORKERS`，範圍 1–16），只有模型呼叫在執行緒裡跑，讀寫資料庫留在處理請求的執行緒；一步的預設配對數 10 → 24；開 run 與判讀的速度用 thesis 1 的 run 2 量 | Service | 逐對送出時時間花在哪、並行之後哪些規則不能變 | 完成 2026-12-22；judging 一步同時送出多對：`judge_next_pairs` 加 `workers`，只有模型呼叫在執行緒裡跑（`ask_judge`，每條執行緒用 `provider.for_thread()` 的副本，用量各記各的），讀資料列、寫判斷（`store_thesis_impact`）、寫帳本、commit 留在處理請求的執行緒，每對答案一回來就存；`thesis_service` 把判斷拆成 `judge_request`、`ask_judge`、`store_thesis_impact` 三步，`create_thesis_impact` 照舊可用；trace 每一行在鎖內寫入。規則不變：無效回答只算該對失敗；供應商沒回應時不再送新配對、已送出的等回來存好、沒回答的留給下一步再回 502；跑滿 90 秒不再送、至少判一對；找不到資料列的配對直接記失敗、不呼叫模型（以前會記一筆失敗的 llm_call）。`THESIS_JUDGE_WORKERS` 預設 8、範圍 1–16，route 經 `advance_mapping_run` 傳入；一步預設配對數 10 → 24。測試預設 1 個 worker（新 `conftest.py`），新增 13 個測試（突變 15/15），既有測試 1 個改 patch 目標（3 行），全套 875。速度用 thesis 1 的 run 2 量（2026-12-22，retrieval_v2，8 個 worker）：開 run 3.3 秒（送 Voyage 的摘要 0 筆）；run 1 判過的 262 對跳過，新判 58 對、0 失敗，3 步共 17.3 秒；這 58 次呼叫本身加起來 114.7 秒，等於平均同時 6.6 個；每對 $0.000304（run 1 $0.000300），快取讀取占輸入 72%（run 1 83%）。run 1 的 17.7 對／分鐘是另一天量的，當天單次呼叫較慢（平均 3.4 秒對 1.98 秒），所以不直接拿來比。 |
| 收尾 5 | 拿掉兩個空頁的連結；加 CI 與 docker compose | 工程環境 | 別人怎麼把專案跑起來、測試用 SQLite 時 migration 由誰檢查 | 完成 2026-12-24；導覽列和首頁拿掉 Evaluation、Weekly reports 的連結，頁面保留；新增 `.github/workflows/ci.yml`，每次推送跑三組檢查（後端 ruff 與測試、前端 lint 與建置、在空的 Postgres 上跑全部 migration 並載入公司、節點與範例 thesis），都不需要 API key；新增 `docker-compose.yml` 與前後端 Dockerfile，一個指令啟動資料庫、一次性的 setup、後端（8011）與前端（3010），模型固定用 mock，不讀 `.env`，語料不在內；修掉 4 個舊的 ruff 錯誤，ruff 固定在 0.16.0，CI 不檢查排版（39 個舊檔不符）。在沒有 `.env` 的乾淨副本上實跑：10 個頁面都回 200，重複啟動資料不重複，875 個測試在本機與 Linux 容器都通過。GitHub 上的 CI 第一次執行（2026-12-24）三組都通過；mock 模式的 Ask 會回固定範例答案，留到收尾 6 在 README 說明 |
| 收尾 6 | README 重寫；評估結果整理到 `docs/evaluation.md` 開頭；更新架構圖 | 文件 | 面試官從哪裡看懂專案、哪些數字能講到什麼程度 | 完成 2026-12-24；README 從 613 行重寫成 208 行英文（產品、架構圖、5 列結果、啟動方式、限制、未來工作），寫明 mock 模式的 Ask 是固定範例；`docs/evaluation.md` 開頭加英文結果：定案的 8 個數字，附樣本數、出處與限制，另外補 D10、retrieval_v2、agent 與長 context 四項；`docs/architecture.md` 換架構圖，補 thesis 與批次 API，token 預設值 4096 改正為 16384，修正兩句過時的限制；圖譜維護指令從 README 移到 `docs/development.md`。數字逐一對回 `week-10-r-stage.md` 與版本表，連結、腳本與設定名稱都存在；不改程式、不呼叫模型。架構圖要推上 GitHub 後才能確認顯示 |
