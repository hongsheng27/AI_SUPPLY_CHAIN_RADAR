# Week 3 學習筆記：Company / Supply-chain Node Graph

## 本週目標

在 Week 2 已經能保存 `SourceDocument` 和 `ExtractedSignal` 後，本週加入供應鏈知識層。

目標是用 SQL tables 表示：

```text
Company
-> belongs to / exposed to SupplyChainNode
-> upstream / downstream SupplyChainNode
-> related companies
```

本週先完成最小 graph context，不做 RAG、不做 embedding、不做 pgvector、不做前端。

## 今天要做什麼

1. 理解為什麼需要 supply-chain graph。
2. 建立 `Company` database model。
3. 建立 `SupplyChainNode` database model。
4. 建立 `CompanyNodeExposure` database model。
5. 建立 `SupplyChainNodeRelation` database model。
6. 準備 MVP seed data：
   - 8-10 間 AI infrastructure supply-chain companies
   - 8-9 個 supply-chain nodes
   - company-to-node exposure
   - node-to-node upstream/downstream relation
7. 寫 seed script，把 graph 基礎資料存進 database。
8. 寫最小 query script：
   - 給定 company
   - 查出 exposed nodes
   - 查出 upstream/downstream related nodes
   - 查出同 node 的 related companies

## 我需要理解的概念

### 1. 為什麼需要 supply-chain graph

Week 1 和 Week 2 可以從文件抽 signal，但還不知道 signal 在供應鏈裡的位置。

例如一份 TSMC advanced packaging 文件，不只和 TSMC 有關，也可能影響：

```text
CSP Capex
-> AI Chip Demand
-> Advanced Node
-> CoWoS / Advanced Packaging
-> ABF Substrate
-> PCB / CCL
-> AI Server ODM
```

Graph 的價值是讓系統知道：

```text
一個 company 或 signal
和哪些 upstream / downstream nodes 有關
以及哪些 companies 可能受到同一供應鏈節點影響
```

### 2. 為什麼 SQL graph 先夠用

MVP 不需要一開始就用 Neo4j。

供應鏈 graph 可以先用 relational tables 表示：

```text
companies
supply_chain_nodes
company_node_exposures
supply_chain_node_relations
```

這樣就能做基本查詢：

```text
Company -> Node
Node -> upstream/downstream Node
Node -> other Companies
```

### 3. Company 和 SupplyChainNode 的差別

`Company` 是真實公司，例如：

```text
TSMC
ASE
Unimicron
Gold Circuit
Quanta
Delta
```

`SupplyChainNode` 是供應鏈位置或概念，例如：

```text
Advanced Node
CoWoS / Advanced Packaging
ABF Substrate
PCB / CCL
AI Server ODM
Power / Cooling
```

一家公司可以連到多個 nodes，一個 node 也可以連到多家公司。

### 4. CompanyNodeExposure 是什麼

`CompanyNodeExposure` 是 company 和 supply-chain node 的中間表。

它回答：

```text
這家公司暴露在哪個供應鏈節點？
暴露方式是 supplier、manufacturer、customer、peer，還是 ecosystem participant？
這個關係的證據是什麼？
```

例子：

```text
TSMC -> Advanced Node
TSMC -> CoWoS / Advanced Packaging
Unimicron -> ABF Substrate
Gold Circuit -> PCB / CCL
Quanta -> AI Server ODM
Delta -> Power / Cooling
```

### 5. SupplyChainNodeRelation 是什麼

`SupplyChainNodeRelation` 是 node 和 node 的關係。

它回答：

```text
哪個 node 是上游？
哪個 node 是下游？
供應鏈影響大概怎麼傳導？
```

例子：

```text
CSP Capex -> AI Chip Demand
AI Chip Demand -> Advanced Node
Advanced Node -> CoWoS / Advanced Packaging
CoWoS / Advanced Packaging -> ABF Substrate
ABF Substrate -> PCB / CCL
PCB / CCL -> AI Server ODM
AI Server ODM -> Power / Cooling
```

### 6. Graph context 不是 RAG

本週只做 structured graph context。

也就是：

```text
給定 TSMC
-> 查它連到哪些 nodes
-> 查這些 nodes 的 upstream/downstream
-> 查同 node 還有哪些 companies
```

RAG 是之後 Week 5 / Week 6 的事。

本週不做：

```text
document chunk
embedding
semantic search
LLM answer generation
```

## AI 可以代做的部分

- 建立 SQLAlchemy boilerplate
- 建立 seed script 的檔案結構
- 建立簡單 query script
- 整理 MVP company / node seed data 格式
- 補文件更新
- 後續 FastAPI route boilerplate

## 我不能跳過的部分

- 能解釋為什麼 supply-chain graph 比單純 keyword / vector search 更有價值
- 能解釋 `Company` 和 `SupplyChainNode` 的差別
- 能解釋 many-to-many 關係為什麼需要 `CompanyNodeExposure`
- 能解釋 node-to-node relation 如何表示 upstream / downstream
- 能看懂 SQL join 如何從 company 查到 related nodes 和 related companies
- 能解釋為什麼 MVP 先用 SQL graph，而不是 Neo4j

## 補知識方向

只需要先補這些最小知識：

- Many-to-many table：為什麼 company 和 node 不能只用一個 foreign key
- Self-referential relationship：node relation 如何從一個 node 指到另一個 node
- Seed data：為什麼產品需要一批 curated initial graph
- Graph traversal basics：一跳查詢、兩跳查詢
- SQL join：如何把 company、node、relation 接起來

## 完成標準

執行 seed script 後，database 內有：

```text
companies
supply_chain_nodes
company_node_exposures
supply_chain_node_relations
```

執行 query script 後，可以完成：

```text
given company = TSMC
-> return exposed nodes
-> return upstream/downstream related nodes
-> return companies sharing related nodes
```

並且能用自己的話解釋：

```text
TSMC 為什麼不只是 TSMC 這一家公司，
而是 Advanced Node / CoWoS / AI Chip Demand 這條供應鏈 graph 的一部分。
```

## 本週實作決策

`AI_SUPPLY_CHAIN_RADAR_DATA_MODEL_V0_3.md` 仍然是長期 schema 的主要參考。

Week 3 目前實作的是最小可執行 graph subset：

```text
Company
SupplyChainNode
CompanyNodeExposure
SupplyChainNodeRelation
```

本週刻意保留的簡化：

```text
- 使用 integer primary key，先不切 UUID。
- 使用 SQLite，先不切 PostgreSQL / pgvector。
- base graph edge 不加 source_document_id。
- 先不做 CompanyAlias。
- 先不做 proposed graph update workflow。
```

`source_document_id` 比較適合未來的 AI-proposed edge / review workflow：

```text
LLM 從文件提出候選 graph edge
-> 保存 source document / evidence text
-> 使用者確認後再進入正式 base graph
```

所以 Week 3 的 base graph 先維持 curated graph，不假裝每條關係都來自單一 source document。

## 本週預計新增或修改的檔案

- `backend/app/models/company.py`
- `backend/app/models/supply_chain_node.py`
- `backend/app/models/company_node_exposure.py`
- `backend/app/models/supply_chain_node_relation.py`
- `backend/app/models/__init__.py`
- `backend/scripts/seed_supply_chain_graph.py`
- `backend/scripts/query_company_graph_context.py`
- `docs/learning/week-03.md`

## 建議使用者手打的部分

- `Company` model 的核心欄位
- `SupplyChainNode` model 的核心欄位
- `CompanyNodeExposure` 的 foreign keys
- `SupplyChainNodeRelation` 的 from/to node foreign keys
- 第一版 MVP graph seed data
- query script 裡最核心的 join 查詢

## 可以交給 AI 代做的部分

- `__init__.py` 匯入整理
- table creation helper 沿用
- seed script argparse / helper functions
- 基本查詢輸出格式
- 文件更新
- 後續 FastAPI route boilerplate
