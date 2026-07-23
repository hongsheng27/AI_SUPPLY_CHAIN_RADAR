# Extraction Evaluation Guide

## Purpose

本文件定義人工建立 extraction golden cases 時使用的標註準則。

Evaluation 的目標是檢查模型是否能從真實 SourceDocument 中抽出正確、可追溯的供應鏈訊號。

本評測不產生投資建議，也不判斷整體 thesis 是否成立。

## Unit of Evaluation

一個 evaluation group 由以下兩個欄位共同決定：

```text
source_document_id
input_text
```

相同 group 中，每一個 distinct expected signal 建立一筆 `EvaluationCase`。

例如同一段文字同時包含：

```text
產能不足
計畫擴充產能
```

應建立兩筆 cases：

```text
capacity_constraint
capacity_expansion
```

## Exhaustive Labeling

每個 evaluation group 應盡可能標註輸入文字中所有有效的 distinct signals。

如果 golden cases 只標註部分訊號，模型抽出的其他合理訊號會被錯誤計算成 false positive。

新增 expected signal 的理由必須來自原始文字與標註準則，不能因為某個模型剛好輸出了該答案就修改 golden answer。

## Distinct Signal Rule

目前系統使用以下三個欄位判斷兩個訊號是否不同：

- `company`
- `supply_chain_node`
- `signal_type`

只要其中一個 identity field 不同，就可以是不同的 signal。

以下情況通常應分成不同 signals：

- 不同公司發生的事件。
- 不同供應鏈節點發生的事件。
- 同一公司同時出現不同 signal types。
- 同一段因果鏈描述上下游兩個不同的 business developments。

以下情況通常不應拆成不同 signals：

- 只是用不同句子重複描述同一事件。
- 只有 sentiment、salience 或 evidence wording 不同。
- 同一個 company、node、signal type 有多段相似證據。
- 需要依靠原文以外的推測才能成立。
當多段文字描述相同的 company、node、signal type 時，只保留證據最明確、最具代表性的一個 golden signal。


## Evidence Annotation
### Evidence Level

`evidence_level` 評估 SourceDocument 的來源品質，不是句子寫得多明確。

- `primary`：公司官方資料、財報、法說會、監管文件、官方簡報。
- `secondary`：可信媒體、產業研究或可靠來源整理的公開資訊。
- `tertiary`：分析師評論、券商觀點、產業傳聞或第二手解讀。
- `weak`：社群討論、論壇推測、未驗證或沒有來源的說法。
- `unknown`：無法確認來源類型。

同一份 SourceDocument 中的 signals，通常使用相同的 evidence level。

不能因為 evidence text 很直接，就把 secondary source 標成 primary。

### Evidence Directness

`evidence_directness` 評估 evidence 與該 signal 自己的 company 或 node 之間的關係。

- `direct`：文字明確描述該 company 或 node 發生的事件。
- `indirect`：文字描述其客戶、供應商、上下游或同業，間接影響該 company 或 node。
- `contextual`：只有背景關聯，沒有直接描述該 signal。
- `unclear`：無法確認關係。

Evidence directness 與 evidence level 必須分開判斷。

一份 secondary industry report 可以包含 direct evidence。

## Sentiment Annotation
`sentiment` 表示該 signal 對其 company 或 supply-chain node 的 business implication。

- `positive`：需求、訂單、營收、產能利用率、供應能力或獲利條件明確改善。
- `negative`：需求下降、訂單流失、供應受阻、產能瓶頸、成本或獲利壓力明確惡化。
- `neutral`：事件本身沒有清楚的正面或負面方向。
- `mixed`：同一段 input 同時存在重要的正面驅動與負面限制，不能只用單一方向描述。
- `unknown`：資訊不足，無法合理判斷。

Sentiment 必須根據完整 input context 判斷，不能只依靠單一關鍵字。

例如「訂單強勁，但面臨產能瓶頸並需要執行擴產」可以標為 `mixed`。

Sentiment 評估的是單一 signal 在完整脈絡下的方向性影響，可以包含投資研究語境，但不能延伸成整體公司或 thesis 的最終判斷。

## Salience Annotation

`salience` 評估一個 signal 本身的重大程度，不依賴任何特定 thesis。

- `high`：重大訂單、明顯產能變化、大型 capex、長期需求變化，或影響範圍廣泛的產業事件。
- `medium`：值得注意但規模有限、影響範圍較小，或缺少明確量化資訊。
- `low`：例行性、輕微或主要作為背景的資訊。
- `unknown`：無法從來源判斷重大程度。

Salience 不因 sentiment 是 positive 或 negative 而改變；重大負面事件也可以是 high salience。

Salience 是 signal 自身的重要性，不是它對某個 thesis 的重要性。Thesis-relative importance 應由 `ThesisImpact.impact_weight` 表示。

## Signal Type Disambiguation
Signal type 應描述來源文字最直接表達的 business development，不能把可能的後續行動當成已發生的事件。

### Demand Increase

使用 `demand_increase`，當來源明確描述：

- 客戶需求增加。
- 訂單或 backlog 成長。
- 訂單能見度延長。
- 產品或設備需求提高。

### Capacity Expansion

使用 `capacity_expansion`，當來源明確描述：

- 新增產線、廠房或設備。
- 提高可生產或可交付的產能。
- 租用廠房或委外代工以增加供應能力。
- 提出明確的產能倍數或擴產目標。

### Capacity Constraint

使用 `capacity_constraint`，當來源明確描述：

- 現有產能不足。
- 產能已滿載。
- 供應能力限制交付或營收成長。
- 必須透過擴產、租廠或委外才能滿足需求。

同一公司可以同時具有 `capacity_constraint` 和 `capacity_expansion`，因為前者是目前限制，後者是公司的應對行動。

### Capex Increase

使用 `capex_increase`，當來源明確描述：

- 資本支出金額提高。
- 投資預算增加。
- Capex guidance 上修。
- 相較先前期間增加投資支出。

不能只因公司正在擴產，就自動推論 `capex_increase`。擴產可能透過租廠、委外或提升效率完成，不一定代表公司的資本支出增加。

### Multiple Signals

同一段文字可以同時包含需求、產能限制與擴產等不同訊號。

只有當 company、node 或 signal type 不同，而且原文分別提供支持時，才建立多筆 golden signals。

## Deferred Evaluation Iteration

Runs 7 and 8 are the exact-match pipeline baseline.

Their scores measure the current end-to-end system, including company and node
mapping limitations. They must not be interpreted as pure LLM quality scores.

CompanyAlias-backed entity resolution, node resolution, Prompt v2, and renewed
model comparison are deferred until the Week 8 system is complete.

Post-Week 8 iteration order:

1. Implement entity resolution and rerun Prompt v1.
2. Create Prompt v2 and rerun the same models and cases.
3. Compare models while keeping dataset, prompt, scoring, and parameters fixed.
