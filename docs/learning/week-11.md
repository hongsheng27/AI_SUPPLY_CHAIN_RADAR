# Week 11：架構整理 / Week 11: architecture polish

重讀整個專案之前，先把架構上看到的問題修掉，讓之後讀到的就是最後的樣子。

Before reading the whole project again, fix the architecture problems found in
review, so that what is read is the final shape.

## 改什麼 / What changes

五個分支。第一個先做完，其他四個同時從它開始，盡量不碰同一個檔案。

Five branches. The first one is done; the other four start from it at the same
time and stay out of each other's files as far as possible.

| 分支 / Branch | 問題 / Problem | 做法 / Change |
| --- | --- | --- |
| `week-11/foundation` | 32 個服務檔案平放在一個資料夾，低層還會反過來引用高層 / 32 service files sat in one folder, and lower layers imported higher ones | 分成 8 個套件、引用只能往下，並用測試守住 / Eight packages, imports only point down, and a test keeps it that way |
| Ask | 問 Unimicron 會被當成 Micron，問到的公司也只認一家；有些供應商被標成下游 / A question on Unimicron was read as one on Micron, and only one company was ever recognised; some suppliers were labelled downstream | 改用全專案共用的公司辨識，支援多家公司；上下游看關係的種類，不看箭頭 / Use the resolver the rest of the project uses, and support several companies; tell supplier from customer by the type of the link, not by its arrow |
| 新增文件 / Add a document | 從網頁新增的文章不能抽取，畫面也不說原因 / An article added from the web page could not be extracted, and the page did not say why | 抽取前自動分段，prompt 版本跟著程式碼走，錯誤原因顯示在畫面上 / Segment before extracting, keep prompt versions with the code, show the reason on the page |
| Thesis 內部 / Thesis internals | 執行紀錄是沒有型別的巢狀 JSON，三個檔案直接讀寫；評判、圖距離、證據狀態擠在同一個檔案 / The run ledger is untyped nested JSON that three files read and write; the judge, graph distance and evidence state share one file | 給紀錄一個型別，把三件事拆開，行為不變 / Give the ledger a type and split the three jobs, with no change in behaviour |
| `week-11/docs` | 文件寫的是舊系統；有八支腳本照著跑會弄壞資料或得到錯的結果 / The documents describe an older system, and eight scripts would damage data or give wrong results if run | 重寫文件，刪掉那些腳本 / Rewrite the documents and delete those scripts |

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
- **加什麼 / Added**：原問題查一次，每家公司再各查一次（加上它所在的節點和上下游節點的名稱），結果一起融合。
  One search with the plain question and one more per company, adding the names of its supply-chain nodes and the ones next to them, all fused together.
- **動不動既有行 / Existing lines**：會，換掉舊的公司辨識。
  Yes: the old company detection is replaced.
- **做到一半發現的 / Found on the way**：圖上 9 條節點關係，有 4 條標錯。兩條方向反了：CoWoS 依賴 ABF 載板，載板卻被標成 CoWoS 的下游。另外兩條是 `related_to`，本來就沒有方向，卻也被標了一個。原因是程式只看箭頭，但 `depends_on` 的箭頭是從客戶指向供應商。現在改看關係的種類，agent 用的工具也一起修。這些標籤是給模型看的，畫面上不會出現。
  Four of the 9 links between nodes were labelled wrongly. Two were the wrong way
  round: CoWoS depends on ABF substrates, yet the substrate was called downstream of
  CoWoS. The other two are `related_to`, which has no direction, and were given one.
  The code looked only at the arrow, and a `depends_on` arrow runs from the customer
  to the supplier. Now the type of the link decides, in the agent's tool as well.
  Only the model sees these labels; no page shows them.
- **順便修的 / Fixed along the way**：embedding 服務斷線時，畫面原本只說「500」。現在和語言模型一樣，回 502 並寫出原因。
  When the embedding service was down, the page only said "500". It now answers 502
  with the reason, as it already did for the language model.

### 新增文件 / Add a document

- **動哪些檔案 / Files**：`services/documents/`、`services/signals/`、`ai/prompts/` 的版本標籤、`routes/sources.py`、Sources 的畫面、`docker-compose.yml`、CI。
  `services/documents/`, `services/signals/`, the version labels in `ai/prompts/`, `routes/sources.py`, the Sources pages, `docker-compose.yml` and CI.
- **加什麼 / Added**：自動分段、英文分段 prompt、一次登記所有 prompt 版本的指令、可以同時處理多段的抽取，還有一篇自己寫的範例文章，沒有金鑰的人也能走完整個流程。
  Automatic segmentation, an English segmentation prompt, one command that records every prompt version, extraction that handles several segments at once, and a sample article written for this repo, so that someone without a key can go through the whole flow.
- **動不動既有行 / Existing lines**：會，抽取不再拒絕沒分段的文件。
  Yes: extraction no longer refuses a document without segments.
- **做到一半發現的 / Found on the way**：三件事，都一起修了。
  Three things, all fixed here.
  - 模型抄每一段的開頭時，可能把 `#` 寫成 `##`，或把換行寫成空格，整篇就被拒絕。現在只比對文字；答案不能用時，再問一次。
    When it copies the first words of a part, the model may write `#` as `##`, or a
    line break as a space, and then the whole document was refused. Now only the words
    are compared, and an answer that cannot be used is asked for once more.
  - 瀏覽器送出的換行是兩個字元，跨行的引文永遠對不上。現在存之前先統一。
    A browser sends each line break as two characters, so a quote across two lines
    never matched. They are made plain before the text is stored.
  - 建搜尋索引時，每一段各送一次請求，21 段要 21.5 秒。現在 16 段一起送，只要 2.6 秒，向量一樣。
    Indexing sent one request per passage, which took 21.5 seconds for 21 of them.
    Sixteen now go together, and it takes 2.6 seconds, with the same vectors.

### Thesis 內部 / Thesis internals

- **動哪些檔案 / Files**：`services/theses/`、`services/graph/` 和它們的測試；用到的路由和腳本只改引用。
  `services/theses/`, `services/graph/` and their tests. The route and the scripts that use them only change their imports.
- **加什麼 / Added**：`run_ledger.py`（紀錄的型別）、`judge.py`（問評審、存答案）、`evidence_state.py`（算狀態）、`graph_distance.py`（在圖上隔幾步）。`thesis_service.py` 拆完就沒了。
  `run_ledger.py` (the types of the record), `judge.py` (asks the judge and stores the
  answer), `evidence_state.py` (works out the state) and `graph_distance.py` (how far
  apart on the graph). Nothing is left of `thesis_service.py`.
- **動不動既有行 / Existing lines**：會，但存進資料庫的 JSON 一個欄位都不變。
  Yes, but the JSON stored in the database keeps every field as it was.

### 文件和腳本 / Documents and scripts

- **動哪些檔案 / Files**：`docs/`、`README.md`、`backend/scripts/`；程式只動 `rag/retrieval.py`、`schemas/evaluation.py` 和圖的說明文字。
  `docs/`, `README.md` and `backend/scripts/`. In the code only `rag/retrieval.py`,
  `schemas/evaluation.py` and the messages about the graph.
- **加什麼 / Added**：`docs/README.md`（從哪裡開始讀）、`docs/design-decisions.md`（每個選擇的理由和代價）、`docs/history/`（最早的計畫和資料模型）、`backend/scripts/README.md`（每支腳本做什麼、要不要錢）。
  `docs/README.md` (where to start), `docs/design-decisions.md` (the reason for each
  choice, and its cost), `docs/history/` (the first plan and data model) and
  `backend/scripts/README.md` (what each script does, and whether it costs money).
- **動不動既有行 / Existing lines**：會。架構、模型呼叫、搜尋和圖的四份文件重寫，八支腳本刪掉，三個沒人用的搜尋函式和兩個沒人用的型別也刪掉。
  Yes. Four documents are rewritten: architecture, model calls, search and the graph.
  Eight scripts go, and so do three search functions and two types that nothing
  used.

五個分支一共刪掉 11 支腳本：這個分支八支，其他分支三支，在最後兩列。程式碼都還在 git 歷史裡。

Eleven scripts go in all: eight in this branch, and three in the others, in the last
two rows. All of them are still in the git history.

| 腳本 / Script | 為什麼刪 / Why it goes |
| --- | --- |
| `create_tables` | 繞過 migration 建表，之後 migration 就跑不動 / Makes the tables without the migrations, which then fail |
| `chunk_source_documents` | 用舊的長度切段，而且不寫搜尋要用的欄位 / Cuts passages at the old length, and leaves out the column that search uses |
| `embed_document_chunks` | 向量算在錯的欄位上，加 `--force` 會蓋掉全部 205 個向量 / Makes vectors from the wrong column; with `--force` it would overwrite all 205 |
| `extract_case_folder` | 整篇一次抽取，也不記 prompt 版本 / Reads a document in one go, and records no prompt version |
| `seed_evaluation_cases` | 5 個案例指向已經刪掉的文件 / Its 5 cases point at documents that are gone |
| `query_company_graph_context` | 自己抄了一份查圖的邏輯，上下游也標錯；公司頁面看得到一樣的東西 / Its own copy of the graph lookup, with the same mistake in direction; the company page shows the same |
| `search_document_chunks` | 只做向量那一半，卻說是產品的搜尋 / Only the vector half, though it says it is what the product runs |
| `backfill_signal_graph_mapping`（和它的 `signal_graph_backfill_service` / and its service） | 另一套較弱的比對規則，不看別名；`resolve_signal_companies` 做得更好 / A second, weaker matching rule that ignores aliases; `resolve_signal_companies` does it better |
| `extract_one_signal`、`persist_one_signal`（地基 / Foundation） | 第 4 週起就啟動不了，因為要用的函式已經不在 / Have not started since week 4, because the function they need is gone |
| `seed_prompt_versions`（新增文件 / Add a document） | 會把今天的 prompt 記成 `v1`；改用 `register_prompt_version --all` / Would record today's prompt as `v1`; `register_prompt_version --all` takes its place |

圖的頁面原本說有 89 條「舊的關係值」會顯示成 unknown。其實那 89 條的種類都正確，只是沒有附來源文件，所以改成照實說。

The graph page said that 89 links were "legacy relation values" shown as unknown.
Their types are all valid. What they lack is a source document, so the page now says
that instead.

Thesis 頁面也多了一句話：這些判斷是模型做的，而且它太容易給方向，要當成線索自己查。抽查的結果一直只寫在文件裡，看畫面的人不會知道。

The thesis page gains a line as well: a model made these judgments, it gives a
direction too easily, and they are leads to check. Until now the result of that check
was only in the documents, where someone reading the page would not see it.

另外補了一個一直缺的測試：用向量搜尋的那段 SQL。其他測試都跑在 SQLite 上，而 SQLite 沒有向量，所以這段寫錯了也不會有人發現。現在 CI 會在真的 Postgres 上跑它。

One missing test was added too: the SQL that searches by vectors. Every other test
runs on SQLite, which has no vectors, so a mistake there would have gone unnoticed.
CI now runs it on a real Postgres.

## 圖有沒有幫到檢索 / Does the graph help retrieval?

八月量過一次，沒有差別；但那 34 題只有 5 題認得出公司，等於沒真的用到圖。這週把公司認對之後，重新量。**對 Ask 的檢索，還是幾乎沒有差別**：同一個想法換幾種寫法，30 題保留題的 recall@5 在 0.66 到 0.73 之間跳動，不用圖是 0.66。30 題太少，分不出誰比較好。

A test in August found no difference, but a company was recognised in only 5 of its
34 questions, so the graph was hardly used. This week it was measured again, with
the right companies. **For Ask's retrieval it still makes almost no difference.**
Written several ways, the same idea scores between 0.66 and 0.73 recall@5 on the 30
held-out questions, against 0.66 with no graph. Thirty questions are too few to tell
those apart.

所以做法不是挑分數最高的，而是挑說得通、而且兩組題目都不會變差的：原問題永遠自己查一次，圖只是多給幾票；加節點名，不加同業公司名。換掉原本的做法，是因為它會認錯公司：30 題裡 6 題認錯，另外 6 題一家都沒認出來。新的做法兩種都是 0；有 7 題漏了圖裡沒有的名字（Powertech、Gudeng、EMC、AIC）。

So the design was not picked for the highest score. It was picked because it makes
sense and does no harm on either question set: the plain question is always
searched by itself, and the graph only adds votes; node names are added,
competitors' names are not. The old design is replaced because it named the wrong
company in 6 of the 30 questions, and none at all in 6 more. The new one does neither.
In 7 questions it leaves out a name that the graph does not have (Powertech, Gudeng,
EMC, AIC).

**圖真正有用的地方是找 thesis 的證據。** 三個假設和 1,052 筆 signal 全部比對過一次，其中 312 筆真的有方向。只有「往上下游多走一步」這條路找得到的有 31 筆，語意搜尋（最接近的 30 筆）和名稱比對都沒找到。

**Where the graph does help is finding evidence for a thesis.** Three assumptions
were judged against all 1,052 signals, and 312 pairs pointed one way or the other.
Thirty-one of those were found only by going one step up or down the graph. Neither
semantic search (the 30 closest summaries) nor name matching found them.

## API 預算 / API budget

上限 US$1.08，全部分支合計。Embedding 用 Voyage，不列金額。

The limit is US$1.08 across all branches. Embeddings run on Voyage and are
not priced here.

| 項目 / Item | 上限 / Limit | 花掉 / Spent |
| --- | --- | --- |
| Ask：實際問幾題 / Ask: a few real questions | $0.10 | $0.008 |
| 新增文件：真的分段和抽取 / Add a document: real segmentation and extraction | $0.45 | $0.125 |
| Thesis 內部 / Thesis internals | $0 | $0 |
| 最後整合檢查 / Final check together | $0.30 | $0.044 |
| 沒有分配 / Not assigned | $0.23 | $0 |
| **合計 / Total** | **$1.08** | **$0.18** |

## 合在一起檢查 / Checked together

五個分支合在一起之後跑的。呼叫真模型的部分，用的是資料庫的臨時副本，檢查完就刪掉。

Run with all five branches combined. The parts that call real models used a temporary
copy of the database, which was deleted afterwards.

| 檢查 / Check | 結果 / Result |
| --- | --- |
| 測試 / Tests | 970 個通過，lint 和前端 build 也通過 / 970 pass, and so do the linters and the frontend build |
| 空的 Postgres / An empty Postgres | migration、跑兩次的安裝步驟、向量搜尋的測試都通過 / The migrations, the set-up run twice, and the vector search tests pass |
| Docker，沒有金鑰 / Docker, with no key | 14 個頁面都打得開；範例文章可以新增、抽取、建索引、發問 / 14 pages open, and the sample article can be added, extracted, indexed and asked about |
| 新增一篇文章，真模型 / A new article, real models | 範例文章 19 秒抽出 10 筆 signal，沒有一筆被擋；Ask 找得到，也引用了它 / The sample article gave 10 signals in 19 seconds, none rejected, and Ask found and cited it |
| Ask，真模型 / Ask, real models | Unimicron 認對了；對 TSMC 來說，ABF 載板和設備標成上游 / Unimicron is recognised, and for TSMC the ABF substrate and the equipment are upstream |
| 評判，真模型 / Judging, real models | 一步 24 對，10 秒，0 失敗 / One step of 24 pairs took 10 seconds, and none failed |
| 金鑰被拒絕 / A key that is refused | Ask 和建索引都回 502，寫出原因，也沒有存下半套資料 / Ask and indexing answer 502 with the reason, and nothing half done is stored |

還沒做的：用眼睛在瀏覽器裡看過每一頁。改過的 CI 要推上去才會跑。

Not done: looking at each page in a browser. The changed CI runs only after a push.

## 檔案搬到哪 / Where the files moved

舊筆記裡的路徑沒有改，用這張表對照。都在 `backend/app/services/` 底下。

Older notes keep their paths; use this table. All of these are under
`backend/app/services/`.

| 套件 / Package | 檔案 / Files |
| --- | --- |
| `common/` | `read_service_helpers`, `run_trace`, `current_signals` (new) |
| `graph/` | `entity_resolution`, `graph_mapping`, `graph_read_service`, `graph_visualization_service`, `company_context` (new), `edge_warnings` (new), `graph_distance` (from `thesis_service`) |
| `documents/` | `source_document_service`, `document_segmentation_service`, `source_index_service`, `batch_index_service`, `batch_source_selection_service` |
| `signals/` | `extraction_service`, `extraction_run_service`, `batch_extraction_service`, `dedupe`, `grounding` |
| `ask/` | `ask_service` |
| `theses/` | `judge` and `evidence_state` (both from `thesis_service`), `run_ledger` (new), `thesis_read_service`, `thesis_workflow_service`, `thesis_decomposition_service`, `candidate_generation`, `evidence_mapping_service`, `mapping_run_read_service`, `agent_runtime`, `agent_stage`, `agent_tools` |
| `evaluation/` | `evaluation_service`, `evaluation_read_service` |
| `reports/` | `weekly_report_service`, `dashboard_service` |

文件也搬了四份。

Four documents moved too.

| 現在 / Now | 以前 / Before |
| --- | --- |
| `docs/history/project-plan.md` | `AI_SUPPLY_CHAIN_RADAR_PROJECT_PLAN .md` |
| `docs/history/data-model.md` | `AI_SUPPLY_CHAIN_RADAR_DATA_MODEL_V0_3.md` |
| `docs/history/frontend-regeneration-prompt.md` | `docs/frontend-ui-regeneration-prompt.md` |
| `docs/history/week-09-graph-evidence.md` | `docs/week-09-graph-evidence-notes.md` |

## 參考：檢索的每一種做法 / Reference: every retrieval design tried

數字是 recall@5：前 5 段裡找到了幾成該找到的文件。括號是和「不用圖」相比，變好和變差的題數。「開發題」是 68 題中文題和當時的 20 篇中文文件；「保留題」是 30 題英文題和現在的 26 篇英文文件。

Recall@5 is the share of the expected documents found in the first five passages.
The brackets count the questions that got better and worse than with no graph.
"Development" is 68 Chinese questions over the 20 Chinese documents of that time;
"held-out" is 30 English questions over today's 26 English documents.

| 做法 / Design | 開發題 / Development | 保留題 / Held-out |
| --- | --- | --- |
| 不用圖 / No graph | 0.858 | 0.664 |
| 原本的 Ask：一家公司，同一個查詢 / Ask before this week: one company, same query | 0.868 (3, 2) | 0.712 (5, 1) |
| 正確辨識，只用第一家 / Right company, first one only | 0.853 (3, 4) | 0.734 (6, 2) |
| 正確辨識，全部放進同一個查詢 / Right companies, all in one query | 0.853 (3, 4) | 0.693 (4, 2) |
| 同上，只加自己的節點 / Same, own nodes only | – | 0.661 (2, 2) |
| 同上，只加公司名稱 / Same, company names only | – | 0.718 (5, 1) |
| 查兩次：有圖和沒圖 / Two searches, with and without the graph | 0.863 (3, 2) | 0.679 (2, 0) |
| 每家公司各查一次，加全部鄰居 / One search per company, all neighbours | 0.870 (3, 1) | 0.705 (5, 0) |
| 同上，公司名改英文 / Same, company names in English | – | 0.661 (1, 1) |
| **每家公司各查一次，只加節點名（採用）/ One search per company, node names only (adopted)** | **0.873 (2, 0)** | **0.668 (2, 1)** |
