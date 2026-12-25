# Week 11：架構整理 / Week 11: architecture polish

重讀整個專案之前，先把架構上看到的問題修掉，讓之後讀到的就是最後的樣子。

Before reading the whole project again, fix the architecture problems found in
review, so that what is read is the final shape.

## 改什麼 / What changes

四個分支。第一個先做完，另外三個同時從它開始，彼此不碰同一個檔案。

Four branches. The first one is done; the other three start from it at the same
time and do not touch the same files.

| 分支 / Branch | 問題 / Problem | 做法 / Change |
| --- | --- | --- |
| `week-11/foundation` | 32 個服務檔案平放在一個資料夾，低層還會反過來引用高層 / 32 service files sat in one folder, and lower layers imported higher ones | 分成 8 個套件、引用只能往下，並用測試守住 / Eight packages, imports only point down, and a test keeps it that way |
| Ask | 問 Unimicron 會被當成 Micron，問到的公司也只認一家 / A question on Unimicron was read as one on Micron, and only one company was ever recognised | 改用全專案共用的公司辨識，支援多家公司 / Use the resolver the rest of the project uses, and support several companies |
| 新增文件 / Add a document | 從網頁新增的文章不能抽取，畫面也不說原因 / An article added from the web page could not be extracted, and the page did not say why | 抽取前自動分段，prompt 版本跟著程式碼走，錯誤原因顯示在畫面上 / Segment before extracting, keep prompt versions with the code, show the reason on the page |
| Thesis 內部 / Thesis internals | 執行紀錄是沒有型別的巢狀 JSON，三個檔案直接讀寫；評判、圖距離、證據狀態擠在同一個檔案 / The run ledger is untyped nested JSON that three files read and write; the judge, graph distance and evidence state share one file | 給紀錄一個型別，把三件事拆開，行為不變 / Give the ledger a type and split the three jobs, with no change in behaviour |

### 地基 / Foundation

- **動哪些檔案 / Files**：`backend/app/services/` 全部搬進套件；`ai/providers/`、`main.py`。
  All of `backend/app/services/` moves into packages; also `ai/providers/` and `main.py`.
- **加什麼 / Added**：`tests/test_architecture.py`；一種「模型服務沒回應」的錯誤，所有路由都回 502 和原因。
  `tests/test_architecture.py`, and one error for "the model service gave no answer", which every route answers with 502 and the reason.
- **動不動既有行 / Existing lines**：只動引用路徑，搬了兩個函式，刪掉兩支從第 4 週起就無法執行的腳本。
  Only import paths; two functions move; two scripts that had failed to import since week 4 are deleted.

### Ask

- **動哪些檔案 / Files**：`services/ask/`、`rag/hybrid.py`、`schemas/ask.py`、Ask 的畫面元件、`scripts/run_retrieval_eval.py`。
  `services/ask/`, `rag/hybrid.py`, `schemas/ask.py`, the Ask component, `scripts/run_retrieval_eval.py`.
- **加什麼 / Added**：原問題查一次，每家公司再各查一次（加上它在圖上的鄰居），結果一起融合。
  One search with the plain question and one more per company with its graph neighbours, all fused together.
- **動不動既有行 / Existing lines**：會，換掉舊的公司辨識。
  Yes: the old company detection is replaced.

### 新增文件 / Add a document

- **動哪些檔案 / Files**：`services/documents/`、`services/signals/`、`ai/prompts/` 的版本標籤、`routes/sources.py`、Sources 的畫面、`docker-compose.yml`。
  `services/documents/`, `services/signals/`, the version labels in `ai/prompts/`, `routes/sources.py`, the Sources pages, `docker-compose.yml`.
- **加什麼 / Added**：自動分段、英文分段 prompt、一次登記所有 prompt 版本的指令、可以同時處理多段的抽取。
  Automatic segmentation, an English segmentation prompt, one command that records every prompt version, and extraction that handles several segments at once.
- **動不動既有行 / Existing lines**：會，抽取不再拒絕沒分段的文件。
  Yes: extraction no longer refuses a document without segments.

### Thesis 內部 / Thesis internals

- **動哪些檔案 / Files**：只有 `services/theses/`、`services/graph/` 和它們的測試。
  Only `services/theses/`, `services/graph/` and their tests.
- **加什麼 / Added**：`run_ledger.py`、`judge.py`、`evidence_state.py`。
- **動不動既有行 / Existing lines**：會，但存進資料庫的 JSON 一個欄位都不變。
  Yes, but the JSON stored in the database keeps every field as it was.

## 圖有沒有幫到檢索 / Does the graph help retrieval?

以前沒量過。做法在 68 題中文開發題上選，再用 30 題英文保留題確認。數字是 recall@5：前 5 段裡找到了幾成該找到的文件。

This had never been measured. The design was chosen on the 68 Chinese development
questions and confirmed on the 30 English held-out ones. The figures are recall@5:
the share of the expected documents found in the first five passages.

| 做法 / Design | 開發題 / Development (68) | 保留題 / Held-out (30) |
| --- | --- | --- |
| 不用圖 / No graph | 0.858 | 0.664 |
| 原本的 Ask / Ask before this week | 0.868 (3 better, 2 worse) | 0.712 (5 better, 1 worse) |
| 公司名都加進同一個查詢 / All companies in one query | 0.853 (3 better, 4 worse) | 0.693 (4 better, 2 worse) |
| **每家公司各查一次，再融合 / One search per company, then fused** | **0.870** (3 better, 1 worse) | **0.705** (5 better, 0 worse) |

圖有小幅幫助，而且新做法在保留題上沒有讓任何一題變差。30 題太少，不能說它比原本的好；換掉原本的做法，是因為它會認錯公司（30 題裡 6 題認錯、6 題漏掉）。

The graph helps a little, and with the new design no held-out question got worse.
Thirty questions are too few to call it better than the old one. The old one is
replaced because it named the wrong company in 6 of the 30 questions and missed
one in 6 more.

## API 預算 / API budget

上限 US$1.08，四個分支合計。Embedding 用 Voyage，不列金額。

The limit is US$1.08 across all four branches. Embeddings run on Voyage and are
not priced here.

| 項目 / Item | 上限 / Limit |
| --- | --- |
| Ask：實際問幾題 / Ask: a few real questions | $0.10 |
| 新增文件：真的分段和抽取 / Add a document: real segmentation and extraction | $0.45 |
| Thesis 內部 / Thesis internals | $0 |
| 最後整合檢查 / Final check together | $0.30 |

## 檔案搬到哪 / Where the files moved

舊筆記裡的路徑沒有改，用這張表對照。都在 `backend/app/services/` 底下。

Older notes keep their paths; use this table. All of these are under
`backend/app/services/`.

| 套件 / Package | 檔案 / Files |
| --- | --- |
| `common/` | `read_service_helpers`, `run_trace`, `current_signals` (new) |
| `graph/` | `entity_resolution`, `graph_mapping`, `graph_read_service`, `graph_visualization_service`, `company_context` (new), `edge_warnings` (new) |
| `documents/` | `source_document_service`, `document_segmentation_service`, `source_index_service`, `batch_index_service`, `batch_source_selection_service` |
| `signals/` | `extraction_service`, `extraction_run_service`, `batch_extraction_service`, `dedupe`, `grounding`, `signal_graph_backfill_service` |
| `ask/` | `ask_service` |
| `theses/` | `thesis_service`, `thesis_read_service`, `thesis_workflow_service`, `thesis_decomposition_service`, `candidate_generation`, `evidence_mapping_service`, `mapping_run_read_service`, `agent_runtime`, `agent_stage`, `agent_tools` |
| `evaluation/` | `evaluation_service`, `evaluation_read_service` |
| `reports/` | `weekly_report_service`, `dashboard_service` |
