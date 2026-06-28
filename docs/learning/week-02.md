# Week 2 學習筆記：Database Persistence for SourceDocument + ExtractedSignal

## 本週目標

把 Week 1 的一次性 extraction prototype，改成可以把資料存進資料庫的最小流程。

本週先完成：

```text
SourceDocument row
-> run extraction
-> ExtractedSignal row
```

先不做完整 CRUD、不做前端、不做 RAG、不做 pgvector。

## 今天要做什麼

1. 安裝 SQLAlchemy。
2. 理解 Pydantic schema 和 SQLAlchemy model 的差別。
3. 建立 database connection / session boilerplate。
4. 建立 `SourceDocument` database model。
5. 建立 `ExtractedSignal` database model。
6. 寫一個最小 persistence script：
   - 讀取 Week 1 的 source text 和 metadata
   - 建立 `SourceDocument`
   - 呼叫現有 extraction service
   - 把 validated `ExtractedSignal` 存成資料庫 row
7. 查詢資料庫，確認資料真的被存下來。

## 我需要理解的概念

### 1. 為什麼需要資料庫

Week 1 的結果只存在 terminal output 裡。  
產品要能做 dashboard、RAG、evaluation、weekly report，就必須把來源文件和 AI 抽取結果保存下來。

### 2. Pydantic schema vs SQLAlchemy model

Pydantic schema 是 Python 程式邊界的資料驗證。

SQLAlchemy model 是資料庫 table 的 Python 表示。

簡化理解：

```text
Pydantic: 這份資料進入程式時是否合法？
SQLAlchemy: 這份資料要怎麼存在 database table？
```

Week 1 的 `ExtractedSignal` 是 Pydantic schema。  
Week 2 會新增 database model，讓同一類資料可以被保存。

### 3. SourceDocument 和 ExtractedSignal 的關係

`SourceDocument` 是原始資料來源。

`ExtractedSignal` 是 AI 從來源文件中抽出的結構化訊號。

一份 source document 之後可能抽出多個 signals，所以關係應該是：

```text
SourceDocument 1 -> many ExtractedSignal
```

本週先只做一份文件抽一個 signal。

### 4. 為什麼先不用 pgvector

pgvector 是給 semantic search / RAG 用的。  
現在還沒有 document chunk、embedding、retrieval，所以先加 pgvector 會讓學習焦點太散。

本週只學 relational storage：

```text
source_documents
extracted_signals
```

### 5. 為什麼 Alembic 可以晚一點

正式專案需要 Alembic 管理 migration。  
但 Week 2 的第一步可以先用 SQLAlchemy `create_all()` 建本地表，確認 model 和 persistence flow 正確。

等 table 設計穩定後，再加 Alembic。

## AI 可以代做的部分

- 建立這份學習筆記
- 解釋每一步在專案中的作用
- 檢查你手打的程式碼
- 補 database engine / session boilerplate
- 補 script argument parsing
- 補文件更新

## 我不能跳過的部分

- 能解釋 Pydantic schema 和 SQLAlchemy model 的差別
- 能解釋 `SourceDocument` 為什麼要獨立於 `ExtractedSignal`
- 能解釋 foreign key：`extracted_signals.source_document_id`
- 能看懂一個 ORM class 如何對應 database table
- 能看懂 session 的基本生命週期：open -> add -> commit -> query -> close

## 補知識方向

只需要先補這些最小知識：

- SQLAlchemy ORM：model class、mapped column、relationship
- Database session：為什麼不是直接呼叫 Python list append
- Primary key / foreign key：資料表之間怎麼連起來
- SQLite vs PostgreSQL：本地練習可先用 SQLite，MVP 最終用 PostgreSQL
- Alembic：migration 是什麼，為什麼 production 不直接 `create_all()`

## 完成標準

執行一個本地 script 後，可以完成：

```text
read source text + metadata
-> insert SourceDocument row
-> run extraction
-> insert ExtractedSignal row with source_document_id
-> query database and print stored signal
```

而且輸出的 `evidence_text` 仍然通過 Week 1 的 grounding rule。

## 本週已完成狀態

已完成最小 database persistence slice：

```text
source text + metadata
-> Claude or mock extraction
-> Pydantic validation
-> evidence_text grounding
-> insert SourceDocument row
-> insert ExtractedSignal row
-> join ExtractedSignal back to SourceDocument
```

已用 mock provider 跑通，也已用 Claude provider 跑通。

Claude 測試結果：

```text
Saved SourceDocument id=7
Saved ExtractedSignal id=4
source_document_id=7
company=TSMC
signal_type=capex_increase
```

JOIN 查詢確認：

```text
1|4|TSMC 2025 Annual Report|TSMC|capacity_expansion
2|5|TSMC 2025 Annual Report|TSMC|capacity_expansion
3|6|TSMC 2025 Annual Report|TSMC|capacity_expansion
4|7|TSMC 2025 Annual Report|TSMC|capex_increase
```

## 本週新增或修改的檔案

- `backend/requirements.txt`
- `backend/app/core/database.py`
- `backend/app/models/source_document.py`
- `backend/app/models/extracted_signal.py`
- `backend/app/models/__init__.py`
- `backend/scripts/create_tables.py`
- `backend/scripts/insert_one_source_document.py`
- `backend/scripts/persist_one_signal.py`

## 怎麼測試

建立 SQLite tables：

```bash
.venv/bin/python -m backend.scripts.create_tables
```

只測 SourceDocument insert：

```bash
.venv/bin/python -m backend.scripts.insert_one_source_document
```

用 mock provider 跑完整 persistence flow：

```bash
LLM_PROVIDER=mock .venv/bin/python -m backend.scripts.persist_one_signal
```

用 Claude provider 跑完整 persistence flow：

```bash
LLM_PROVIDER=claude .venv/bin/python -m backend.scripts.persist_one_signal
```

查詢 `ExtractedSignal -> SourceDocument` 關聯：

```bash
sqlite3 ai_supply_chain_radar.db "
SELECT
  extracted_signals.id,
  extracted_signals.source_document_id,
  source_documents.title,
  extracted_signals.company,
  extracted_signals.signal_type
FROM extracted_signals
JOIN source_documents
  ON extracted_signals.source_document_id = source_documents.id;
"
```

## 建議使用者手打的部分

- `SourceDocument` model 的核心欄位
- `ExtractedSignal` model 的核心欄位
- `source_document_id` foreign key
- `relationship()` 的兩端命名

## 可以交給 AI 代做的部分

- database engine / session boilerplate
- script argument parsing
- table creation helper
- docs 更新
- 後續 Alembic boilerplate
