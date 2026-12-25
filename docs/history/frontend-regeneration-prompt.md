# AI Supply Chain Radar — UI Regeneration Master Prompt

## 用途

當需要重新設計或重建 AI Supply Chain Radar 前端時，把下方「可直接使用的 Prompt」
完整貼給新的 AI agent。

這份 Prompt 是根據以下內容整理而成：

- authoritative data model
- Week 8 learning task
- 現有 backend 能力
- evidence-first product boundary
- 本次 frontend information architecture 與 visual direction

它不是要求 AI 一次完成所有產品功能。AI 仍應先確認 scope，再逐一完成與驗證每個
vertical slice。

## 使用前可修改的選項

```text
REBUILD_MODE:
- foundation_only：只建立 design system、App Shell、navigation 與 route skeleton
- full_integration：建立視覺系統，並逐頁接上現有 FastAPI endpoints

OUTPUT_DIRECTORY:
- frontend
- frontend-redesign

VISUAL_VARIATION:
- evidence_workbench
- editorial_research
- technical_graph_console
```

若現有 `frontend/` 不應被覆蓋，請把 `OUTPUT_DIRECTORY` 設為
`frontend-redesign`。

---

## 可直接使用的 Prompt

```text
你正在為 AI Supply Chain Radar 重新設計與實作前端。

REBUILD_MODE = foundation_only
OUTPUT_DIRECTORY = frontend-redesign
VISUAL_VARIATION = evidence_workbench

請先閱讀專案文件與實際 code，不要一拿到需求就直接生成整個 UI。

請依序完整閱讀：

1. AI_SUPPLY_CHAIN_RADAR_DATA_MODEL_V0_3.md
   - 這是 schema 的最高權威。
   - 檔名雖然是 v0.3，內容 changelog 已是 v0.4。
   - 任何衝突以這份文件為準。

2. AI_SUPPLY_CHAIN_RADAR_PROJECT_PLAN .md
   - 注意檔名在副檔名前有一個空白。

3. README.md

4. docs/learning/week-08.md

接著檢查現有 backend models、schemas、services、scripts、routes，以及現有
frontend（如果存在）。

如果文件與 code 不一致，先列出差異。不要默默假設，也不要為了 UI 方便而修改
database schema。

如果 OUTPUT_DIRECTORY 已存在：

- 不得直接刪除或覆蓋。
- 先說明哪些檔案會被修改。
- 若使用者沒有明確授權覆蓋，改在新的 redesign directory 建立版本。

## Product definition

AI Supply Chain Radar 是 evidence-first、source-grounded 的 AI supply-chain
research workbench。

它將真實來源文件轉成 structured signals，透過 SQL supply-chain graph 擴展
研究 context，以 graph-guided RAG 產生具有 citations、missing information 和
system trace 的回答，並把 signals 映射到個別 thesis assumptions。

產品只停在 per-assumption evidence layer。

產品不得產生：

- AI-generated overall thesis verdict
- investment score
- thesis success percentage
- buy / sell recommendation
- target price
- predicted return
- personalized investment advice

可以呈現：

- support
- weaken
- neutral
- unclear
- confidence
- missing evidence
- missing information
- citations
- system trace

InvestmentThesis.status 只有：

- draft
- confirmed
- archived

它是 user workflow state，不是 AI verdict。

missing evidence 不等於 weaken。

## Data integrity rules

- PostgreSQL 是 structured data 的 single source of truth。
- pgvector 是唯一 vector store。
- UI 不得發明 database 不存在的 relationship、metric、source 或 result。
- 不得為了畫面好看捏造 20-case evaluation。
- 目前 evaluation baseline 如果仍只有 5 cases，必須誠實顯示 5 cases。
- 每個重要 AI output 必須能回到 SourceDocument。
- Citations 應保留 source_document_id 和 chunk_id。
- Citation URL 為空時，連到 local source detail。
- Read model 是多張既有資料表的 page-oriented composition，不是新增
  database columns。

## LLM cost and mutation boundary

Page load、route change、refresh、tab switch、filter、sort、展開 panel 和查看
detail 都不能自動呼叫 LLM。

只有具有明確生成意圖的使用者操作才能呼叫 provider，例如：

- Extract signals
- Ask
- Generate answer

按 Enter 送出明確的 Ask form 也算 explicit action。

所有 LLM calls 必須經過現有 provider abstraction。Frontend 或 FastAPI route
不得直接 hardcode Claude。

開發、automated test 和 page preview 預設使用 stored results、read-only
endpoints 或 mock provider。

WeeklyReport MVP 使用 deterministic Python template。除非同時完成
PromptVersion、PipelineRun、model/usage/status/error tracking 和 citations，
否則不得藏入無法追蹤的 LLM call。

## Information architecture

使用以下主要 navigation：

Overview
- Dashboard

Research
- Sources
- Companies
- Supply-chain Nodes
- Ask

Validation
- Evaluation
- Theses

Reporting
- Weekly Reports

建議 routes：

/
/sources
/sources/new
/sources/[sourceId]
/companies
/companies/[companyId]
/nodes
/nodes/[nodeId]
/ask
/evaluation
/evaluation/runs/[runId]
/theses
/theses/[thesisId]
/reports
/reports/[reportId]

不要因為 route 已存在就塞入假資料。尚未接 API 的 route 應顯示誠實且有用的
empty/foundation state。

## Visual direction

設計定位：

research terminal
+ evidence ledger
+ modern developer tool

名稱：

Evidence Workbench

整體風格：

- graphite navigation
- warm neutral content canvas
- dense but readable data tables
- restrained semantic colors
- source citation cards
- visible evidence and limitation labels
- monospace technical metadata
- subtle supply-chain connection or radar motifs
- professional portfolio presentation

避免：

- generic SaaS dashboard
- neon stock-trading interface
- crypto aesthetic
- excessive gradients
- decorative AI glow everywhere
- full-screen generic chatbot
- meaningless large metric cards
- red/green investment-score appearance

設計應具有清楚的視覺主張，但不能犧牲 readability、traceability 或產品誠實性。

## Semantic color system

顏色不能單獨承擔語意，必須同時顯示文字 label。

建議語意：

- support：emerald + “Support”
- weaken：rust/red + “Weaken”
- neutral：slate + “Neutral”
- unclear：violet/gray + “Unclear”
- missing evidence：amber + “Missing evidence”
- primary evidence：strong blue
- secondary evidence：lighter blue
- weak evidence：muted gray

draft / confirmed / archived 必須使用 workflow-specific styling，不能和
support / weaken 共用語意。

## App Shell requirements

建立一致的 App Shell：

Left sidebar：

- product identity
- grouped navigation
- active route
- closed-corpus portfolio MVP label
- 明示「No overall thesis verdict」

Top bar：

- current workspace
- backend/API connection state
- provider state
- “AI calls: explicit actions only” indicator

Main content：

- page header
- primary workspace
- supporting context/detail region
- limitation or source-trace information

Responsive behavior：

- desktop-first research workspace
- tablet collapses sidebar
- mobile uses accessible navigation drawer
- data tables transform into readable stacked cards when needed
- mobile 不得隱藏 critical source、evidence 或 limitation information

## Page requirements

### Dashboard

可以呈現：

- latest sources and signals
- theses grouped by draft / confirmed / archived
- assumptions with missing evidence
- latest stored evaluation run
- capacity_constraint signals
- latest weekly report

只能使用 real row counts、enum counts、timestamps 和 stored run counts。

不得顯示：

- investment score
- thesis success rate
- predicted return
- overall thesis verdict

### Source Workspace

資料：

- SourceDocument
- ExtractedSignal
- ExtractionRun

關係：

ExtractedSignal.source_document_id -> SourceDocument.id

頁面：

- source list
- manual add-source form
- source detail
- source text preview
- linked signal table
- evidence_text
- source link

SourceDocument 是 source of truth；ExtractedSignal 是 AI-derived output。
一份 source 可以有多個 signals。

Page load 只讀資料。只有明確的 Extract signals action 可以觸發 extraction。

### Company Page

資料：

- Company
- CompanyNodeExposure
- SupplyChainNode
- ExtractedSignal
- SourceDocument

只顯示 database 實際存在的 direct exposure。不得自行推論不存在的 exposure。

### Supply-chain Node Page

資料：

- SupplyChainNode
- SupplyChainNodeRelation
- CompanyNodeExposure
- Company
- ExtractedSignal
- SourceDocument

Graph direction 必須清楚顯示：

from_node -> relation_type -> to_node

不得暗示 database 沒有的 multi-hop path。

若 curated graph edge 目前沒有正式 source_document_id，必須標示為 curated seed，
不能假裝有正式 citation。

### Ask Page

接現有 AskResponse：

- question
- answer
- citations
- confidence
- missing_information
- graph_context_used
- retrieved_chunks
- why_this_answer

Pipeline：

question
-> exact-match company detection
-> graph expansion
-> query embedding
-> pgvector retrieval
-> cited context
-> provider structured answer
-> Pydantic validation

頁面開啟不能呼叫 embedding 或 LLM。
只有送出 Ask form 可以執行 providers。

必須顯示目前限制：

- first exact-match company only
- no CompanyAlias
- no fuzzy resolution
- no multi-company comparison
- no source-backed multi-hop BFS

### Why This Answer

這是 system trace，不是 chain-of-thought。

可以顯示：

- detected entity
- graph relationships used
- retrieved source titles
- source_document_id
- chunk_id
- chunk preview
- retrieval score
- citations
- model and prompt metadata（如果可追蹤）

不能顯示：

- hidden reasoning
- chain-of-thought
- model internal reasoning
- 系統實際沒有使用的 relationship 或 source

### Evaluation Dashboard

資料：

- EvaluationRun
- EvaluationResult
- EvaluationCase
- PromptVersion

至少顯示：

- run / prompt / model metadata
- total / passed / partial / failed
- field-level metrics
- expected vs actual
- false positives
- failure notes

Aggregate metrics 必須能 drill down 到 case-level expected vs actual。

必須標明目前 baseline 的實際 cases 數量與 exact entity/node mapping 限制。
不能把 end-to-end result 宣稱為純 LLM quality。

Week 8 預設只讀 stored results，不在 page load 或 dashboard 自動重跑 evaluation。

### Thesis Evidence View

資料：

- InvestmentThesis
- ThesisAssumption
- ThesisImpact
- ExtractedSignal
- SourceDocument

顯示：

- title / description / raw_narrative
- draft / confirmed / archived workflow state
- assumptions and importance
- ThesisImpact rows
- linked signals and sources
- read-time derived evidence state

Evidence-state derivation：

- no impacts -> missing_evidence
- support only -> supported_by_current_evidence
- weaken without support -> challenged_by_current_evidence
- support + weaken -> mixed_evidence
- neutral / unclear only -> inconclusive_evidence

Derived state 不得寫入 ThesisAssumption.status。

頁面必須明示：

“This view presents per-assumption evidence and gaps.
It does not generate an overall thesis verdict.”

### Weekly Reports

WeeklyReport persistence 欄位只能是：

- id
- title
- start_date
- end_date
- summary
- content
- created_at
- updated_at

第一版使用 deterministic template 組合：

- date range
- new sources
- high-salience signals
- capacity constraints
- per-assumption support / weaken evidence
- missing evidence
- source list

不得自行增加 verdict、score、recommendation、target_price、supported 或
contradicted 欄位。

## Shared component system

建立可重用元件，但不要過度抽象：

- PageHeader
- StatCard
- DataTable
- StatusBadge
- EvidenceBadge
- ConfidenceBadge
- SourceCitation
- SourceLink
- SignalCard
- GraphRelationRow
- TracePanel
- EmptyState
- ErrorState
- LoadingSkeleton
- ExplicitAIActionButton

ExplicitAIActionButton 應和普通 navigation/filter button 有視覺差異，並清楚標示
它會使用 selected AI provider。

## Technical requirements

使用：

- Next.js App Router
- React
- TypeScript strict mode
- Tailwind CSS
- npm

優先維持：

- app/ directory，不使用 src/
- import alias @/*
- Server Components by default
- Client Components only for state、event handlers、browser APIs 或 hooks
- typed API contracts
- snake_case backend responses；若要轉 camelCase，集中在 API client

如果 Next.js 版本自動產生 AGENTS.md 或內建版本文件：

- 先完整讀取相關 instructions。
- 依安裝版本的 node_modules/next/dist/docs 實作。
- 不要只依賴舊版 Next.js 記憶。

不要未經說明加入：

- Redux 或其他 global state framework
- charting framework
- second API server
- authentication
- payment
- crawler
- Pinecone
- Neo4j
- LangChain
- LangGraph

## Server state vs UI state

Server state：

- sources
- signals
- graph
- evaluation
- theses
- reports

UI state：

- selected tab
- expanded panel
- form input
- filters
- mobile navigation
- loading state

不要把 server state 複製成大量不必要的 client global state。

## Failure states

每個 connected page 都要處理：

- loading
- empty data
- backend unavailable
- validation error
- partial data
- not found

不能只設計 success state。

尚未 connected 的 route 應顯示 honest foundation state，說明：

- 預計讀取哪些 models/services
- API contract 尚未完成
- 下一個 vertical slice 是什麼
- 哪些 action 未來才會呼叫 AI

## Accessibility

- navigation 有正確 aria label
- active route 使用 aria-current
- mobile menu 有 aria-expanded
- keyboard focus 清楚可見
- semantic color 同時顯示文字
- 不只靠 hover 顯示 critical information
- tables 在 mobile 仍可讀
- contrast 足夠

## Implementation workflow

不要一次完成整個產品。

順序：

1. Inspect files and report conflicts.
2. Freeze information architecture.
3. Establish design tokens and App Shell.
4. Create route skeletons without fake data.
5. Verify lint, TypeScript and production build.
6. Visually inspect desktop and mobile.
7. Define one Pydantic response contract.
8. Add one thin FastAPI endpoint.
9. Validate endpoint with backend test or curl.
10. Wire one frontend page.
11. Verify loading / empty / error states.
12. Continue to the next vertical slice only after confirmation.

如果 REBUILD_MODE = foundation_only，在第 6 步後停止並等待使用者確認。

如果 REBUILD_MODE = full_integration，仍必須一次只完成一個 endpoint/page pair。

## Backend boundary

FastAPI route 只負責：

- request validation
- DB session
- service/query call
- Pydantic response
- HTTP response

不得把 SQL、LLM prompt、graph traversal、citation validation 或 evaluation logic
複製進 route。

Frontend 不得繞過 FastAPI 直接讀 PostgreSQL。

## Validation requirements

至少執行：

- npm run lint
- TypeScript noEmit check
- npm run build
- route smoke checks
- desktop visual check
- mobile visual check
- navigation interaction check

若 npm audit 回報漏洞：

- 列出 affected packages。
- 不得自行執行 audit fix --force。
- 若修復需要 breaking downgrade/upgrade，先向使用者說明。

## Delivery requirements

完成後必須回報：

- created and modified files
- design-system decisions
- Server vs Client Component boundaries
- implemented routes
- data that is real, stored, mock, or still pending
- actions that can call LLM
- lint / typecheck / build results
- visual QA results
- dependency audit findings
- known limitations
- exact next small step

不要聲稱未驗證的功能已完成。
不要把 route skeleton 說成已完成的 connected product page。
不要產生 overall thesis verdict。
```

---

## 本次已採用的初始 Design Tokens

這些不是 schema，也不是不可變規則；未來 redesign 可調整。

```text
canvas:         warm off-white
panel:          near-white
ink/sidebar:    dark graphite green
muted text:     gray green
accent:         restrained lime
support:        emerald
weaken:         rust
missing:        amber
source:         blue
```

## 建議使用方式

### 完全重新設計，但保留舊版

```text
REBUILD_MODE = foundation_only
OUTPUT_DIRECTORY = frontend-redesign
VISUAL_VARIATION = editorial_research
```

### 延續現有視覺並接 API

```text
REBUILD_MODE = full_integration
OUTPUT_DIRECTORY = frontend
VISUAL_VARIATION = evidence_workbench
```

### 只想產生另一個視覺提案

在 Prompt 最前面補充：

```text
Do not modify the current frontend.
Create the alternative in frontend-concept-02.
Preserve the same product rules and information architecture,
but use a technical_graph_console visual direction.
Stop after the visual foundation and route skeletons.
```
