# Week 8 學習筆記：Frontend Integration + Portfolio Packaging

## 本週目標

Week 2–7 已完成 backend vertical slices：

```text
real source documents
-> structured signal extraction
-> PostgreSQL persistence
-> SQL supply-chain graph
-> pgvector retrieval
-> graph-guided RAG with citations and trace
-> versioned extraction evaluation
-> per-assumption thesis evidence mapping
-> missing-evidence report
```

Week 8 不再擴張 AI 核心，而是把既有能力組成可以操作、驗證與展示的產品：

```text
stable backend services
-> thin FastAPI endpoints
-> typed frontend API client
-> Next.js product pages
-> evidence-first dashboard
-> WeeklyReport
-> architecture and demo documentation
```

完成後，使用者與面試官應能看懂：

```text
資料從哪裡來
AI 抽出了什麼
graph 如何擴展研究範圍
回答使用哪些 citations
模型品質如何被 evaluation
每個 thesis assumption 有哪些 evidence 或 gaps
系統刻意不做哪些投資判斷
```

## 起始 Checkpoint

以下狀態視為固定 baseline：

```text
5 manually labeled golden cases
PromptVersion v1
Evaluation Runs 7 and 8 exact-match baseline
1 sample InvestmentThesis
4 hand-written ThesisAssumption rows
1 persisted supporting ThesisImpact
read-time missing-evidence report
Claude Sonnet 5 provider smoke path verified
```

Evaluation baseline 已完成並暫停。Week 8 UI 只讀取既有 results，不重新做：

```text
CompanyAlias / node resolution
Prompt v2
renewed model comparison
20-case dataset expansion
```

原始任務書的 20 cases 是 portfolio target；目前產品必須誠實顯示實際的 5
cases，不得為了畫面好看而捏造資料。

### Product-MVP Naming Boundary

完成 Week 8 代表：

```text
closed-corpus engineering MVP
portfolio integration demo
```

它仍不代表已完成 real-world product validation。目前 corpus 是預先人工選定，
persisted `ThesisImpact` 是 Mock fixture，real-provider smoke 也只 mapping 一筆
預選 signal。

在 Post-Week 8 完成至少一個包含 external primary-source acquisition、
counterevidence、source snapshot、run provenance 與 human review 的 bounded
case 前，不應把產品描述成已驗證的 real-world research MVP。

這個 naming boundary 不改變 Week 8 scope；它避免 UI 與 portfolio packaging
誇大目前產品成熟度。

## Week 8 邊界

### 本週要做

```text
thin FastAPI application and endpoints
source workspace
company and node pages
Ask page and Why This Answer panel
evaluation dashboard
thesis evidence view
main dashboard
WeeklyReport MVP
loading / empty / error states
README, architecture diagram, demo script, resume bullets
```

### 本週不做

```text
agentic Ask or web search
continuous ingestion
CompanyAlias / fuzzy entity resolution
Prompt v2 or renewed evaluation runs
prompt caching
BFS / multi-hop graph traversal
general Claim-Evidence graph
numeric thesis score
AI-generated overall thesis verdict
buy / sell / target price
auth, payment, production crawler
```

以上構想只保留在 `docs/future-iterations.md`。

## 核心產品規則

### 1. Frontend 只呈現 evidence

可以顯示：

```text
support / weaken / neutral / unclear
confidence
missing evidence
missing information
source citations
```

不能顯示：

```text
thesis is true / false
investment score
buy / sell
recommended position
target price
```

### 2. Thesis status 不是 AI verdict

依 SSOT，`InvestmentThesis.status` 只有：

```text
draft
confirmed
archived
```

它是 workflow state。Per-assumption evidence state 必須由 `ThesisImpact` rows
在 read time 推導，不能新增或回寫 `ThesisAssumption.status`。

### 3. Real LLM 必須由使用者明確觸發

Page load、route change、dashboard refresh 不得自動呼叫付費 LLM。開發與 demo
預設使用 stored results、read-only endpoints 或 mock provider。

### 4. Source traceability 不能被 UI 隱藏

重要 output 應能回到：

```text
SourceDocument
DocumentChunk
evidence_text
source title / URL
```

產品價值不是漂亮摘要，而是可追溯 evidence。

## 建議實作順序

每次只做一個 endpoint 或一個 UI page。

### Step 0 — Freeze Demo Scope

固定一條真實 demo path：

```text
TSMC source
-> advanced-packaging ExtractedSignal
-> TSMC / CoWoS graph context
-> graph-guided Ask with citations
-> extraction evaluation baseline
-> thesis assumption evidence and gaps
```

先確認每個畫面讀取哪些 tables/services，以及哪些 action 會呼叫 LLM。

### Step 1 — Thin FastAPI Boundary

目前 repo 有 services、schemas、models 與 scripts，但沒有正式 FastAPI app/routes。

建議最小結構：

```text
backend/app/main.py
backend/app/api/
backend/app/api/routes/
```

先做 `GET /health`，再依 UI 需要逐步加入：

```text
sources
companies
nodes
ask
evaluation
theses
reports
```

Route 只負責 request validation、DB session、service/query 呼叫與 HTTP response。
不能把 SQL、LLM prompt、graph 或 evaluation logic 重寫進 route。

### Step 2 — Define Read Models

SSOT 定義 persistence schema；page-oriented read model 可以組合既有資料：

```text
source + extracted signals
company + exposures + recent signals
node + relations + related companies
evaluation run + metrics + failures
thesis + assumptions + impacts + derived evidence state
```

這些是 API response composition，不是新增 database columns。若需要 persistence
欄位，必須先回到 SSOT。

Backend 維持 snake_case。若 frontend 使用 camelCase，轉換集中在 API client。

### Step 3 — Source Workspace

最小畫面：

```text
source list
manual add-source form
source detail and text preview
linked ExtractedSignal table
evidence_text and source link
```

第一版只支援 manual metadata、pasted text、URL + selected excerpt，不做 crawler。
Extraction 必須由使用者按下明確 action，不能在 page load 自動執行。

核心觀念：

```text
SourceDocument = source-of-truth
ExtractedSignal = AI-derived output
one source can produce many signals
every signal keeps source_document_id trace
```

### Step 4 — Company and Node Pages

Company page：

```text
metadata
CompanyNodeExposure
related nodes
recent signals
source evidence
```

Node page：

```text
metadata
incoming / outgoing relations
related companies
recent signals and sources
```

UI 必須清楚呈現 `from_node -> relation_type -> to_node`，不得推論 graph 中不存在
的關係。CompanyAlias 與 source-backed multi-hop path 仍延後。

### Step 5 — Ask Page + Why This Answer

Ask page 接 Week 6 `AskResponse`：

```text
question
answer
citations
confidence
missing_information
graph_context_used
retrieved_chunks
why_this_answer
```

Answer card 顯示 answer、confidence、citations、missing information。

Why This Answer 顯示：

```text
detected entity
graph relationships used
retrieved source titles
chunk IDs and previews
```

這是 system trace，不是 chain-of-thought。Citation URL 為空時，仍應透過
`source_document_id` 連回本地 source detail。

### Step 6 — Evaluation Dashboard

Dashboard 只讀既有：

```text
EvaluationRun
-> EvaluationResult
-> EvaluationCase expected fields
```

至少顯示：

```text
run / prompt / model metadata
total / passed / partial / failed
field-level metrics
expected vs actual
false positives and failure notes
```

必須標註 Runs 7/8 是包含 exact entity/node mapping 限制的 5-case end-to-end
baseline，不能把分數宣稱為純 LLM 品質或統計結論。

### Step 7 — Thesis Evidence View

Thesis page 顯示：

```text
title / description / raw_narrative
workflow status
assumptions and importance
per-assumption evidence state
ThesisImpact rows
missing-evidence rows
linked signals and sources
```

每個 impact 顯示：

```text
impact
impact_weight
graph_distance
reason
confidence_level
```

Evidence state 必須涵蓋：

```text
missing_evidence
supported_by_current_evidence
challenged_by_current_evidence
mixed_evidence
inconclusive_evidence
```

頁面必須明示：只呈現 per-assumption evidence and gaps，不產生 overall verdict。

### Step 8 — Main Dashboard

建議 section：

```text
latest sources and signals
tracked theses by workflow status
per-assumption evidence gaps
latest evaluation run
capacity_constraint signals
latest weekly report
```

可使用 row counts、enum counts、timestamps 與 pass/partial/fail counts。不可建立
AI investment score、thesis success percentage、predicted return。

### Step 9 — WeeklyReport MVP

依 SSOT，`WeeklyReport` 是 P2 table，只有：

```text
id
title
start_date
end_date
summary
content
created_at
updated_at
```

不可自行增加 verdict、score、recommendation、target_price、supported 或
contradicted。

第一版先用 deterministic template 組合：

```text
date range
new sources
high-salience signals
capacity constraints
per-assumption support / weaken evidence
missing evidence
source list
```

若使用 LLM 生成 prose，必須同時使用：

```text
weekly_report PromptVersion
provider abstraction
SSOT PipelineRun
source citations
run status / model / usage / error tracking
explicit user action
```

追蹤欄位不能塞進 `WeeklyReport`。若無法完成 `PipelineRun`，保留 deterministic
report，不藏一次無法追蹤的 LLM call。

### Step 10 — Portfolio Packaging

完成 UI 後再整理：

```text
README.md
docs/architecture.md
docs/demo-script.md
resume bullets
screenshots
3–5 minute demo
```

Architecture diagram 至少呈現：

```text
Next.js -> FastAPI -> services
provider abstraction
PostgreSQL / pgvector
SourceDocument / ExtractedSignal
SQL graph
Ask citations and trace
EvaluationRun / EvaluationResult
ThesisImpact evidence layer
```

README 與 resume 只能寫 repo 或 demo 能證明的內容，並區分 implemented、mock
tested、user-run real-provider smoke、known limitations 與 deferred work。

## 我需要理解的概念

### 1. API boundary

```text
HTTP request
-> Pydantic validation
-> service/query
-> Pydantic response
-> HTTP response
```

FastAPI route 是 transport boundary，不是 business logic layer。

### 2. Persistence model vs read model

SQLAlchemy model 描述資料如何儲存；read model 描述某個 page 如何組合既有
資料。Read model 不等於新增 database fields。

### 3. Server state vs UI state

Server state 是 sources、signals、graph、evaluation、theses、reports。UI state
是 selected tab、expanded panel、form input、filter 與 loading state。

### 4. Evidence-first information design

重要結論旁邊應能找到 evidence、confidence、source、missing information 與
system trace。這是本產品與一般聊天介面的差異。

### 5. Failure states

每頁都要設計 loading、empty、backend error、validation error 與 partial data。
AI app 不能只設計 success state。

### 6. Evaluation visualization

不能只顯示大 accuracy number；必須能從 aggregate metric 看到 expected vs
actual failure case。

### 7. Explainability without chain-of-thought

可以展示 detected entity、graph relationships、retrieved chunks、citations、
model/prompt version；不能展示或要求 hidden reasoning。

### 8. Demo storytelling

```text
problem
-> source
-> signal
-> graph context
-> cited answer
-> evaluation
-> thesis evidence gaps
-> architecture / tradeoffs
```

## 建議 3–5 分鐘 Demo Flow

```text
0:00–0:30  problem and product boundary
0:30–1:00  Source Workspace and signals
1:00–1:30  Company / Node SQL graph
1:30–2:30  Ask, citations, missing information, trace
2:30–3:15  Runs 7/8 and 5-case limitations
3:15–4:00  Per-assumption evidence and gaps
4:00–5:00  Architecture, tradeoffs, deferred work
```

## AI 可以代做的部分

```text
Next.js / Tailwind / shadcn scaffold
basic page and reusable component boilerplate
FastAPI route boilerplate
Pydantic response boilerplate
API client wiring
loading / empty / error components
responsive styling
README formatting
architecture and demo-script drafts
resume bullet wording
```

## 我不能跳過的部分

```text
能說明每個 page 對應哪個 service / table
能區分 persistence model 與 read model
能說明 Why This Answer 不是 chain-of-thought
能解釋 evaluation dashboard 的分母與限制
能解釋 missing evidence 不等於 weaken
能解釋 workflow status 不等於 AI verdict
能指出哪些 actions 會產生 LLM 費用
能在 3–5 分鐘內講完問題、架構與 tradeoffs
```

## 測試策略

Backend：

```text
response-schema validation
404 / validation error behavior
read endpoints do not mutate data
Ask automated tests use mock provider
thesis endpoint preserves derived evidence states
evaluation endpoint returns stored metrics
page-load endpoints never call a real LLM
```

Frontend：

```text
TypeScript typecheck / lint / production build
loading / empty / error states
source-to-signal navigation
citation-to-source navigation
evaluation drill-down
thesis missing-evidence rendering
responsive layout
```

Demo smoke：

```text
PostgreSQL + Alembic head
FastAPI and Next.js start successfully
all demo routes open
complete TSMC story works
no unexpected real LLM call
all citations/source links resolve
```

## 建議的小步驟順序

```text
1. FastAPI health endpoint
2. source list endpoint and page
3. source detail endpoint and signal table
4. manual source-create endpoint and form
5. explicit extraction action
6. company detail endpoint and page
7. node detail endpoint and page
8. Ask endpoint and answer card
9. Why This Answer panel
10. evaluation endpoint and dashboard
11. thesis evidence endpoint and page
12. dashboard summary endpoint and page
13. deterministic WeeklyReport and page
14. loading / empty / error / responsive polish
15. architecture doc and demo script
16. README and resume bullets
```

每完成一個 endpoint 先以 backend test 或 curl 驗證；每完成一個 page 先驗證 API
contract 與 empty/error state，再進下一頁。

## 預計新增或修改的檔案

實際檔案依小步驟決定，不一次建立全部：

```text
backend/app/main.py
backend/app/api/
backend/app/api/routes/
backend/app/schemas/              # page-oriented responses
backend/app/services/             # missing query composition only
backend/app/models/weekly_report.py
backend/alembic/versions/         # if WeeklyReport is persisted

frontend/
  app/
  components/
  lib/api.ts
  lib/types.ts

docs/architecture.md
docs/demo-script.md
docs/learning/week-08.md
README.md
```

API read models 可以新增 Pydantic response classes，但 UI convenience fields 不能
誤加成 SSOT database columns。

## 完成標準

### Product

```text
可以手動新增 real SourceDocument
可以查看 source 與 linked ExtractedSignal
可以查看 company exposure 與 node relations
可以看到 cited AskResponse 與 system trace
可以查看 stored evaluation metrics 與 failures
可以查看 per-assumption evidence 與 missing gaps
可以查看 deterministic WeeklyReport
沒有 overall thesis verdict
沒有自動或隱藏的付費 LLM 呼叫
```

### Engineering

```text
FastAPI routes delegate to services
request / response 經 Pydantic
frontend 使用 typed API contract
PostgreSQL remains SSOT
pgvector remains the only vector store
backend checks pass
frontend typecheck / lint / build pass
```

### Portfolio

```text
README accurately distinguishes implemented and deferred work
architecture diagram matches real code
demo can be completed in 3–5 minutes
resume bullets can be proven
known limitations are visible
current 5-case evaluation is not overstated
```

## Week 8 的核心價值

```text
Week 8 不是用 UI 包裝一個 generic chatbot。

它把 source traceability、structured extraction、SQL graph、
graph-guided RAG、evaluation 與 per-assumption evidence tracking
組成一個可以操作、驗證與清楚解釋的 AI product。
```
