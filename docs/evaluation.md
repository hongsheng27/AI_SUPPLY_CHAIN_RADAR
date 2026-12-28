# Extraction Evaluation Guide

## Results (English system, 2026-12)

These figures come from the current English system: 26 documents translated from
Chinese, 1,052 extracted signals, 87 companies (97 since week 12) and 18
supply-chain nodes. The labelling guide below this section is in Chinese, and the
figures quoted inside it come from the earlier Chinese-language system.

The sets are small, so results are given as counts or ranges with their sample
size. The detailed records, in Chinese, are in
[week-10-r-stage.md](learning/week-10-r-stage.md) (rows R4, R7 and R8) and
[week-10-versions.md](learning/week-10-versions.md) (the other rows).

| What was measured | Result | Sample | Record |
| --- | --- | --- | --- |
| 1. Extraction model | DeepSeek V4.1 Flash with reasoning: recall 0.68–0.84, precision 0.39–0.46, $0.03 a pass. Claude Sonnet 5: recall 0.62–0.73, precision 0.40–0.46, $0.22 a pass | 37 labelled cases in 30 segments, 3 passes each | R4 |
| 2. Quote check | 1,365 signals extracted, 5 rejected because their quote was not in the source, 1,052 stored after merging duplicates | 26 documents, 557 segments | R7 |
| 3. Ask citation ids | Exact ids 121/171 before the fix, 199/199 after | 30 questions, one pass each | R8 |
| 4. Ask retrieval | recall@5 0.664 on held-out questions | 30 questions | R8 |
| 5. Thesis candidates | `retrieval_v1` found 39/108, 40/147 and 22/57 of the pairs that point either way | 3 assumptions × 1,052 signals = 3,156 pairs | 10.22, 10.23 |
| 6. Judge against a human | Same direction on 9/20 support (95% interval 26–66%) and 3/14 weaken (8–48%); on 20 neutral or unclear rows the human gave no direction either (upper limit 16%) | 54 pairs, one labeller, judge's answers hidden | 10.25 |
| 7. Cost and latency | 320 pairs for $0.096; median 3.2 s a call, 95th percentile 5.8 s | 1 run | 10.20 |
| 8. Speed | Embedding step for 1,052 signals: 92.3 s, then 2.2 s once the vectors are stored (same day). Judging in parallel: 58 pairs in 17.3 s, 6.6 calls in flight on average | 1 measurement each | Wrap-up 1 and 3 (收尾 1, 收尾 3) |

### What limits these results

- **Extraction model.** The ranges overlap, so Flash is no worse than Sonnet 5
  on this set; the set is too small to call it better. Flash was also slower:
  a median of 5.9 s a segment against 4.3 s.
- **Quote check.** It proves that a quote is in the source. It does not prove
  that the signal's summary follows from the quote.
- **Ask citations.** An exact id means the citation names a passage that was
  given to the model. It does not mean the passage backs the sentence. The
  excerpts are less exact: 118 of 199 matched their passage word for word, and
  the rest were shortened or reworded. The page highlights an excerpt only when
  the document has those exact words, and says so when it does not.
- **Thesis candidates.** The reference answers come from the same model that
  judges in the product, so this measures retrieval against the system's own
  judge, not against the truth.
- **Judge.** It gives a direction too easily: of the 34 pairs it called support
  or weaken, the human saw no direction in 22. Treat its labels as leads to
  check. The three groups were sampled at different rates, so they are not
  combined into one accuracy figure.

### Also measured

- **Does retrieval miss evidence that matters?** By the rule registered before
  the run, yes: both conditions held, and one of them was missing 3 or more
  weaken pairs, where it missed 10 of 14. Checked afterwards, the human agreed
  with none of those 10.
- **`retrieval_v2`.** New mapping runs rank the semantic channel first. That
  change was chosen after seeing row 5, so it was only checked for being no
  worse (42/108, 49/147, 28/57) and is not claimed as a gain.
- **Which company a question is about.** On the 30 questions, Ask used to name a wrong
  company in 6 and none in 6 more. It now does neither. In 7 questions it leaves out a
  name that the graph does not have (Powertech, Gudeng, EMC, AIC).
- **The company graph.** In Ask's search it makes no measurable difference: recall@5
  is 0.668 with it and 0.664 without on the 30 questions (2 better, 1 worse), and
  0.873 against 0.858 on 68 earlier questions over the Chinese documents (2 better,
  none worse). [week-11.md](learning/week-11.md) lists every way of using it that was
  tried. For a thesis it does find evidence: 31 of the 312 pairs that point either
  way were found only by one step along the graph. All of this was measured with 9
  links between nodes.
- **More links in the graph.** Week 12 went from 9 links between nodes to 41, measured
  on a copy of the database. In Ask, recall@5 on the same 30 questions is 0.702 (4 better
  than without the graph, none worse), still too few to tell from chance. For the thesis
  above, `retrieval_v2` holds 133 of the 312 pairs instead of 119, with the same 240
  judgments. All 14 are in one assumption (63/147, up from 49), and that result was
  known from a simulation before the links were chosen. So it shows that nothing got
  worse, not that the links help. The ten companies added the same week changed neither
  figure.
- **The graph in Ask, last test: unclear.** On 33 new questions, each naming a company of
  the graph and asking about its supply relations, recall@5 is 0.737 with 41 links, 0.674
  with 9 and 0.720 without the graph. The questions, expected documents and pass rule were
  [registered](learning/week-12-ask-registration.md) first, and each way ran once. Against
  no graph, 41 links did better on 3 questions and worse on 1 (p = 0.63). Against 9 links,
  they did better on 5 and worse on none (p = 0.063). The rule asked for a lead of 0.05
  and p below 0.05, so neither passes and nothing is claimed. The 3 better questions each
  name one company and the worse one names two. The questions were written to favour what
  the graph is for. AI labelled the documents; the user checked 10 questions and corrected
  3, and a second reading by the same standard removed 9 more labels. It measures finding
  documents, not the quality of answers.
- **Do the new links find more evidence? Not in this test.** Eight new assumptions and a
  pass rule were [registered](learning/week-12-registration.md) first. Each way of
  choosing gave the judge 80 signals for each assumption (929 different pairs, $0.27).
  Of the 640, it called 353 support or weaken with 41 links, 354 with 9 links and 324
  by meaning alone. Against 9 links the new ones lost, by one pair. Against meaning they
  led on 6 of 8 assumptions but by 9%, short of the registered 10%, so that result is
  "unclear". The assumptions lean towards nodes with few signals and were written by an
  AI that had read parts of the documents. No person has checked the judge's answers in
  this test. A blind check was planned, and the user decided to skip it: the result was
  not a win, and labels could not turn it into one.
- **When the evidence sits at a neighbouring node: not measured.** A second thesis test,
  raised after the first came out unclear, was to use assumptions that cross nodes. A
  free check set in advance stopped it before any judging: with 41 links, only 5 of 16
  assumptions gave neighbours at least 15 of the 80 places, and 8 were needed. Thirty
  places go to the signals closest in meaning, then come the node's own signals, and 11
  of the 18 nodes have 47 or more of those. On those nodes the limit is the number of
  places, not of links. The order was left alone: of the signals the graph brought in
  during the first test, the judge called 99 of 173 from the node itself support or
  weaken, and 36 of 79 from neighbours (counted afterwards, and not the same for every
  assumption). In three of the first test's eight assumptions neighbours got 7 places or
  fewer, so it says little about links there; its registered result stands. The AI that
  wrote the 16 sentences could see the project notes, and the user did not review them.
  The counts for all 16 are in [week-12.md](learning/week-12.md).
- **Finding the company a signal names.** 763 signals name one. With the ten companies
  of week 12, 682 of them find it in the graph, up from 625, measured on the same copy.
- **Cutting a document.** The 26 documents were cut by an earlier prompt, and documents
  added now are cut by a new one, `v2-en`. Tried on three of the 26, it put most cuts
  in the same places: 18 or 19 of 20 in the two long ones, and 5 of 7 in the short one
  (21 runs, one of them refused).
- **Extracting a new document.** Up to eight segments are read at once. For one
  document with 20 segments, 17 calls took 28.3 seconds, and their own times add up to
  138.8. The whole extraction took 43 seconds and cost $0.02 (one run). The result is
  not the same every time: six extractions of the sample article cut it into 5 or 10
  segments and kept 6 to 11 signals.
- **Evidence-search agent.** Over 9 runs ($0.071) it added 2 new pairs, both
  support, while looking for weakening evidence. It is off by default. The runs were
  made before week 11 corrected four links that its graph tool showed with a wrong
  direction.
- **Everything in one prompt.** Giving the model all signals at once (9 calls,
  $0.043) found more than `retrieval_v1` in 8 of 9 calls, but the answers moved
  between calls: 70, 50 and 59 of 108; 74, 81 and 136 of 147; 28, 15 and 42 of
  57. The product still judges one pair at a time, so that every stored
  judgment can be traced to one assumption and one signal.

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

## Metrics

三個層級，由寬到嚴：

```text
citation_coverage    company + node 相符（partial 或 pass）
triple_match_rate    company + node + signal_type 全對
exact_match_rate     連標註欄位也全對
```

`citation_coverage` 的用途是把「模型沒找到」和「找到了但欄位標錯」分開。這兩者在
exact match 底下都是失分，看起來一樣。它量到過真實的差別：entity resolution 上線時
coverage 從 0.53 動到 0.78，而 exact match 完全沒動 —— 訊號本來就抽到了，只是掛不到
公司身上。單看 exact match，那件工作等於沒有價值。

### citation_coverage 在共用 (company, node) 的組裡會退化

partial 只要求 company 與 node 相符。所以當同一 group 裡有多筆 case 共用
`(company, node)`、只差 `signal_type` 時，**任何一筆落在該節點上的訊號都能覆蓋其中任何
一筆 case**，而且多產就多覆蓋。

```text
week11_real_corpus   20 筆，10 筆與同組另一筆共用 (company, node)   50%
week11_holdout       18 筆，6 筆                                   33%
```

這不是理論問題，它差點造成一個錯誤決定。d24 有一組三筆 case 全是
`null | ABF Substrate`，只差 signal_type：

```text
case 23   capacity_constraint
case 24   capex_increase
case 25   capacity_expansion
```

v1.7 對該段產出三筆，其中 `demand_increase` 沒有任何標籤要它。case 23、24 正確配對，
case 25 靠那筆多餘的 `demand_increase` 拿到 partial —— 它從未被正確回答過。v1.8 少產
了那一筆誤判，case 25 就掉成 fail，coverage 從 0.90 讀成 0.85。

`triple_match_rate` 對兩個版本都是 0.80。差距只存在於會被多產量推高的那個指標裡。

因此：**比較兩個 prompt 版本時以 `triple_match_rate` 為準。** `citation_coverage` 用來
診斷失敗的種類，不用來排序版本。

## Exhaustive Labeling

每個 evaluation group 應盡可能標註輸入文字中所有有效的 distinct signals。

如果 golden cases 只標註部分訊號，模型抽出的其他合理訊號會被錯誤計算成 false positive。

held-out 的 30 個 false positive 主要是標註不完整，不是幻覺：人工標了 18 筆，模型產出
43 筆。這個數字在標註未窮盡前不可讀成幻覺率。可讀的是被標為「無訊號」的段落 —— 那裡
的任何產出都是誤判，因為標註者明確判定該段沒有訊號。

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

#### 套用到本語料（2026-08-14 補）

本語料 20 份文件全部來自定錨。實際套用時：

- 標題寫「財報電話會議摘要」的文件（d20-d23）是定錨整理的版本，不是公司自己發布的
  逐字稿，所以是 `secondary`，即使段落引述經營層發言與財報數字。
- 段落中出現「定錨認為」「根據定錨研調」「定錨預估」時，該段是定錨自己的解讀，
  為 `tertiary`。全語料 370 段中有 80 段（22%）含這類用語。
- 只有文件本身就是公司官方文件時才是 `primary`。d2（TSMC 2025 Annual Report）是
  目前唯一符合的。

這些規則原本只寫在本文件裡，沒有進入 extraction prompt，導致模型看到「經營層表示」
就判 `primary`（42% 如此），該欄準確率只有 0.25。補進 prompt 後升到 0.65。
記錄於 `docs/learning/week-09-7-findings.md`。

#### 未決：研究機構自撰、文中無標記的產業分析

`d24`（載板產業將在2026~2028年進入擴產循環，`source_type = industry_report`）整份
是定錨自己的產業判斷，但文中一次都沒有出現「定錨認為」這類用語。它同時符合兩個定義：

- `secondary` 那一行寫著「產業研究」
- `tertiary` 那一行寫著「第二手解讀」

現行 golden case 標 `secondary`，判準是「文中沒有標記」。但那是一個決定，不是從上述
定義推導出來的必然結果 —— 定義對這類文件沒有說法。

影響：d24 段落 1（case 13/14）是邊界案例，原則性的 prompt 規則會判 `tertiary`，
於是這 2 筆在量測時算模型錯，而成因是本文件的空白。20 筆中的 2 筆 = 10pp。

決定它之前不要修改 golden case 標籤。本文件已有的規則適用：新增或修改 expected
signal 的理由必須來自原始文字與標註準則，不能因為某個模型剛好輸出了該答案就修改。

#### 未決：自由現金流轉負沒有對應的 signal_type

19 個 `signal_type` 裡沒有描述自由現金流的值。語料中有 6 個段落提到自由現金流或
FCF（370 段的 1.6%），其中兩種形態不同：

- Tesla（`d8` 段 15）把 FCF 轉負寫成資本支出成長的**後果**，所以 `capex_increase`
  就涵蓋了它，沒有缺口。
- Oracle（`d10` 段 8）只有「FCF 轉為負值」這個觀察本身，沒有任何供應鏈行為，現行
  詞彙表沒有能標的值。

不新增，理由是時序而非設計：控制詞彙的變更會改變模型能輸出什麼，而 held-out 的 21
個段落已經在現行 19 個值之下抽取完畢。此時新增一個值，等於製造一個模型結構上不可能
產出的標籤，那會讓 coverage 反映詞彙表的缺口而不是模型的能力 —— 與上一節 d24 同類。

要新增的順序是固定的，且不可在抽取與標註之間進行：

    加 enum 值 -> 註冊新 PromptVersion -> 重抽全語料 -> 重測 dev/test -> 之後的標註才可用

相關：19 個 `signal_type` 中只有 `demand_increase`、`capacity_expansion`、
`capacity_constraint`、`capex_increase` 四個在本文件有書面判準。其餘 15 個（含
`technology_transition`）沒有，標註時無規則可援引。

#### 未決：廠務工程節點存在於資料庫但不在 prompt

`supply_chain_nodes` 有 18 筆，prompt 給模型的清單只有 17 個。缺的是
`Semiconductor Facility Engineering / Cleanroom`（`category = infrastructure`）。
它是 Week 9.5 spike 中「新增第十八個節點使一個 case 回歸，因為模型改選了更新、更具體
的選項」的那一個，之後從 prompt 移除但留在資料庫裡。

後果是它永遠不會出現在抽取結果中：全語料 1,050 筆訊號裡出現 0 次。任何用它標註的
golden case 都是模型結構上不可能配對的標籤，會記成模型失分而非詞彙缺口。held-out
標註時發生過一次（d11 段 2，講者整段在談台積電廠務工程的裝機時程與金額），該筆已移除
而非改標到別的節點 —— 17 個節點裡最接近的
`Semiconductor & Advanced Packaging Equipment` 指的是設備，與無塵室、機電、水氣化
工程不是同一件事，改掛過去是為了讓案例可計分而更動標籤。

這個缺口有實際份量：`d11` 整份文件的主題就是廠務工程。要決定的是產品問題而非評估問題
—— 圖要不要涵蓋這一層。決定前，標註不得使用第 18 個節點。

守門在 `backend/scripts/seed_holdout_cases.py`：節點不在
`ALLOWED_SUPPLY_CHAIN_NODES` 的標註行會被拒絕而不是修補。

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

## Thesis Evidence Validation

Week 7 的 thesis slice 與 extraction evaluation 是兩個相連但不同的階段：

```text
SourceDocument
-> ExtractedSignal
-> extraction evaluation checks whether the signal is correct
-> ThesisImpact maps one validated signal to one thesis assumption
-> read-time report shows evidence and missing-information states
```

Extraction evaluation 回答：

```text
模型是否從來源文字抽出正確的 company、node、signal type 與 evidence labels？
```

Thesis evidence validation 回答：

```text
這一筆 signal 對這一個 assumption 是 support、weaken、neutral，還是 unclear？
```

最小 mapping unit 固定為：

```text
one InvestmentThesis
+ one ThesisAssumption
+ one ExtractedSignal
-> one ThesisImpact
```

LLM 只能產生 thesis-relative mapping 欄位：

```text
impact
impact_weight
reason
confidence_level
```

`thesis_id`、`assumption_id`、`signal_id` 由應用程式指定；
`graph_distance` 由供應鏈 graph 計算，不能交給 LLM 自由填寫。
所有 LLM enum output 都必須經 Pydantic 驗證。

目前 MVP 的 `graph_distance` 語義刻意保持簡單：

```text
相同 node_id                         -> direct
兩個 nodes 之間任一方向有一條 relation -> one_hop
缺少 node_id 或沒有直接 relation        -> unclear
```

目前的 `one_hop` 是 adjacency distance，不代表已驗證的因果方向。MVP 不做
BFS、`multi_hop` traversal 或 source-backed path reconstruction；這些工作已列入
post-Week 8 roadmap。

### Read-Time Evidence State

`ThesisAssumption` 不儲存 support、weaken 或 missing status。顯示狀態由目前
連結的 `ThesisImpact` rows 即時計算：

```text
0 impacts                 -> missing_evidence
support + weaken          -> mixed_evidence
weaken only               -> challenged_by_current_evidence
support only              -> supported_by_current_evidence
neutral / unclear only    -> inconclusive_evidence
```

`missing_evidence` 表示目前沒有連結到該 assumption 的 evidence，不表示該
assumption 已被反駁。`inconclusive_evidence` 則表示已有 evidence row，但目前
無法判斷支持或削弱方向。

### Current Sample Flow

使用 deterministic mock provider 跑通目前的 sample thesis：

```bash
.venv/bin/python -m backend.scripts.seed_sample_thesis
LLM_PROVIDER=mock .venv/bin/python -m backend.scripts.map_thesis_impacts
.venv/bin/python -m backend.scripts.report_thesis_evidence
```

目前 sample 將一筆 TSMC advanced-packaging capacity-expansion signal 映射到
「TSMC continues expanding advanced packaging capacity」assumption。其他沒有
`ThesisImpact` 的 assumptions 顯示為 `missing_evidence`。

這個 sample 證明 end-to-end persistence、Pydantic validation、graph-distance
calculation 與 read-time reporting 可以運作，但它不是 quantitative thesis-mapping
benchmark。正式比較 mapping prompt 或模型之前，仍需建立獨立且人工標註的
representative cases。

系統不會把各 assumptions 的狀態合成整體 thesis verdict，也不會輸出 buy/sell
建議。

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
