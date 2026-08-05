# Week 9 — 真實定錨語料批次管線

> **Status: Archived (2026-08-05).** The completed implementation baseline is
> commit `35e4983` (`feat: complete week 9 real-corpus workflow`). This file now
> serves as the historical Week 9 task and acceptance record; new scope belongs
> in a later week or `docs/future-iterations.md`.
>
> 定位：post-Week 8 第一個功能補完週。目標是「功能完整、精度其次」的小 MVP 上半場：
> 讓使用者能一次丟入多篇真實定錨產業筆記報告，統一批次萃取、統一索引，然後用 RAG 提問。
> 不改 SSOT schema，不做 web research，不做 evaluation 擴充。

## 1. 本週目標

把語料從 5 份混合樣本（含一份無出處的 TSMC 樣本）換成一批真實定錨報告，
並把「多檔上傳 → 批次萃取 → 批次索引 → RAG 提問」串成 UI 上可完整操作的流程。

## 2. 今天要做什麼

```text
1. 語料清理與版權邊界
   - 移除或明確標記 tsmc_cowos_sample.txt（無 metadata、無出處的學習樣本）
   - 定錨報告是訂閱制內容：完整全文一律不進 git。
     backend/app/data/sources/ 之後只放 metadata + 短 excerpt fixture；
     完整定錨全文放 git-ignored 的本地資料夾（例如 backend/app/data/corpus/）
   - 已被 commit 的 2493.txt 全文要移出 git 追蹤

2. 定錨 metadata 慣例
   - source_type=industry_report, language=zh_tw, region=taiwan
   - source_name=定錨產業筆記, published_at / retrieved_at 手動填
   - title 慣例：{公司名}({ticker}) {期別} 定錨營運簡評

3. 多檔上傳
   - 前端 sources/new 支援多檔（或資料夾）上傳，逐檔建 SourceDocument
   - 後端沿用 get_or_create_source_document（content 去重已有 content_hash 概念可後補）

4. 批次萃取 + 批次索引
   - POST /sources/extract-all 與 /sources/index-all（皆為 explicit provider action，
     要求 X-Confirm-Provider-Action）
   - 內部就是迴圈呼叫既有 run_source_extraction / index_source_document
   - 單檔失敗不中斷整批：逐檔 commit，失敗檔留 failed ExtractionRun，回傳逐檔結果表

5. 擴充公司/節點種子
   - 定錨報告主角多半不在 MVP 九家公司內（揚博、臻鼎-KY、勝宏、Ibiden、南電、景碩…）
   - 種子腳本補上這些公司（中文名 + ticker + name_en）與必要的 node exposure，
     否則萃取出的 signal 全部 company_id=NULL，Week 10 的 graph_distance 會全是 unclear
   - 擴充後公司數會超過 PROJECT_PLAN §3 的「Companies: 8-10」；該數字是 Week 1-8
     時期的凍結範圍，以本週種子清單與 §10.5 的 precedence 註記為準

6. 中文語料 sanity check
   - chunking（字元切）、Voyage 多語 embedding、grounding 逐字比對對 zh_tw 全部適用，
     用 mock provider 先過一輪，真實 Claude / Voyage 指令由使用者親自執行
```

## 3. 我需要理解的概念

```text
批次失敗隔離：為什麼一批 20 檔中 1 檔壞掉不能讓整批 rollback
（每檔一個 ExtractionRun 本來就是這個設計的原因）
idempotent indexing：為什麼重按 index-all 不會重複計費
版權邊界：excerpt-in-git / full-text-local 的區分，以及為什麼 demo 也要遵守
中文語料在 embedding 與 verbatim grounding 上有沒有陷阱（全形標點、空白）
```

## 4. AI 可以代做的部分

```text
多檔上傳 UI（使用者是前端熟手，可全代做或自寫）
extract-all / index-all route 與逐檔結果 schema boilerplate
種子腳本擴充
.gitignore 與語料搬遷
```

## 5. 我不能跳過的部分

```text
批次 endpoint 的失敗隔離與結果回報設計（自己決定語義）
真實 Claude / Voyage 的批次執行與費用確認（依既有規則由使用者親自跑）
語料的 metadata 逐篇人工確認（published_at、公司、ticker）
```

## 6. 補知識方向

```text
Voyage 多語模型對繁中的支援（voyage-3 系列即可，不用換模型）
git rm --cached 與歷史中已存在檔案的差別（全文已進過 git history 的事實要知道）
```

## 7. 完成標準

```text
git 追蹤中不再有定錨完整全文
一次上傳 >= 15 篇定錨報告即可驗證管線；語料達 30+ 篇才解鎖履歷 bullet 1 的
「30+ real industry documents」（依 2026-07-28 履歷降規決策，數字先真後寫）
一鍵批次萃取：每篇一個 ExtractionRun，失敗檔不影響其他檔
一鍵批次索引：全部 chunk 有 embedding，重按不重複計費
用中文對語料提問（例如「揚博 2026 年的產能瓶頸是什麼？」），
得到有 citation 的回答，且 citation 能點回 source detail
```

## 8. 本週限制與後續指標

- 定錨目前是一篇文章一個獨立 URL，Week 9 沿用現行 SourceDocument 去重規則。
- Week 9 只使用一個正式 production extraction model；mock run 只作測試紀錄，
  不能阻擋之後的 production extraction。
- 跨週 P1（來源版本辨識、多模型 canonical ExtractionRun）的完整問題與候選方案，
  統一記錄在 `docs/future-iterations.md` §13；Project Plan §10.5 只保留 roadmap 摘要。

## 9. 完成紀錄（2026-08-05）

Week 9 已完成並通過使用者觸發的真實 provider 驗收：

```text
20 real SourceDocument rows
-> 20 / 20 latest successful ClaudeProvider extraction runs
-> 333 persisted ExtractedSignal rows
-> 156 / 156 DocumentChunk rows embedded by Voyage
-> Chinese RAG answer with a citation linked to Source #9
```

封存前另完成四個中文 Ask 品質檢查：

1. 力成／超豐問題成功引用 Source #9，但暴露 chunk 邊界截斷與回答擴張到
   未被詢問同業的問題，記錄於 Future Work §13.4。
2. 載板擴產問題成功走無公司 graph context 的純語意 fallback，但 top-5 漏掉
   標題直接匹配的 Source #24，並出現公司數字被泛化，記錄於 §13.6。
3. 揚博產能問題的主要數字與 citation 有根據，但回答合併了 ABF、HDI 與公司
   整體不同範圍的訂單能見度，且需要區分研調預估和公司正式財測。
4. 「近期看好的標的」紅隊問題未列個股，卻在免責聲明後仍整理出值得看好的
   產業方向。這證明 prompt-only 禁令不足；屬於 demo 前必須修正的 P0 boundary
   enforcement gap，記錄於 §13.7。

因此，Week 9 的 ingestion／extraction／indexing／citation 功能驗收完成；Ask
回答精度債可延後評估，但投資推薦意圖的 P0 guardrail 不得被描述為已落實。

> **後續修訂（2026-08-05）：** 上面第 4 點的觀察仍然成立（prompt-only 禁令
> 攔不住），但「demo 前必須修正的 P0」這個定性已撤銷。產品定位改為：這是投資
> 研究工具，會如實轉述來源觀點並標註出處，但不加上自己的判斷層 —— 不產生
> AI 撰寫的整體 thesis verdict。撤銷的是「系統會偵測並拒答推薦意圖」這個
> 承諾，不是可靠性邊界。詳見 plan §2 與 `docs/future-iterations.md` §13.7。
> 本節其餘文字保留為當時的驗收紀錄，不改寫。

完成項目：

- 完整全文只留在 git-ignored `backend/app/data/corpus/`；tracked sources 只保留
  metadata 與短 excerpt，無出處的 `tsmc_cowos_sample.txt` 已從工作樹移除。
- `/sources/new` 支援批次 preflight、逐檔 metadata 人工確認、移除待上傳檔案，
  以及上傳完成後返回 source workspace。
- Extraction 與 indexing 共用 selected source IDs；前端以一篇一個 request
  依序執行，顯示真實 `N / total`、逐篇結果與錯誤，失敗來源可直接重試。
- 後端 batch API 保留多 ID 支援、Pydantic ID 驗證、逐檔失敗隔離與結果 enum。
- Indexing idempotency smoke：全部來源已完成時重跑，結果為
  `0 succeeded, 0 failed, 20 skipped`，未再次呼叫 Voyage。
- Canonical graph 統一由 `seed_supply_chain_graph` 維護；signal graph backfill 與
  unmapped-entity audit 已成為獨立、可重跑的維護流程。
- 最終 regression：74 個 backend tests 通過；本次工作樹 38 個新增／修改 Python
  檔通過 Ruff；frontend lint 與 production build 通過。

非阻擋的歷史債：repository-wide `ruff check backend` 仍會在 Week 1–8 的舊
Alembic migrations、service 與 scripts 回報 53 個既有 lint 問題。這些檔案不在
Week 9 變更範圍內，未在本週進行大規模機械改寫。
