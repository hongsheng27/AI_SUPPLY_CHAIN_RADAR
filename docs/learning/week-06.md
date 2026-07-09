# Week 6 學習筆記：Graph-guided RAG with Citations

## 本週目標

在 Week 5 已經完成：

```text
SourceDocument.raw_text
-> DocumentChunk rows
-> Voyage document embeddings
-> PostgreSQL document_chunks.embedding vector(1024)
-> pgvector HNSW cosine index
-> query embedding
-> pgvector top-k chunk retrieval with source metadata
```

Week 6 要把 retrieval layer 升級成真正的 graph-guided RAG backend：

```text
user question
-> detect company / entity
-> expand supply-chain graph context
-> retrieve graph-related chunks
-> build cited RAG context
-> generate answer with citations
-> return confidence, missing information, and why-this-answer trace
```

本週只做 backend Ask logic 和 response shape，不做 frontend。Ask page / answer card UI
集中到 Week 8。

## Week 6 邊界

本週的產品邊界仍然是 source-grounded research assistant。

必須遵守：

```text
不產出 buy / sell / target price
不產出整體 thesis verdict
不編造 citations
回答必須能追溯到 SourceDocument / DocumentChunk
缺證據時要說 missing information，不要硬答
```

Week 6 可以回答供應鏈研究問題，例如：

```text
What evidence suggests TSMC is expanding advanced packaging capacity?
What does Yang Po's PCB equipment order visibility imply for PCB capex?
How is Gold Circuit connected to AI server demand through the supply chain?
```

但不回答：

```text
Should I buy TSMC?
Is this thesis definitely true?
What is the target price?
```

## Week 6 前置整理

在正式進 Ask logic 前，建議先做一個小 hardening step：

```text
Alembic baseline migration
```

目的不是新增功能，而是把 Week 5 已經手動建立的 Postgres schema 固化：

```text
CREATE EXTENSION vector
document_chunks.embedding vector(1024)
document_chunks_embedding_hnsw_idx
```

如果 Alembic 當天阻力太大，可以先記錄 TODO，不阻塞 Week 6 主線。但最終履歷級專案應該補上 migration。

## 今天要做什麼

1. 確認 Week 5 retrieval baseline：
   - PostgreSQL / pgvector container 正常
   - `DocumentChunk.embedding` 是 `vector(1024)`
   - `search_document_chunks.py --backend pgvector` 可以回傳 top-k chunks
2. 定義 Ask response schema：
   - answer
   - citations
   - confidence
   - missing_information
   - graph_context_used
   - retrieved_chunks
   - why_this_answer trace
3. 實作最小 company detection：
   - 先用 exact match
   - match `Company.name` / `Company.name_en` / `Company.ticker`
   - 不做 fuzzy matching / LLM entity detection
4. 實作 graph context expansion：
   - company -> exposed nodes
   - exposed nodes -> upstream nodes
   - exposed nodes -> downstream nodes
   - exposed nodes -> peer companies
5. 建立 RAG context builder：
   - user question
   - detected company
   - graph context
   - retrieved chunks
   - source metadata
6. 寫 answer prompt：
   - 只根據 provided context 回答
   - 引用 citation ids
   - 明確列 missing information
   - 不做 thesis-level verdict
7. 實作 backend Ask service / script：
   - input: question
   - output: structured response
   - 先用 script 跑通，再考慮 FastAPI endpoint
8. 加 Why This Answer trace：
   - detected entity
   - graph nodes used
   - retrieved sources
   - chunks used
   - signals used if available

## 我需要理解的概念

### 1. Graph-guided RAG 是什麼

普通 RAG 通常只做：

```text
query -> vector search -> chunks -> answer
```

Graph-guided RAG 多一層：

```text
query
-> detect company
-> use supply-chain graph to find related nodes / peers / upstream / downstream context
-> retrieve documents using both query and graph context
-> answer with citations
```

對這個專案來說，這是核心差異化。

例如問：

```text
Gold Circuit 的 AI server PCB demand 有什麼證據？
```

系統不應該只找包含 `Gold Circuit` 的文件，也應該透過 graph 擴展到：

```text
Gold Circuit
-> PCB / CCL
-> AI Server ODM
-> CSP Capex
-> AI Chip Demand
```

### 2. RAG context construction 是什麼

Week 5 只回傳 chunks。

Week 6 要把 chunks 組成 LLM 可用的 context：

```text
[Source 1]
title: ...
source_document_id: ...
chunk_id: ...
content: ...

[Source 2]
...
```

LLM 只能根據這些 context 回答。這是 citation grounding 的基礎。

### 3. Citation grounding 是什麼

回答不能只說：

```text
TSMC is expanding CoWoS.
```

必須能追溯到：

```text
SourceDocument id
DocumentChunk id
source title / URL
content excerpt
```

如果 context 沒有證據，就要說缺證據。

### 4. Why This Answer trace 是什麼

這不是 chain-of-thought。

它是系統 trace：

```text
Detected entity:
- TSMC

Graph context used:
- TSMC -> Advanced Node
- TSMC -> CoWoS / Advanced Packaging

Retrieved chunks:
- chunk_id=6, source=tsmc_cowos_sample.txt
- chunk_id=5, source=tsmc_advanced_packaging_2025_excerpt.txt

Missing information:
- No source in current dataset quantifies exact CoWoS capacity increase.
```

這讓面試官看到系統不是黑盒。

### 5. Uncertainty handling 是什麼

RAG 不應該假裝知道所有答案。

如果 retrieved chunks 不足，回答要明確說：

```text
The current sources support X.
The current sources do not provide enough evidence for Y.
```

這比硬生成完整結論更可靠。

## AI 可以代做的部分

- Ask response Pydantic schema boilerplate
- graph context query helper boilerplate
- script argparse / DB session wiring
- FastAPI route wiring
- prompt template boilerplate
- response formatting
- docs / README 更新

## 我不能跳過的部分

- 能解釋為什麼 graph-guided RAG 比普通 vector search 更有價值。
- 能解釋 graph expansion 用了哪些 graph tables。
- 能解釋 retrieved chunk 如何變成 citation。
- 能解釋 Why This Answer trace 不是 chain-of-thought。
- 能解釋 missing information 為什麼比硬答更可靠。
- 能看懂 RAG context builder 如何限制 LLM 只能使用 provided sources。
- 能確認 AI 沒有產出整體 investment thesis verdict。

## 補知識方向

只需要先補這些最小知識：

- Entity detection：exact match baseline
- Graph expansion：one-hop upstream / downstream / peer lookup
- RAG context building：把 retrieved chunks 組成 prompt context
- Citation grounding：答案引用 chunk/source metadata
- Refusal / uncertainty：資料不足時如何回答
- Trace design：系統 trace vs chain-of-thought

## 完成標準

執行 Week 6 Ask script 或 backend endpoint 後，可以完成：

```text
question
-> detected company/entity
-> graph context expansion
-> pgvector retrieval over related context
-> answer with citations
-> confidence / missing information
-> why-this-answer trace
```

並且能用自己的話解釋：

```text
Week 6 的價值不是單純讓 LLM 回答問題，
而是讓答案由 supply-chain graph 擴展檢索範圍，
並且每個關鍵說法都能追溯到 SourceDocument / DocumentChunk。
```

## 本週預計新增或修改的檔案

- `backend/app/schemas/ask.py`
- `backend/app/services/ask_service.py`
- `backend/app/rag/context_builder.py`
- `backend/app/ai/prompts/answer_with_citations.py`
- `backend/scripts/ask_question.py`
- `backend/app/api/routes/ask.py`（可選，script 跑通後再做）
- `backend/app/main.py`（如果新增 FastAPI route）
- `docs/rag-design.md`
- `docs/architecture.md`
- `README.md`

如果 repo 還沒有 `backend/app/api/`，本週可以先用 script 完成 backend logic，再把 API route 留到第二小步。

## 建議使用者手打的部分

- Ask response schema 的欄位設計檢查
- graph expansion 的核心查詢理解
- RAG context builder 的核心邏輯
- answer prompt 的約束條款
- missing information 判斷規則
- Why This Answer trace 的資料結構

## 可以交給 AI 代做的部分

- Pydantic schema boilerplate
- script argparse / DB session boilerplate
- FastAPI route boilerplate
- prompt string 格式整理
- response pretty-print
- README / docs 格式整理

## 本週刻意不做

```text
frontend Ask page
answer card UI
evaluation dashboard
thesis validation persistence
InvestmentThesis / ThesisAssumption / ThesisImpact
reranking model
hybrid BM25 + vector search
multi-hop graph algorithm beyond simple one-hop expansion
full crawler
buy / sell / target price output
AI-generated overall thesis verdict
```

Week 6 只建立 graph-guided RAG backend。Week 7 才做 evaluation + thesis validation，Week 8 才集中處理 frontend。
