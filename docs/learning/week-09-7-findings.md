# Week 9.7 — Rebuild Findings

> 每個 unit 完成時記錄：量到什麼、改了什麼設計、以及與 spike 的差異歸因。
> 計畫見 `week-09-7.md`，spike 的參考數字見 `week-09-takeaways.md`。

## Unit 0 — 資料模型與 prompt 版本化（完成 2026-08-12）

```text
migration c3a5f81b6e42   evaluation_cases 加 case_set 與 split 兩個欄位
app/ai/prompts/rendering.py              template 渲染與佔位符驗證
app/ai/prompts/extract_signal.py         template 成為單一產物
tests/test_prompt_rendering.py           7 個測試
```

**比 spike 多的**：`split` 欄位。spike 只有 `case_set`，所以 extraction 無法保留
held-out，48% 是 in-sample。

**受控詞彙寫死在 template 裡**，不做成渲染時填入的佔位符。詞彙改動會改變模型
可輸出的範圍；若從資料庫填入，改動會在沒有新 PromptVersion 的情況下悄悄生效。

**過程中的自傷 bug，值得記住**：重組 template 時以
`s.index("<allowed_supply_chain_nodes>")` 當切點，但該字串**第一次出現是在規則行
內**（`- supply_chain_node 優先使用 <allowed_supply_chain_nodes> 中的...`），
於是後面 8 條規則被整批截掉 —— 包含 evidence_text 必須逐字複製、不可改全形標點。

那幾條是 bullet 1「verbatim substring 自動拒絕」的基礎，而**截掉不會報任何錯**：
抽取照樣跑，只是模型不再被要求逐字引用，grounding 拒絕率會暴增。
`tests/test_prompt_rendering.py` 現在釘住那四條規則。

## Unit 1 — BM25 與 RRF（完成 2026-08-12）

```text
app/rag/lexical.py        BM25Index + reciprocal_rank_fusion
tests/test_lexical.py     13 個測試
```

三個設計理由（從 code 讀不出來的部分）：

```text
中文用字元 bigram 而非 jieba
  jieba 會把沒見過的產品名切錯，而這個語料充滿新名詞；
  Postgres 的 CJK parser 不在 pgvector image 裡。
  英數 token 保持完整是 BM25 的全部價值所在（1-gamma、EMIB-T）。
  副作用：tokenizer 本來就吃英文，加英文語料不需改。

單一中文字不索引
  常見字幾乎每個 chunk 都有，會把 idf 分佈壓平。

RRF 而非加權平均
  cosine 在 [-1,1]、BM25 無上界且隨語料變，加權需要一個隨語料而變的權重，
  那是隱藏參數。RRF 只讀名次。代價是丟掉分數差距。
  預設 k=60 站在「共識」那一側 —— 測試以順序翻轉的案例釘住這個性質。
```

## Unit 2 — retrieval 評測集與 recall@k（完成 2026-08-12）

```text
scripts/retrieval_eval_set.py   51 題（dev 34 / test 17），含 provenance 欄位
scripts/run_retrieval_eval.py   量測
app/rag/retrieval.py            拆出 search_document_chunks_by_embedding
app/rag/embeddings.py           加 embed_texts 批次
tests/test_embeddings.py        加 4 個批次測試
```

### 量測結果

```text
config           dev(34)   test(17)
dense             0.799     0.833
dense_inmemory    0.799     0.833     ← 與 dense 完全相同

corpus            20 documents / 156 chunks
query_api_calls   0（快取命中）
hit_rate          test 1.000
分題型(test)      semantic 0.900  lexical 0.857  cross_document 0.733
```

### dev 從 spike 的 0.826 變成 0.799 —— 組成改變，非退步

```text
spike dev(22)   0.8258
spike test(12)  0.7500
加權合併 34 題   0.7990   誤差 0.00e+00
本輪 dev(34)    0.7990
```

spike 的 test 12 題本輪降級為 dev（見下），所以 dev 是那兩組的合併。

### split 依「誰寫的問句」劃分，不是隨機

```text
dev  34 題  corpus_derived —— 我出的，且 spike 已量過、結果已知
test 17 題  user 5 + persona_civil_servant 5 + persona_civil_engineer 4
                  + persona_software_engineer 3
```

`provenance` 是資料模型的欄位，並有斷言強制：dev 必須是 `corpus_derived`、
test 必須不是。以後想把讀過語料才寫的題目塞進 test 會直接失敗。

**問句原文保留**，包含語料答不出的部分與一個錯字（U2 寫「楊博」）。真實輸入帶著
這些雜訊，移除會讓評測比現實容易。

### 意外：乾淨題目沒有比較難

```text
dev  (讀過語料的人出的)  0.799
test (不知道語料內容的人出的)  0.833
```

原本預期 test 會明顯較低（沒有沿用語料詞彙的優勢）。實測反而略高。
兩個可能解釋尚未分辨：語料只有 20 份所以怎麼出題都容易中；或「沿用語料詞彙」
的優勢本來就不大。**要等 BM25 上線才能分辨** —— 若 BM25 在 dev 的增益明顯大於
test，是前者。

### 評測改走產品的 SQL

原本評測在 Python 重算 cosine，等於量一個重新實作的檢索器而不是產品。
`retrieval.py` 因此拆成兩層：

```text
search_document_chunks_pgvector(db, query, provider, top_k)     產品呼叫
search_document_chunks_by_embedding(db, query_embedding, top_k)  同一段 SQL
```

評測走下層，快取只負責提供向量，排序由 pgvector 的 `<=>` 執行。

`dense_inmemory` 保留為**診斷用 config**，因為 Unit 3 的變體向量若存在 JSON 檔
就不在資料庫、pgvector 搜不到，只能走 Python。兩者在 dev 與 test 上完全相同，
所以 Python 路徑是經過驗證的替代品。

### 仍與產品不同的三處

```text
1. 沒有 graph 展開
   產品先把公司上下游名稱附加到問句才 embed，評測用原始問句。
   Unit 3 的 --graph config 補。
   → Unit 2 的數字定位是「不含 graph 展開的產品檢索」，不是「產品的表現」。

2. 批次 embed 與單筆 embed 的向量不完全相同
   驗證於 2026-08-12，取一題比較：
     cosine 相似度 0.99994432，逐元素最大差 1.1e-03
     但 top-5 chunk_ids 與涵蓋文件完全相同（連順序都一樣）
     原因：擾動遠小於 chunk 間的分數間距（top1→top5 差約 0.016）
   結論是「在當前語料上不影響 recall@5」，不是「原理上不會影響」。
   若哪天兩個 chunk 分數差小於 1e-3，排序可能翻轉。此驗證未做成自動測試
   （需要真實 API 與資料庫），語料規模明顯變化時應手動重跑。

3. 評測到檢索為止，不做引用編號與回答生成
   刻意的：Unit 2 量檢索，不量回答品質。
```

### 待決定：變體向量該放哪（影響 Unit 3）

```text
(B) JSON 檔（spike 做法）  不需 migration，但變體評測走 Python 路徑，
                          且需要維持一致性證明
(C) document_chunk_variants 表   一個 migration，變體也走 pgvector，
                          評測全程單一路徑，不需一致性證明
                          spike 產的兩個 JSON 可直接匯入，不用重新 embed
```

傾向 (C)：消掉「兩條檢索路徑」與「每次都要證明它們一致」這一整類問題。

## 尚未執行

```text
Unit 3  消融（title / clean / bm25 / hybrid / +graph）
Unit 4  20 筆 extraction golden cases
Unit 5  citation coverage 與 grounding pass rate
Unit 6  dump / replay 與 mapping-mode
Unit 7  entity resolution
Unit 8  prompt v2（第一個要花 API 的）
Unit 9  extraction 的 held-out split
Unit 10 收斂與合併回 main
```

## 帶到履歷之外的收穫

```text
評測集的作者如果知道語料內容，就無法用它來發現語料缺口。
使用者自己出的 5 題在半小時內撈出兩個結構性缺口
（記憶體只有國際原廠視角、語料只有單一時間切片所以答不出「什麼變了」），
而我出的 34 題永遠不會發現 —— 因為我只寫我確認有答案的題目。
```
