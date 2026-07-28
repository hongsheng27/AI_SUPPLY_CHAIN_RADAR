# Week 9 — 真實定錨語料批次管線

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
