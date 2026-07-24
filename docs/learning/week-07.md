# Week 7 學習筆記：Evaluation + Thesis Validation

## 本週目標

在 Week 6 已經完成：

```text
user question
-> exact-match company detection
-> supply-chain graph expansion
-> graph-guided pgvector retrieval
-> cited RAG context
-> structured answer with citations
-> confidence / missing_information / why_this_answer trace
```

Week 7 要做兩件很重要的 AI engineering 工作：

```text
1. Evaluation:
   用人工標註的 golden cases 量化 extraction 品質。

2. Thesis validation:
   把使用者的 thesis 拆成 assumptions，
   再把 ExtractedSignal 映射到每個 assumption 的 support / weaken / neutral / unclear。
```

本週的重點不是讓 AI 做投資結論，而是建立：

```text
extraction output 是否正確
哪裡錯
哪個 prompt / model run 比較好
每個 thesis assumption 有哪些證據或缺口
```

## Week 7 邊界

本週必須遵守：

```text
不產出 buy / sell / target price
不產出整體 thesis verdict
不把 thesis status 當成 AI 判斷
不在 ThesisAssumption 上新增 supported / contradicted status 欄位
只在 per-assumption 層級做 evidence mapping
EvaluationCase 只存 golden answer，不存 actual model output
actual model output 要存到 EvaluationResult
```

可以做：

```text
Extraction evaluation
Prompt / model run comparison
Failure analysis
InvestmentThesis / ThesisAssumption / ThesisImpact persistence
Missing-evidence report
Per-assumption support / weaken / neutral / unclear mapping
```

不做：

```text
frontend evaluation dashboard
frontend thesis UI
weekly report generator
overall thesis verdict
investment rating
portfolio advice
```

UI 集中到 Week 8。

## Week 7 前置整理

在開始之前，先確認 Week 6 Ask backend 可跑：

```bash
LLM_PROVIDER=mock .venv/bin/python -m backend.scripts.ask_question \
  "What evidence suggests TSMC is expanding advanced packaging capacity?" \
  --embedding-provider voyage \
  --top-k 3
```

Week 7 的第一個小步驟先做 Alembic baseline migration。這不是 Week 6.5，
而是 Week 7 Step 0，因為本週會新增 P1 tables，先把現有 schema 固化，後面
新增 evaluation / thesis tables 才有乾淨的 migration history。

Alembic baseline 先反映目前 learning codebase 的實際狀態：

```text
現有 P0 tables
integer primary keys（先不強行改 UUID）
CREATE EXTENSION IF NOT EXISTS vector
document_chunks.embedding vector(1024)
document_chunks_embedding_hnsw_idx
```

UUID primary key alignment、graph seed enum cleanup 可以記成後續 schema
hardening，不在 Step 0 一次處理。

## 今天要做什麼

0. 建立 Alembic baseline migration：
   - 新增 Alembic 設定與 migration 目錄
   - baseline 反映目前實際 SQLAlchemy models
   - 加上 pgvector extension 與 HNSW index
   - 不在這一步改 UUID / enum mismatch
1. 補齊 Evaluation schema / models：
   - `EvaluationCase`
   - `EvaluationRun`
   - `EvaluationResult`
   - enum 欄位仍用 Pydantic 驗證
2. 建立第一批小型 evaluation cases：
   - 先不用一次做滿 20 筆
   - 可以先做 3-5 筆，跑通流程後再擴充
   - 每筆 case 要有 input_text 和 expected fields
3. 實作 extraction evaluation runner：
   - 讀 EvaluationCase
   - 跑現有 extraction service
   - 將 actual output 寫入 EvaluationResult
   - 計算 pass / fail / partial
4. 實作基本 metrics：
   - company accuracy
   - node accuracy
   - signal_type accuracy
   - sentiment accuracy
   - evidence_level accuracy
   - evidence_directness accuracy
   - salience accuracy
5. 補齊 thesis tables：
   - `InvestmentThesis`
   - `ThesisAssumption`
   - `ThesisImpact`
6. 建立一個 sample thesis：
   - 先手寫 title / raw_narrative / assumptions
   - 不急著做 AI thesis decomposition
7. 實作最小 thesis impact mapping：
   - input: one thesis assumption + one ExtractedSignal
   - output: support / weaken / neutral / unclear
   - 帶 reason / confidence_level
   - 不產出 thesis-level verdict
8. 建立 missing-evidence report：
   - assumption 有 0 個 ThesisImpact -> missing evidence
   - assumption 有 support / weaken rows -> 顯示 per-assumption evidence
   - read-time derived，不寫回 status 欄位

## 我需要理解的概念

### 1. Evaluation 是什麼

Evaluation 是用人工標註的標準答案來檢查 AI output。

純 Python script 對比：

```python
expected = "capacity_expansion"
actual = model_output["signal_type"]
print(expected == actual)
```

在本專案裡，這要變成資料庫流程：

```text
EvaluationCase
-> immutable expected answer

EvaluationRun
-> one batch run for one prompt/model version

EvaluationResult
-> actual output for one case in one run
```

這樣才可以比較：

```text
prompt v1 vs prompt v2
Claude Haiku vs Claude Sonnet
mock vs real provider
```

而不會覆蓋同一筆 golden case。

### 2. 為什麼 EvaluationCase 不存 actual output

`EvaluationCase` 是 golden answer，應該穩定不變。

如果把 actual output 寫回 case row，下一次 evaluation run 會覆蓋上一次結果。

正確做法：

```text
EvaluationCase:
expected_* fields

EvaluationResult:
actual_* fields
result / notes
evaluation_run_id
```

這是 Week 7 最重要的資料模型觀念之一。

### 3. pass / fail / partial 是什麼

不是所有 extraction 錯誤都一樣嚴重。

例如：

```text
expected company: TSMC
actual company: TSMC

expected signal_type: capacity_expansion
actual signal_type: capex_increase
```

這可能不是完全正確，但也不是完全錯。

本週可以先用簡單規則：

```text
pass:
核心欄位都正確

partial:
company / node 對，但 signal_type 或 evidence 欄位有部分錯

fail:
核心 company / node / signal_type 明顯錯
```

規則先簡單，重點是能看出 failure cases。

### 4. Thesis validation 是什麼

Thesis validation 不是叫 AI 判斷 thesis 對不對。

它是把 rough narrative 拆成可檢查 assumptions，然後把 evidence attach 到每個
assumption：

```text
Thesis:
AI server demand will increase high-layer-count PCB demand.

Assumptions:
- CSP capex remains strong.
- AI server shipments continue to grow.
- PCB layer count and material requirements increase.
- PCB suppliers improve utilization.

ExtractedSignal:
AI server ODM demand increase

ThesisImpact:
signal supports assumption "AI server shipments continue to grow"
```

最後產品顯示的是：

```text
Assumption A: support evidence exists
Assumption B: weaken evidence exists
Assumption C: no evidence -> missing information
```

不是：

```text
This thesis is true.
This thesis is false.
Buy / sell.
```

### 5. ThesisImpact 為什麼存在

`ExtractedSignal` 是 thesis-agnostic。

同一個 signal 對不同 thesis 可能有不同意義。

所以 thesis-relative 欄位要放在 `ThesisImpact`：

```text
impact
impact_weight
graph_distance
reason
confidence_level
```

不要把這些欄位塞回 `ExtractedSignal`。

### 6. Missing evidence 是什麼

Missing evidence 不是 negative evidence。

```text
0 ThesisImpact rows
```

意思是：

```text
目前資料庫沒有足夠 evidence attach 到這個 assumption
```

不是：

```text
這個 assumption 被證偽
```

這個區分很重要，因為缺資料時要說缺資料，不要硬判斷。

### 7. Per-assumption status 是 read-time derived

Data model 明確說：

```text
ThesisAssumption 不新增 status 欄位。
```

如果要顯示 assumption evidence state，應該在 service/query 讀取時 derived：

```text
0 impacts -> missing evidence
>=1 support and 0 weaken -> supported by current evidence
>=1 weaken -> challenged by current evidence
mixed rows -> mixed evidence
```

這只是 UI / read model 的顯示邏輯，不是 LLM 寫入的 verdict。

## AI 可以代做的部分

- SQLAlchemy model boilerplate
- Pydantic schema boilerplate
- seed evaluation cases script boilerplate
- evaluation runner argparse / DB session wiring
- metrics calculation boilerplate
- thesis model boilerplate
- missing-evidence report formatting
- README / docs 格式整理

## 我不能跳過的部分

- 能解釋為什麼 AI output 需要 evaluation。
- 能解釋 EvaluationCase / EvaluationRun / EvaluationResult 的分工。
- 能解釋 expected output 和 actual output 為什麼不能放同一張表。
- 能設計至少幾筆自己看得懂的 golden cases。
- 能看懂 pass / partial / fail 的判斷規則。
- 能解釋 InvestmentThesis 的 `status` 是 user workflow state，不是 AI verdict。
- 能解釋 ThesisImpact 是 signal 對 assumption 的 per-thesis mapping。
- 能解釋 missing evidence 不等於 weaken / fail。
- 能確認 AI 沒有產出整體 thesis verdict。

## 補知識方向

只需要先補這些最小知識：

- Evaluation dataset：人工標註 golden answers
- Evaluation run：同一批 cases 在某個 prompt/model 下的結果
- Metrics：accuracy / partial match / failure count
- Failure analysis：看錯誤樣本，反推 prompt 或 schema 問題
- Thesis decomposition：rough narrative -> assumptions
- Thesis impact mapping：signal -> assumption support/weaken/neutral/unclear
- Missing-evidence analysis：沒有 evidence 時明確說缺資料

## 完成標準

執行 Week 7 evaluation script 後，可以完成：

```text
EvaluationCase rows
-> extraction run over cases
-> EvaluationRun row
-> EvaluationResult rows
-> metrics summary
-> failed / partial cases visible
```

執行 Week 7 thesis validation script 後，可以完成：

```text
InvestmentThesis
-> ThesisAssumption rows
-> map existing ExtractedSignal rows to assumptions
-> ThesisImpact rows
-> missing-evidence report
```

並且能用自己的話解釋：

```text
Week 7 的價值不是讓 AI 多講一個答案，
而是量化 AI extraction 品質，並把 thesis validation 限制在 per-assumption evidence layer。
```

## 本週預計新增或修改的檔案

- `backend/app/models/evaluation.py`
- `backend/app/models/thesis.py`
- `backend/app/models/__init__.py`
- `backend/app/schemas/evaluation.py`
- `backend/app/schemas/thesis.py`
- `backend/app/services/evaluation_service.py`
- `backend/app/services/thesis_service.py`
- `backend/app/ai/prompts/map_thesis_impact.py`
- `backend/scripts/seed_evaluation_cases.py`
- `backend/scripts/run_evaluation.py`
- `backend/scripts/seed_sample_thesis.py`
- `backend/scripts/map_thesis_impacts.py`
- `backend/scripts/report_thesis_evidence.py`
- `docs/evaluation.md`
- `README.md`

如果 scope 太大，本週可以先用 script 跑通，不急著做 FastAPI endpoints。

## 建議使用者手打的部分

- EvaluationCase 的 expected fields 設計檢查
- 第一批 golden cases 的人工標註
- pass / partial / fail 的核心判斷規則
- metrics 的含義和限制
- thesis assumptions 的撰寫
- ThesisImpact prompt 的約束條款
- missing-evidence derived logic

## 可以交給 AI 代做的部分

- SQLAlchemy model boilerplate
- Pydantic schema boilerplate
- script argparse / DB session boilerplate
- metrics table formatting
- seed data file formatting
- docs / README 更新

## 本週刻意不做

```text
frontend evaluation dashboard
frontend thesis page
weekly report UI
automatic thesis decomposition from arbitrary narrative
complex graph_distance algorithm beyond simple graph lookup / unclear
complex scoring formulas
numeric investment score
AI-generated overall thesis verdict
buy / sell / target price
multi-user workflow
```

Week 7 只做 evaluation + per-assumption thesis validation backend。Week 8 才把
evaluation results、Ask answer card、thesis evidence view 做成 frontend demo。

## Implementation Checkpoint — 2026-07-24

### Completed

Extraction evaluation baseline：

```text
5 manually labeled golden cases
PromptVersion v1
Evaluation runner
Runs 7 and 8 exact-match baseline
```

這個 baseline 已完成並暫停。它衡量目前包含 exact company / node mapping
限制的 end-to-end pipeline，不應解讀成純 LLM 能力分數。

Thesis validation slice：

```text
InvestmentThesis / ThesisAssumption / ThesisImpact migration
1 sample thesis
4 hand-written assumptions
one signal -> one assumption mapping
Pydantic-validated LLM output
application-calculated graph_distance
application-level duplicate pre-check
read-time evidence-state derivation
missing-evidence report
```

目前 sample 只有 assumption 3 有一筆 supporting `ThesisImpact`；其他三個
assumptions 顯示 `missing_evidence`。這不構成整體 thesis verdict。

### Current Graph-Distance Boundary

```text
same node_id                         -> direct
one relation in either direction    -> one_hop
missing node or no direct relation  -> unclear
```

目前 `one_hop` 只表示 graph adjacency，不代表因果方向。MVP 不執行 BFS，
因此不會產生 `multi_hop`。Source-backed path traversal 延後到 Week 8 之後。

### Verification Evidence

```text
Ruff checks passed
Alembic current = db72d806c738 (head)
Alembic check = no new upgrade operations
five evidence-state branches passed
mock mapping persistence passed
second mock run skipped the existing mapping
missing-evidence report produced the expected four-assumption view
```

使用者另以 Claude Sonnet 5 親自執行一次不寫入資料庫的 mapping smoke test：

```text
impact=support
impact_weight=high
graph_distance=direct
confidence_level=high
input_tokens=2129
output_tokens=210
```

這只證明真實 provider、tool use 與 Pydantic validation 路徑可以運作，不是
模型比較或 quantitative thesis-mapping benchmark。

### Known Limitations

```text
duplicate prevention is an application-level pre-check, not a DB unique constraint
concurrent writers could still create duplicate ThesisImpact rows
the five evidence-state branches are smoke-tested but not yet stored as pytest tests
the sample maps only one signal to one assumption
```

### Explicitly Deferred

```text
CompanyAlias and node resolution
Prompt v2
renewed model comparison
larger evaluation dataset
prompt-caching evaluation
directed and source-backed multi-hop traversal
agentic retrieval
overall thesis verdict
```

## Week 7 Closure — 2026-07-24

Status：

```text
Week 7 agreed engineering scope is closed.
Week 8 frontend integration and portfolio packaging is the next active scope.
Post-Week 8 product-validation and agentic topics remain discussion notes only.
```

Closure records：

```text
implementation and migration checkpoint -> this file
extraction and thesis-validation rules -> docs/evaluation.md
Week 8 active learning plan -> docs/learning/week-08.md
future product / web / agentic / caching discussion -> docs/future-iterations.md
Claude provider default Sonnet 5 change -> commit d5bb770
```

Week 7 closure means不再於 Week 8 順手重開 entity resolution、Prompt v2、BFS、
mapping evaluation 或真實 web research。這些項目必須依 future roadmap 另外
review scope 與 SSOT。
