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

### 2026-07-27 Integration Checkpoint

以下非 AI 核心 integration 已完成：

```text
FastAPI health / capabilities / sources / companies / nodes / ask /
evaluation / theses / dashboard / reports routes
typed Next.js API clients and Server Actions
Source manual add, explicit extraction, and idempotent search indexing
Company and directional node graph views
Ask answer / citations / missing information / Why This Answer UI
stored evaluation run and expected-vs-actual drill-down
per-assumption evidence and missing-evidence view
deterministic WeeklyReport model, migration, generator, and page
loading / empty / error / responsive states
architecture, demo script, resume bullets, README
```

仍保留給使用者逐步理解與說明的 AI 核心：

```text
extraction prompt and structured tool schema
evidence grounding and dedupe
graph-guided retrieval query construction
citation filtering and response composition
evaluation matching / metrics limitations
per-assumption impact mapping and evidence-state semantics
```

實際 provider 模式透過 read-only `GET /capabilities` 顯示。Ask、extraction 與
`Index for search` 按鈕明確顯示 configured provider；只有按鈕提交會觸發
action，page load 永不呼叫 provider。FastAPI provider routes 仍要求
confirmation header。

### 2026-07-28 Real-provider Acceptance Checkpoint

使用者手動貼入一篇產業週報後，已走完真實 provider 路徑：

```text
real Claude extraction
-> 8 raw signals
-> grounding / dedupe
-> 7 persisted ExtractedSignal rows
-> explicit Voyage document embedding, 1024 dimensions
-> pgvector query retrieval
-> Claude Ask with local citations
```

這次驗收另外確認：

```text
Source detail 顯示 not_indexed / partial / indexed 與 chunk counts
重複 indexing 只處理缺少 embedding 的 chunks
Signal card 顯示 Company / SupplyChainNode 名稱而不只 ID
Answer 使用安全 Markdown renderer，不執行 raw HTML
複合問題可回答 corpus 內的訂單能見度
今日股價與最新月營收因 corpus 不足而明確 abstain
系統沒有使用 web search
```

最初 `ANTHROPIC_MAX_TOKENS=1200` 的測試揭露 false-success 風險：Claude 因
`max_tokens` 截斷時，部分 tool input 仍可能被解析。修正後：

```text
default max tokens = 4096
success requires response.stop_reason == "tool_use"
max_tokens and every non-tool_use stop reason fail the ExtractionRun
failed run still persists input/output token usage and error detail
```

驗收時 backend test suite 為 29 passed；Week 8 changed-file Ruff、frontend
lint 與 production build 皆通過。全 backend Ruff 仍包含既有歷史檔案的 lint
debt，不列為本次 Week 8 regression。

### 2026-07-28 MVP Closure Record

八週 MVP 到此收尾。這個 checkpoint 代表功能、教學與 portfolio 文件完成，
不是 production launch approval。

關閉前保留以下環境與重現邊界：

```text
real-provider smoke 的產業週報、Source ID、Run ID 與 embeddings
只存在目前本機 PostgreSQL，不是 migration 或 seed fixture

API keys 只應保留在 ignored .env，不得寫入文件或 Git

重新建立資料庫後，必須手動加入 source、執行 extraction，
再按 Index for search，才能重現該次真實 Ask 路徑
```

Frontend 的最後一次 `npm audit --omit=dev` 回報 production dependency tree
仍有 3 個 high-severity transitive advisories。沒有執行 `npm audit fix --force`，
因為建議修復會造成破壞性的 Next.js 版本變更。正式部署前必須重新 audit 並以
相容的 dependency upgrade 處理。

八週後仍明確 deferred：

```text
authentication / authorization / production hardening
automated source acquisition and web search
counterevidence workflow and human review
CompanyAlias / fuzzy entity resolution
deterministic per-subquestion retrieval
exact-substring validation for model-written citation excerpts
source-backed bounded multi-hop traversal
overall thesis verdict, score, buy/sell, or target price
```

### Product-MVP Naming Boundary

完成 Week 8 代表：

```text
closed-corpus engineering MVP
portfolio integration demo
```

它仍不代表已完成 real-world product validation。目前大部分 corpus 是預先人工
選定，persisted `ThesisImpact` 是 Mock fixture。Real-provider smoke 已涵蓋一篇
手動加入的產業週報、真實 extraction / embedding / Ask 與部分問題 abstention，
但沒有驗證自動 primary-source acquisition 或 counterevidence workflow。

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
預設使用 stored results、read-only endpoints 或 mock provider。Embedding 也是
provider action：只有使用者按下 `Index for search` 才能建立缺少的 vectors。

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

Indexing 也是獨立 action：

```text
SourceDocument text
-> create missing DocumentChunk rows
-> embed only chunks without vectors
-> persist pgvector embedding
```

Source detail page load 只計算 index status，不呼叫 embedding provider。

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

目前 Ask 是 closed-corpus RAG：

```text
one question submission
-> one query embedding
-> one top-k retrieval set
-> one grounded LLM response
```

複合問題可以由 LLM 排版成多段回答，但尚未逐題拆分並各自 retrieval。Corpus
沒有的即時資訊要列入 missing information，不能自動上網或用模型記憶補答。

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
能指出 Ask / extraction 會產生 LLM 費用，indexing 會產生 embedding 費用
能解釋 stop_reason 為何是 structured extraction 的完成條件
能在 3–5 分鐘內講完問題、架構與 tradeoffs
```

## 測試策略

Backend：

```text
response-schema validation
404 / validation error behavior
read endpoints do not mutate data
Ask automated tests use mock provider
source indexing is explicit and idempotent
Claude max_tokens completion is rejected
failed ExtractionRun persists usage and error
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

仍需誠實揭露的 hardening：

```text
citation IDs 已限制為 retrieved records
model-written citation excerpt 尚未強制驗證為 chunk 的 exact substring
compound questions 尚未逐題 decomposition / retrieval
CompanyAlias / fuzzy entity resolution 尚未實作
Ask 不包含 web search
```

## 建議的小步驟順序

```text
1. FastAPI health endpoint
2. source list endpoint and page
3. source detail endpoint and signal table
4. manual source-create endpoint and form
5. explicit extraction action
6. explicit idempotent source-index action
7. company detail endpoint and page
8. node detail endpoint and page
9. Ask endpoint and answer card
10. Why This Answer panel
11. evaluation endpoint and dashboard
12. thesis evidence endpoint and page
13. dashboard summary endpoint and page
14. deterministic WeeklyReport and page
15. loading / empty / error / responsive polish
16. architecture doc and demo script
17. README and resume bullets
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
可以明確觸發並查看 source search-index status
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
