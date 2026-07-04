# Week 5 學習筆記：Chunking + Embedding + pgvector

## 本週目標

在 Week 4 已經完成：

```text
multi-file case folder
-> SourceDocument
-> ExtractionRun
-> grounded / deduped ExtractedSignal
-> exact graph mapping
```

Week 5 要開始為 RAG 做 retrieval infrastructure：

```text
SourceDocument.raw_text
-> split into DocumentChunk rows
-> generate embedding for each chunk
-> store embedding
-> given a query, return relevant chunks with source metadata
```

本週先做 retrieval 基礎設施，不做 graph-guided RAG answer，不做 citation answer
generation，不做 frontend。

## Week 5 schema 取捨紀錄

權威 data model 的 `DocumentChunk.embedding` 是 `vector`，正式方向是
PostgreSQL + pgvector。

目前 learning codebase 仍使用 SQLite。Week 5 可以先分兩段：

```text
Phase A:
DocumentChunk + chunking + mock embedding + local similarity search

Phase B:
PostgreSQL / pgvector setup
```

如果本地環境切 PostgreSQL 成本太高，先完成 Phase A 仍然有學習價值；但文件和
code 要清楚標記 SQLite embedding 儲存只是 learning-path 取捨，不是正式 MVP
終態。正式 MVP 仍應回到 PostgreSQL + pgvector。

## 今天要做什麼

1. 理解為什麼 RAG 需要 chunks，而不是直接把整份 `SourceDocument` 丟進 retrieval。
2. 建立或補齊 `DocumentChunk` model：
   - `source_document_id`
   - `content`
   - `chunk_index`
   - `embedding`
   - `metadata`
   - `created_at`
3. 實作最小 chunking function：
   - 先用 character-based chunking
   - 支援 overlap
   - 保留 chunk order
4. 寫 chunking script：
   - 讀 DB 裡的 `SourceDocument`
   - 產生 `DocumentChunk`
   - 避免同一 source 重複 chunk
5. 設計 embedding provider abstraction：
   - `EmbeddingProvider`
   - `MockEmbeddingProvider`
   - 之後可接 OpenAI-compatible / local embedding model
6. 先用 mock embedding 跑通 pipeline。
7. 如果環境允許，再接 PostgreSQL + pgvector：
   - 啟用 vector column
   - 存 embedding
   - 做 top-k similarity search
8. 寫 basic retrieval function / script：
   - query -> query embedding
   - compare chunks
   - return top-k chunks with source metadata

## 我需要理解的概念

### 1. 為什麼需要 DocumentChunk

`SourceDocument` 是完整來源文件。

但 RAG retrieval 通常不直接拿整份文件比相似度，因為一份文件可能很長，而且不同段落
講不同事情。

Week 5 要把：

```text
one SourceDocument
```

切成：

```text
many DocumentChunk
```

這樣 query 才能找到真正相關的段落，而不是只知道「這份文件大概相關」。

### 2. Chunking 是什麼

chunking 是把長文本切成較小片段。

最小 MVP 可以用 character-based chunking：

```text
chunk_size = 800
overlap = 100
```

overlap 的作用是避免重要句子剛好被切斷。

本週先不做 semantic chunking，因為那會引入太多額外複雜度。

### 3. Embedding 是什麼

embedding 是把文字轉成一串數字向量。

純 Python script 對比：

```python
text = "TSMC expands CoWoS capacity"
embedding = embedding_provider.embed_text(text)
```

向量不是給人看的，是給 similarity search 用的。

意思相近的文字，embedding 距離通常比較近。

### 4. pgvector 是什麼

pgvector 是 PostgreSQL 的 vector extension。

它讓我們可以在 PostgreSQL 裡存：

```text
DocumentChunk.embedding
```

並查：

```text
最接近 query embedding 的 top-k chunks
```

和純 Python list search 對比：

```text
純 Python:
load all embeddings -> loop compare -> sort

pgvector:
database stores vectors -> SQL does similarity search
```

正式 MVP 應該用 PostgreSQL + pgvector，不另開 Pinecone / Weaviate。

### 5. 為什麼要有 EmbeddingProvider abstraction

Week 4 已經保持 LLM provider abstraction。

Week 5 embedding 也要一樣：

```text
MockEmbeddingProvider
OpenAICompatibleEmbeddingProvider
future local model provider
```

不要在 retrieval code 裡到處硬呼叫某個 embedding API。

## AI 可以代做的部分

- `DocumentChunk` SQLAlchemy boilerplate
- chunking script 的檔案 / DB wiring
- mock embedding provider boilerplate
- pgvector setup 指令整理
- top-k retrieval script boilerplate
- print / log formatting
- README / docs 格式整理

## 我不能跳過的部分

- 能解釋為什麼 retrieval 要 chunks，不是整份文件。
- 能解釋 chunk size / overlap 的取捨。
- 能看懂 chunking function 如何避免無限 loop / 空 chunk。
- 能解釋 embedding 是文字的語意向量，不是 LLM summary。
- 能解釋 mock embedding 只能測 plumbing，不能代表真實 retrieval quality。
- 能解釋 pgvector 和純 SQL / Python list search 的差異。
- 能解釋為什麼 `DocumentChunk.source_document_id` 是 citation traceability 的關鍵。
- 能解釋 retrieval 回傳 chunk 時必須帶 source metadata，否則 Week 6 citation 無法做。

## 補知識方向

只需要先補這些最小知識：

- Text chunking：chunk size、overlap、chunk_index
- Embedding：文字轉向量
- Similarity search：top-k nearest chunks
- pgvector：PostgreSQL 裡的 vector column 和 similarity operator
- Metadata filtering：用 source / company / node metadata 限制 retrieval 範圍

## 完成標準

執行 Week 5 retrieval script 後，可以完成：

```text
SourceDocument rows
-> DocumentChunk rows
-> embedding generated for each chunk
-> query embedding generated
-> top-k relevant chunks returned
-> each chunk includes source_document_id and source title
```

並且能用自己的話解釋：

```text
Week 5 的價值不是生成答案，
而是建立 Week 6 graph-guided RAG 需要的 retrieval layer。
```

## 本週預計新增或修改的檔案

- `backend/app/models/document_chunk.py`
- `backend/app/models/__init__.py`
- `backend/app/rag/chunking.py`
- `backend/app/rag/embeddings.py`
- `backend/app/rag/retrieval.py`
- `backend/scripts/chunk_source_documents.py`
- `backend/scripts/search_document_chunks.py`
- `docs/ai-pipeline.md`
- `docs/rag-design.md`
- `README.md`

如果 repo 還沒有 `backend/app/rag/`，本週可以新增這個資料夾。

## 建議使用者手打的部分

- chunking function 的核心 loop
- chunk size / overlap 的參數判斷
- mock embedding 的 deterministic design
- similarity score 計算的核心邏輯
- top-k retrieval 排序邏輯

## 可以交給 AI 代做的部分

- `DocumentChunk` model boilerplate
- script argparse / DB session boilerplate
- provider class boilerplate
- import / `__init__.py` 整理
- pgvector setup 文件整理
- README 指令更新

## 本週刻意不做

```text
frontend
graph-guided RAG answer generation
LLM citation answer prompt
thesis validation
evaluation dashboard
semantic chunking
reranking model
hybrid BM25 + vector search
multi-hop graph expansion
Pinecone / Weaviate / Neo4j
```

Week 5 只建立 retrieval 基礎。Week 6 才把 graph context、retrieved chunks、citation
answer 組成完整 graph-guided RAG。
