# Week 4 學習筆記：Multi-source / Multi-signal Extraction Pipeline

## 本週目標

在 Week 1-3 已經完成：

```text
source document -> one extracted signal
company -> supply-chain graph context
```

本週把 extraction pipeline 做深，整合進目前乾淨的 v0.4 架構：

```text
multi-file case folder
-> save each file as SourceDocument
-> one SourceDocument gets one ExtractionRun
-> one ExtractionRun can produce many ExtractedSignal rows
-> each signal must pass evidence_text grounding
-> dedupe within the same source/run
-> map company/node strings back to Week 3 graph context
```

本週先做 AI extraction pipeline，不做 frontend、不做 RAG、不做 embedding、不做 pgvector。

## Week 4 schema 取捨紀錄

權威 data model 以 UUID 作為正式主鍵設計；目前 learning codebase 仍使用
SQLite + integer primary key。Week 4 先沿用現有 int id，避免在
`ExtractionRun` 這一步同時引入全專案 id migration。

這是暫時的 learning-path 取捨，不是修改 data model 權威設計。之後切到
PostgreSQL / Alembic 時，應該再統一評估是否遷移到 UUID。

## 今天要做什麼

1. 理解為什麼一份文件應該能抽多個 signals。
2. 建立或補齊最小 `ExtractionRun` model。
3. 設計 multi-signal Pydantic container schema：
   - `ExtractedSignalList`
   - 或 `MultiSignalExtractionResult`
4. 修改 extraction prompt：
   - 要求 JSON array
   - 每個 item 都是一筆 distinct signal
   - 每筆 signal 都要有 `evidence_text`
   - `evidence_text` 必須逐字取自原文
5. 實作 grounding validation：
   - `evidence_text` 必須是 source text 的 verbatim substring
   - grounding failed signal 不寫入正式 `ExtractedSignal`
   - failed item 保留在 log 或 `ExtractionRun.raw_output`
6. 實作最小 dedupe：
   - 同一 source/run 內以 `(company, node, signal_type)` 去重
   - 跨 source duplicates 只標記 review，不刪除
7. 實作 graph mapping：
   - company 先用 `name / name_en / ticker` exact match
   - node 先用 `SupplyChainNode.name` exact match
   - `CompanyAlias` 延後
8. 寫 case folder runner：
   - 讀多份 `.txt` / `.md`
   - 每份建立 `SourceDocument`
   - 每份跑一次 extraction
   - 每份建立一個 `ExtractionRun`
   - 落地多筆 `ExtractedSignal`
9. 保留 mock provider，讓 pipeline 不需要每次打 LLM API。

## 我需要理解的概念

### 1. 為什麼一份文件會有多個 signals

真實財報、新聞或法說會摘要通常不只講一件事。

同一份文件可能同時包含：

```text
capex increase
capacity constraint
pricing pressure
customer order change
inventory issue
technology transition
```

如果硬壓成一筆 signal，會丟掉研究資訊。

Week 4 的重點是把 Week 1-2 的：

```text
one source -> one signal
```

升級成：

```text
one source -> many grounded signals
```

### 2. Grounding validation 是什麼

`evidence_text` 是 AI 說「我根據這段原文抽出 signal」的證據。

但 LLM 可能改寫、摘要，甚至編出不存在的 quote。

所以本週先用最嚴格規則：

```text
evidence_text must be an exact substring of source_text
```

驗證失敗的 signal 不進正式資料，避免污染後面的 RAG、evaluation 和 thesis validation。

### 3. ExtractionRun 是什麼

`ExtractionRun` 代表一次模型抽取。

Week 4 的正確關係是：

```text
SourceDocument 1
-> ExtractionRun 1
-> many ExtractedSignal
```

如果 case folder 有多份文件，就會是：

```text
case folder
-> many SourceDocuments
-> each SourceDocument has one ExtractionRun
-> each ExtractionRun has many ExtractedSignals
```

不是整個 folder 共用一個 run。

### 4. Dedupe 和保留多來源證據的取捨

同一份文件裡，同一個 signal 可能被抽到兩次。

本週先用同一 source/run 內的最小 key：

```text
(company, node, signal_type)
```

同 key 多筆時，保留 evidence 較強或 salience 較高的那筆。

但跨 source 的 duplicate 不急著刪掉，因為多份來源支持同一件事本身就是重要 evidence。

### 5. Graph mapping 在 extraction pipeline 的角色

LLM 輸出通常是文字：

```text
company = TSMC
supply_chain_node = CoWoS / Advanced Packaging
```

Week 4 要初步把它對回 Week 3 的 graph rows：

```text
Company
SupplyChainNode
```

本週先做 exact match，不做完整 entity resolution。

## AI 可以代做的部分

- `ExtractionRun` SQLAlchemy boilerplate
- Pydantic container schema 樣板
- case folder runner 的檔案讀取
- mock provider multi-signal output
- persistence boilerplate
- log / print output formatting

## 我不能跳過的部分

- 能解釋為什麼 one source 可能有 many signals
- 能解釋 grounding validation 如何降低 hallucination
- 能決定 grounding failed signal 的處理方式
- 能解釋為什麼一份 SourceDocument 對一個 ExtractionRun
- 能解釋 dedupe key 的取捨
- 能看懂 company/node exact match 如何連回 Week 3 graph
- graph 對應不到公司或節點的 signal 仍然要落地存進 ExtractedSignal，company_id / node_id 留 null 並標記 unresolved，不得因為對不到 graph 就丟棄該 signal。（grounding failed 才不寫入；graph unresolved 要寫入。這是兩件不同的事，不要混淆。）ExtractedSignal 的 company_id / node_id 本來就是 nullable，schema 已允許這種狀態。
- 能看懂 prompt 如何要求 JSON array 和 verbatim evidence_text

## 補知識方向

只需要先補這些最小知識：

- Pydantic nested validation：驗證 list of models
- JSON array structured output：讓 LLM 回傳多筆資料
- Exact substring grounding：`evidence_text in source_text`
- Dedupe basics：key、保留規則、跨來源證據
- ExtractionRun：一次模型呼叫的紀錄
- Entity resolution MVP：exact match 先於 alias / fuzzy match

## 完成標準

執行 case folder runner 後，可以完成：

```text
multi-file case folder
-> save each file as SourceDocument
-> create one ExtractionRun per SourceDocument
-> extract multiple signals per document
-> validate every evidence_text
-> skip or log grounding failed signals
-> dedupe within the same source/run
-> map company/node to graph context when possible
-> save grounded ExtractedSignal rows
```

並且能用自己的話解釋：

```text
Week 4 的價值不是 UI，
而是把 AI extraction 從 toy one-signal demo
升級成可追蹤、可驗證、可落地的 multi-signal pipeline。
```

## 目前完成紀錄

已完成：

```text
ExtractionRun model
MultiSignalExtractionResult Pydantic container
multi-signal extraction prompt / tool schema
mock provider multi-signal output
grounding service
dedupe service
exact graph mapping service
case folder runner
SourceDocument / ExtractionRun / ExtractedSignal persistence
running -> success / failed ExtractionRun lifecycle
failed-run validation with --force-invalid-output
```

目前 runner 可執行：

```bash
LLM_PROVIDER=mock .venv/bin/python -m backend.scripts.extract_case_folder backend/app/data/sources
```

失敗路徑驗證：

```bash
.venv/bin/python -m backend.scripts.extract_case_folder --force-invalid-output backend/app/data/sources
```

失敗路徑應保留 `ExtractionRun.status = failed` 和 `error_message`，但不寫入正式
`ExtractedSignal`。

## 本週預計新增或修改的檔案

- `backend/app/models/extraction_run.py`
- `backend/app/models/extracted_signal.py`
- `backend/app/models/__init__.py`
- `backend/app/schemas/extracted_signal.py`
- `backend/app/ai/prompts/extract_signal.py`
- `backend/app/ai/providers/mock_provider.py`
- `backend/app/services/extraction_service.py`
- `backend/app/services/grounding.py`
- `backend/app/services/dedupe.py`
- `backend/app/services/graph_mapping.py`
- `backend/scripts/extract_case_folder.py`
- `docs/ai-pipeline.md`
- `AI_SUPPLY_CHAIN_RADAR_DATA_MODEL_V0_3.md`
- `docs/learning/week-04.md`

## 建議使用者手打的部分

- multi-signal Pydantic schema 的核心欄位
- extraction prompt 的 JSON array 指令
- `evidence_text` 逐字取自原文的 prompt 規則
- grounding validation 的核心判斷
- grounding failed signal 的處理分支
- dedupe key 和保留規則
- graph mapping 的 exact match 規則

## 可以交給 AI 代做的部分

- `ExtractionRun` model boilerplate
- case folder runner boilerplate
- mock provider 假資料
- service function wiring
- print / log formatting
- import / `__init__.py` 整理
- 文件格式整理

## 本週刻意不做

```text
frontend
RAG / retrieval
pgvector / embedding
thesis validation
full report generation
CompanyAlias
graph_mapping.py 本週只做 exact match（company 用 name / name_en / ticker，node 用 SupplyChainNode.name）加上 unresolved 標記。本週不得加入 fuzzy match、normalize（大小寫 / 全形半形 / 去空白）、CompanyAlias 查詢、LLM 二次確認、或多跳推理。這些屬於之後 CompanyAlias 那一步，現在做只會在 alias 之前搭一個之後要拆的臨時方案。
fuzzy grounding match
cross-source duplicate deletion
```

原本 Week 4 的 source workspace / minimal frontend 已移到 Week 8。
