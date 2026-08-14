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

## Unit 3 — 消融：variant 索引、tokenizer、融合（完成 2026-08-12）

### 最終量測（test split 34 題，解析度 2.9pp／題）

```text
config                       dev    test  vs dense   題數  文件/題
dense                     0.7990  0.7598   +0.0pp   +0.0    3.03
title                     0.8284  0.8284   +6.9pp   +2.3    2.82
clean_fixed               0.7990  0.7745   +1.5pp   +0.5    3.00
bm25 × bigram             0.9412  0.6373  -12.3pp   -4.2    3.15
bm25 × jieba              0.9559  0.7255   -3.4pp   -1.2    3.24
hybrid × bigram           0.9020  0.7157   -4.4pp   -1.5    2.94
hybrid × jieba            0.9167  0.7990   +3.9pp   +1.3    3.09
title_hybrid × bigram     0.9167  0.7696   +1.0pp   +0.3    2.65
title_hybrid × jieba      0.9314  0.8873  +12.7pp   +4.3    2.74
```

結論：`title_hybrid × jieba`，76% → 89%。兩個機制獨立且可疊加
（title 單獨 +6.9、hybrid 單獨 +3.9、合併 +12.7，差 0.6 題在解析度內）。
它每題回傳 2.74 個文件，比 dense 的 3.03 少，所以不是靠多回文件取勝。

### 兩個 bug，都產出「合理的數字」而不是錯誤

第一版量出 `hybrid` 0.8088、`title_hybrid` 0.9118，並據此下了兩次相反的結論。
兩個數字都是錯的，原因是融合路徑有兩個獨立缺陷：

```text
1. top_k 計數不一致
   融合方收集到「top_k 個文件」才停，非融合方只取「top_k 個 chunk」再去重。
   實測 5.0 vs 3.0 個文件／題。文件級 recall 隨回傳文件數上升，
   所以量到的優勢在計數方式，不在檢索器。

2. RRF 的 key 空間互斥
   lexical 用 -(position+1)，dense 用 chunk_id。同一個 chunk 進入融合時
   變成兩個項目，倒數名次永不相加。RRF 的唯一價值就是獎勵「兩邊都認同」，
   所以它退化成交錯合併 —— 而交錯合併看起來仍然像一個排序。
   實測 dense top20 與 lexical top20 有 7 個 chunk 重疊，全部沒有累加。
```

第二個的註解原文是 `map them into the same id space by using a distinct
negative key per row` —— 句子本身自我矛盾，每列一個獨立 key 正好就不是
同一個 id 空間。註解寫出了意圖，程式做了相反的事，而兩者都沒有人檢查。

發現途徑不是測試失敗，是健全性檢查：`title_hybrid` 每題只回 2.74 個文件卻
分數最高，與「融合回更多文件」矛盾，追下去才看到 key。

修法與防護：
```text
backend/app/rag/hybrid.py     融合抽成純函式，兩個 bug 才有測試可寫
                              （原本內嵌在 harness，測試需要資料庫）
fuse_to_documents             top_k 數 chunk；ranking 出現 document_of 沒有的
                              id 就拋錯，這是 key 空間錯誤的落網點
shared_chunk_count            每次評測回報「兩邊共同的 chunk 數」。
                              修正前這個值會是 0.00，bug 會當場可見；
                              現在是 8.56
backend/tests/test_hybrid.py  5 個回歸測試
```

### dev 對 lexical 系列系統性誤導

```text
              dev     test    差
bm25×bigram  0.9412  0.6373  -30.4pp
bm25×jieba   0.9559  0.7255  -23.0pp
```

dev 問句是我讀完語料後寫的，中位數 20 字／13 token；test 問句由未讀語料的人
寫成，中位數 50 字／39 token。BM25 是逐 term 計分，所以與語料同文體、且短的
問句對它極為有利。dev 的 0.94 不是 BM25 的能力，是題目替它量身訂做的結果。

推論：**dev 在這個問題上結構性地無法做決定** —— 它沒有口語題目，
所以「口語處理修好了沒」在 dev 上永遠是平的（三個 tokenizer 的 dev 分數
落在 0.9412 / 0.9412 / 0.9559，全在解析度內）。

### tokenizer：口語問句讓虛詞取得高權重

單題拆解（P3，BM25 撈到無關的 d17）：

```text
推高 d17 的 term        idf×tf
  '還是'                 7.84   ← 最高，一個連接詞
  '達電'                 6.70
  '台達'                 5.61
  '電這'                 4.14   ← 跨詞邊界垃圾（台達"電" + "這"兩家）
  '有沒'                 4.14
  '沒有'                 3.41
  '的是'                 1.99
```

而全語料唯一大量出現口語的地方是 d17 的 Q&A 段落，所以它一次命中多個虛詞。

`'有沒'` 與 `'那種'` 的 idf 是 4.140（2/156 chunks），高於真正的主題詞
`'水冷'`／`'風扇'` 的 3.552（4/156）—— 正式文體語料讓口語詞看起來稀有。

三種 tokenizer 的 token 數：
```text
              dev 平均  test 平均
bigram          12.9      39.0
bigram_filtered 11.9      37.3   ← 只少 4%
jieba            5.3      12.5   ← 少 68%
```

`bigram_filtered` 效果小的原因：停用詞表是「詞」表，拿去比對「bigram」時，
`電這`／`告裡`／`責的`／`有沒`／`的是` 都不是詞典裡的詞，濾不掉。
實際只有 `還是` 被濾掉。跨詞邊界垃圾只有分詞能清。

### 依賴決策：先反對後同意，因為前一次的量測是錯的

```text
有 bug 的版本   title_hybrid  bigram 0.8971 → jieba 0.9118   +0.5 題  → 不值
修正後          title_hybrid  bigram 0.7696 → jieba 0.8873   +4.0 題  → 值得
```

jieba 的成本量測：41MB 套件、+80MB 記憶體、首次載入 278ms、
`cut` 0.06ms／查詢。`posseg` 28.90ms（慢 480 倍）且標錯
（`沒有`→動詞、`水冷`→人名），依量測淘汰。

### 停用詞表的來源紀律

生態系裡沒有現成的繁中停用詞表：

```text
jieba 內建停用詞    只有英文 31 個
jieba idf.txt       270,132 詞但純簡體（還是／沒有／那種 全部未收錄）
stopwordsiso zh     794 詞，含繁體字的詞條 0 個
```

做法：`stopwordsiso` zh 經 OpenCC `s2twp` 轉繁，一次性產生靜態檔簽進 repo
（`backend/scripts/build_stopwords.py`）。兩個套件都只在 build-time，
runtime 只讀檔。

理由不是省依賴，是**排除我挑詞的可能**。停用詞表決定 BM25 能對哪些 term
計分，若它是我看著「撈錯文件的題目」組出來的，就是對那些題目擬合。
機械轉換沒有逐詞決策，所以任何已觀察到的失敗都無法影響表的內容。

轉換後覆蓋 `還是`（最大元凶）、`這`、`它們`、`各自`；未覆蓋 `沒有`、`那種`。
未誤殺 `水冷`／`風扇`／`載板`／`有機`／`報告`／`負責`。

### 誠實記錄：test 已不是純 held-out

這一輪在 test 上跑了 20 次以上，而且兩個 bug 都是從 test 結果的異常發現的。
標註應為：「診斷與除錯使用了 test；最終配置未針對個別題目調整；
停用詞表與分詞器均來自外部來源」。若要一個乾淨數字，需要另產一批題目。

spike 的 75% → 88% 是在兩個 bug 都存在時量的，無效。修正後的正確數字
是 76% → 89%，數值巧合地接近，但來源完全不同。

## Unit 3b — 獨立審查後的重做與乾淨 held-out（完成 2026-08-12）

### 為什麼要重做

Unit 3 的結論交給獨立審查，複現了全部數字並確認兩個 bug 已修，但抓到三個更上層的問題：

```text
1. 贏家是在 test 上挑出來的（12 個配置的 argmax）。
   照本專案自己宣告的協定（dev 決定、test 只量一次）執行會選到
   bm25 × jieba —— 它在 test 上是 0.7255，低於基準 3.4pp。
   dev 與 test 的提升幅度相關係數 −0.40（反相關）。
   重跑該協定的期望提升是 −2.8pp，74% 機率沒有提升。

2. 融合配置吃 top_k × 4 的候選深度，dense 沒有。
   在同等深度 5 之下 title_hybrid 是 0.8235，低於 title 單獨的 0.8284。
   +12.7pp 裡有 +6.4pp 來自更寬的候選池，不是來自 BM25。
   所以「兩個機制可疊加」當時沒有被證實。

3. 「recall 上升」過度解讀。
   至少撈到一個正確來源的比例在 test 上是 94.1% → 94.1%，
   而且失敗的是同樣兩題。全部提升都在「expected 有兩份文件的題目
   從撈到一份變成兩份」。
```

另外兩個文件與程式不符之處，與 RRF 那行註解同一類：`hybrid.py` 的防護抓不到
它要抓的 bug（`document_of` 是用 ranking 本身填的，退回舊寫法時每個 key
都自我一致），而 `retrieval_eval_set.py` 的 docstring 寫著
「`provenance` is enforced, not advisory」但全程式庫沒有任何 enforcement。
兩者都已補上（`_check()`、`shared_chunk_count` 改為 assert）。

### 審查建議的修法量測後被否決

審查指出 `len(word) > 1` 丟掉 17.2% 的中文字，包含 `製`、`程`、`廠` ——
jieba 用簡體詞典把 `先進製程` 切成 先/進/製/程，四個字全滅，語料的核心術語
對檢索沒有貢獻。加了 `jieba_recovered`（連續單字改用 bigram 補回）實測：

```text
                                 dev      test
bm25 × jieba                   0.9559   0.7255
bm25 × jieba_recovered         0.9559   0.6471   -7.8pp
title_hybrid × jieba           0.9314   0.8873
title_hybrid × jieba_recovered 0.9314   0.8431   -4.4pp
```

原因是那條規則在做兩件事：丟掉 `製`、`程`（審查抓到的損失，影響少數題目），
也丟掉 `的`、`是`、`裡`、`有` 這類殘留單字（影響大量口語題目）。恢復前者
會重新產生 `的是`、`裡有` 這些 jieba 原本消除的跨詞邊界垃圾。兩個效應不對稱，
粗糙的規則贏。診斷正確，修法更差 —— 保留 `jieba`，`jieba_recovered` 留在
harness 裡作為已量測的否決記錄。

### 乾淨的 held-out：30 題，兩個配置，一次

程序：三個角色（退休公務員／退休土木工程師／軟體工程師）在**沒有工具**、
只知道公司清單與供應鏈範圍的條件下各寫 14 題，共 42 題。全部 `tool_uses: 0`。
剔除與既有題目 Jaccard > 0.20 的 2 題，其餘以**全語料窮盡字串搜尋**（不是用
被評測的檢索器）找候選文件，再讀原文逐題判斷，保留 30 題有明確出處的。
每題都記錄了佐證段落，寫在 `rationale`。

配置在看到任何 holdout 數字**之前**就選定，依據是合併後的 68 題開發集
（`title_hybrid × jieba` +13.0pp，次佳 +7.8pp）。三個指標也預先宣告。

```text
                        dense    title_hybrid × jieba    差
macro recall@5          0.6667        0.7667          +10.0pp
micro recall@5          0.6364        0.7727          +13.6pp
hit rate                0.8333        0.8667           +3.3pp
文件/題                  2.50          2.37            贏家回傳更少

cross_document          0.5714        0.7857          +21.4pp  ← 提升全在這裡
lexical                 0.8750        0.8750            0.0
semantic                0.6250        0.6250            0.0
```

統計：bootstrap 95% CI `[+1.67, +20.00]pp`（排除 0），留一法
`[+6.90, +10.34]pp`，配對符號翻轉 p = 0.0622。

**逐題：改善 5 題、退步 0 題、不變 25 題。**

p 值要正確解讀：恰好 5 題變動且方向一致時，雙尾符號檢定的**最小可能值**是
2 × 0.5⁵ = 0.0625。所以 0.0622 不是「可能是雜訊」，而是「可用資訊只有 5 題，
而這 5 題全部同向」。方向明確，樣本小。

五題全是融合撈出了第二份來源：H13 補上 d15、H16 補上 d9、H21 補上 d7、
H26 補上 d9、H03 同時補上 d24 與 d12。與 by_query_type 的分布一致。

### 三個數字的來歷對照

```text
75% → 90%    最初履歷草稿，未量測，虛構
75% → 88%    spike，在兩個融合 bug 都存在時量的，且題目由讀過語料的人所出
76% → 89%    bug 修正後，但 12 個配置全部量在 test 上，贏家是它自己的 argmax
67% → 77%    30 題盲寫 held-out，配置預先選定，兩個配置各量一次  ← 可寫的數字
```

絕對值比前一版低，是因為 holdout 題目由完全不知道語料內容的人所寫，比較難。
這正是它值得寫的原因。
## Unit 3c — 上線（完成 2026-08-12）

三步：索引寫入標題、重新 embed、Ask 走融合。

```text
document_chunks.indexed_text   新欄位。content 保持原文切片（引用引的是它），
                               indexed_text 帶標題，embedding 與 BM25 都讀它。
                               沒有把標題塞進 content 的兩個理由：回答脈絡
                               已經另外帶 title 欄位會重複，而 content 是
                               引用引述的文字，不該含原文沒有的東西。
backend/app/rag/lexical_index.py  BM25 索引移進 app，harness 改為 import。
                               產品與評測共用同一份，否則兩邊會再次漂移。
指紋失效                        (count, max_id, sum(length))。只用 count+max_id
                               抓不到「原地改寫」—— 而 backfill 做的正是原地改寫。
backfill_indexed_text.py       一份文件一次 commit，所以任何時刻都有一部分
                               文件在新索引、一部分在舊索引，檢索全程可用；
                               indexed_text IS NULL 本身就是續跑標記。
                               156 chunks / 16.1 分鐘。
```

### 驗證：產品路徑與被量測的配置完全相同

```text
baseline_pre_title × bigram   0.6667   micro 0.6364   2.50 docs
dense × bigram                0.6833   micro 0.6591   2.20 docs
title_hybrid × jieba          0.7667   micro 0.7727   2.37 docs   ← 對變體表量
hybrid × jieba                0.7667   micro 0.7727   2.37 docs   ← 對正式表量
```

三個指標一致，所以上線落地的就是被量的那個東西。上線前先把舊的
`document_chunks` 複製成 `baseline_pre_title` 變體（向量已存在，零 API 成本），
所以履歷寫的 67% 基準在重新 embed 之後仍然可重現 —— 已驗證。

### 上線順帶量到的分解，結論與開發集相反

驗證必須量「只有標題索引」這個中間狀態，因此 holdout 上多了一個配置。
這不是配置選擇（配置早已選定並上線），是事後分解，但仍須記錄。

```text                        holdout                 開發集（34 題）
標題索引            +1.7pp（0.5 題，雜訊內）      +6.9pp（2.3 題）
融合                +8.3pp（2.5 題）              其餘
```

只有 H03 一題因為標題索引而改變（0.00 → 0.50）。**在盲寫題目上，融合做了幾乎
全部的工作，標題索引落在雜訊內** —— 與開發集的權重完全相反。這是 dev 與 holdout
第三次在「哪個元件重要」上分歧（前兩次是 BM25 的 tokenizer 與 argmax 選擇）。

履歷詞條不受影響（它只宣稱總體 67% → 77%），但面試答案要改：不能說
「標題索引是主要來源」。

## Unit 5 — citation coverage、grounding pass rate，與 prompt v1.2 → v1.7（完成 2026-08-14）

### 兩個指標把三種失敗分開

原本只有 pass / partial / fail，而「不通過」有三種完全不同的成因。補上：

```text
citation_coverage    (pass + partial) / 全部 —— 模型至少找到了這個訊號
exact_match_rate     pass / 全部 —— 而且七欄位全對
grounding_pass_rate  通過逐字比對的 / 模型產出的全部
```

分開之後才看得出瓶頸在哪一層。這次的答案是：coverage 高（找得到）、grounding 零拒絕
（不編造），問題全在中間的標籤層 —— 而那是最容易修的一層。

per-field accuracy 的分母是「全部案例」而非「配對到的案例」，所以任一欄位的準確率
不可能超過 coverage。讀到某欄位很低時，比對 coverage 就能分辨是「沒找到」還是「標錯」。

### 評分讀錯來源，安靜地錯了 25 個百分點

第一版評分讀 `extracted_signals`（產品的去重後表格），得到 coverage 0.55。
改讀 run 的逐段紀錄（`raw_output.segments[].grounded`）之後是 0.80。

```text
產品需要   一份文件裡同一個 (company, node, signal_type) 只留一筆
評測需要   看那一段抽出了什麼

d22 段9   模型抽出 golden case 期望的全部三筆
          但跨段去重時輸給別段的同鍵訊號
          → 在表裡看起來像「什麼都沒抽到」
```

0.55 那個數字沒有任何地方會報錯。這就是 dump / replay 不是工程整潔而是評測正確性前提
的原因：**產品的儲存形式與評測需要的形式不同**。

### 最大的單一損失來自「規則只寫在人看的文件裡」

```text
evidence_level_accuracy  0.25    其他六欄 0.40 - 0.55（貼近 coverage 上限）
```

`docs/evaluation.md` 寫著「不能因為 evidence text 很直接，就把 secondary source 標成
primary」，而整批語料都是定錨整理的摘要，所以應為 secondary。但**那條規則從未進入
extraction prompt**，模型看到「經營層表示」就判 primary，42% 如此。

那不是模型判斷差，是它從未被告知規則。反事實計算：若該欄全對，exact match 會從
0.10 跳到 0.60。

### prompt 迭代與四次修正

```text
v1.2   沒有 evidence_level 規則        exact 0.10  ev_level 0.25  directness 0.75
v1.3   加「文件性質」判準 + 「有標記→tertiary」
       → primary 消失，但 tertiary 過度套用（d24 整份被判 tertiary）
v1.4   加「必須有標記才可 tertiary」
       → dev 4/4 對，但寫死機構名稱與特定用語，且是為了配合標籤而寫
v1.5   改講原則，拿掉標記要求
       → 但把「摘要 ≠ 原始紀錄」那句一起刪了；模型看到標題「財報電話會議摘要」
         就判 primary，dev 2/4
v1.6   兩者並存                        exact 0.47  ev_level 0.63  directness 0.67
v1.7   加「兩欄必須獨立判斷」            exact 0.50  ev_level 0.65  directness 0.85
```

v1.4 那一步是**往評測集擬合** —— 為了讓 2 筆算對，寫了一條在新語料上會失效的規則
（機構名稱與必要字串）。使用者指出之後才改成原則性寫法，代價是那 2 筆會算錯。
方向很重要：評測是用來改進產品的，不是產品用來討好評測的。

v1.5 的回退是有用的資訊 —— 它證明「摘要不等於原始紀錄」那句在做必要工作。

### 同一個模式出現三次

```text
1  evidence_level 的語料約定只在文件裡        → 那一欄 0.25
2  我把 evidence_level 從 1 行擴到 4 行        → 相鄰的 directness 掉 8pp
3  「兩欄必須獨立判斷」也只在文件裡             → v1.7 補上，directness 0.67 → 0.85
```

第二次特別值得記：**修一個欄位的規則弄壞了另一個欄位**，因為兩者概念相鄰，而
「它們必須分開判斷」這件事只有人知道。`docs/evaluation.md` 早就寫了這句話。

### 雜訊底線：三次重複量出全距 0.05 - 0.10

`temperature` 在 `08bd777` 被移除，所以每次呼叫都是新的抽樣。v1.6 跑三次：

```text
指標                    第1次  第2次  第3次   平均   全距
exact_match_rate        0.50   0.40   0.50   0.47   0.10
citation_coverage       0.85   0.85   0.90   0.87   0.05
evidence_level          0.65   0.60   0.65   0.63   0.05
evidence_directness     0.60   0.70   0.70   0.67   0.10
```

我先前從第 1 次的 directness −15pp 推斷雜訊是 ±3 筆，那是錯的 —— 那是三次裡最極端的
一次。實際全距最大 2 筆。

所以之後的規則是：**雜訊底線量一次就好，之後單次量測即可，效果小於 2 筆才需要重複。**
連「抽出幾筆」都會浮動（d20 第一次 31 筆、第二次 30 筆）。

### schema 從「必填」改為「容忍缺漏」

d21 第一次重跑失敗：模型漏填 `salience`，Pydantic 拒絕整個 payload，**21 個段落的
抽取因為一個欄位全部被丟棄**。

`confidence_level` 與 `time_horizon` 本來就有 `unknown` 預設值，但 `sentiment`、
`evidence_level`、`evidence_directness`、`salience` 沒有 —— 明明四個 enum 都有
unknown 成員，而 prompt 明文說「無法判斷請用 unknown」。

修法兩面兼顧：

```text
tool schema   仍然要求全部欄位（REQUESTED_SIGNAL_FIELDS 把它們加回 required）
              —— 有預設值的欄位會從產生的 schema 掉出 required，
                 那等於告訴模型可以省略
解析          容忍缺漏，填入 unknown
signal_type   維持必填 —— 沒有類型的訊號不是訊號
```

### 這一輪的數字與它的限制

```text
seven-field exact match   0.10 → 0.50（v1.7 單次；v1.6 三次平均 0.47，全距 0.10）
citation coverage         0.80 → 0.90
evidence_level            0.25 → 0.65
evidence_directness       0.75 → 0.85
dev  exact 0.60 / coverage 0.80
test exact 0.40 / coverage 1.00
```

限制：

```text
20 筆 / 5 份文件      1 筆 = 5pp，只能分辨 ≥ 3 筆的效果
test 10 筆            1 筆 = 10pp，held-out 數字很脆弱
test 的 0.40 裡有 0.20  來自 d24 段落 1 的邊界案例：
                      golden 標 secondary，原則性規則判 tertiary，
                      而 docs/evaluation.md 對「研究機構自撰、文中無標記的
                      產業分析」沒有說法。這是約定的空白，不是模型的錯。
標籤來自 AI            人類覆核尚未做，所以目前是「AI 提議、未經人審」
只涵蓋 5 份文件         另外 15 份完全沒有標註
v1.7 未經重複驗證       單次 +18pp 超出雜訊全距 0.10，方向可信但非已驗證
```

### 紀律紀錄

```text
v1.3 → v1.7 的所有調整只在 dev 4 個段落上驗證
看過 test 一次：發現 v1.3 的 tertiary 過度套用（d24 三段）
              修正依據是 docs/evaluation.md 的定義，不是分數
prompt caching 已啟用，三次 pass 的實際輸入 92,691 tokens
              （不快取時理論送出 1,709,982 字）
```

## 量測憑證：哪個檔案支撐哪個數字（2026-08-14 整理）

`outputs/` 在 `.gitignore` 裡（語料原文與 API 產出不進公開 repo），所以下面的檔案
只存在本機。這一節的用途是把「文件裡引用的數字」對上「產生它的檔案」，以及標明
哪些刪掉要重新付費。

### 刪掉要重新付費

```text
outputs/eval/query-embeddings.json          1.7M  98 個評測問句的 Voyage 向量
                                                  以問句字串為鍵；改動任何問句即失效
outputs/eval/retrieval-index-title.json     2.3M  title 變體的 chunk 向量
outputs/eval/retrieval-index-clean.json     2.3M  clean_fixed 變體的 chunk 向量
outputs/eval/block-extraction-d16.json       68K  d16 逐段抽取探測，98 次 Claude 呼叫
outputs/eval/llm-segmentation.json           12K  分段 anchor 前提測試
outputs/backups/*.dump                       2.2M week-9 狀態的唯一還原點
```

### 數字對應的檔案

```text
履歷 bullet 2  source recall@5 67% → 77%
               outputs/eval/holdout-dense.json
               outputs/eval/holdout-title_hybrid-jieba.json
               outputs/eval/holdout-dense-title.json（標題單獨的分解）

檢索消融表      u3d-*.json（兩個融合 bug 修好之後的那一批；u3、u3b、u3c 已刪）
jieba_recovered 被否決  u3e-*.json

履歷 bullet 3  exact match 0.10 → 0.50
               outputs/eval/golden-v1.2.json            v1.2 基準
               outputs/eval/golden-v1.6-three-passes.json  三次重複，雜訊全距
               outputs/eval/golden-v1.7.json            v1.7 單次
```

檢索類的 JSON 理論上都能免費重跑（BM25 不需要 API，dense 用快取向量），前提是
`query-embeddings.json` 還在。抽取類的不行 —— 模型會重新抽樣，重跑得到的是新樣本
而不是同一份憑證。

### 已刪除的與理由

```text
u2-* u3-* u3b-* u3c-*     被 u3d-* 取代 —— u3d 才是 top_k 計數與 RRF key 空間
                          兩個 bug 都修好之後量的
retrieval-* 系列           spike 時期的檢索輸出，題目集與計數方式都已改變
v1.1-pass* v2-pass*        spike 時期的抽取 dump，prompt 版本已不存在於程式
oracle.json smoke-mock.json *.log   spike 雜項
golden-all.json golden-v1.6.json    與其他檔內容重複
outputs/review/*.txt       給人閱讀的審閱檔，可從資料庫幾秒重新產生
```

留下的原則：**免費可重製的就留最新一批，付費或不可重製的一律留著。**

## Unit 9 — extraction 的 held-out 量測（完成 2026-08-14）

### 順序，因為順序才是這個數字的全部價值

```text
1  抽選規則寫成程式碼並執行            select_holdout_segments.py
2  那 21 個段落被抽取（v1.2）           抽取先於標註
3  人工標註，只標 company / node / type
4  評分一次，數字凍結
5  逐筆對原文複審分歧
```

第 2 步在第 3 步之前，所以沒有任何標籤可能被調整去迎合答案。第 4 步凍結之後才做第 5 步。

### 凍結值

被量測的是 **prompt v1.2**，不是 v1.7。這一點我第一次寫錯，值得記下來為什麼會錯：
v1.3 到 v1.8 的迭代只跑過 d20-d24 這五份帶 golden case 的文件，其餘 15 份文件從全語料
抽取之後就一直停在 v1.2。held-out 的 21 個段落全部落在那 15 份裡。

也就是說履歷上「prompt v1.2 → v1.7 讓 exact match 從 10% 升到 50%」這件事，在量測
held-out 的當下只套用在語料的 5/20 份文件上。混版本的資料庫沒有任何機制會提醒這件事 ——
`current_extraction_run_ids()` 一視同仁地回傳每份文件最後一個成功的 run，不管那是哪個
prompt 版本。

重現指令（v1.2 各文件最後一個成功 run）：

```bash
.venv/bin/python -m backend.scripts.score_holdout \
  --runs 33 34 35 36 37 39 43 41 42 45 46 47 48 49 50
```

```text
21 段（12 段有訊號、9 段標「無」），18 筆案例

exact_match_rate     0.6667    12/18
triple_match_rate    0.6667    12/18   （只標三欄，與 exact 同義）
citation_coverage    0.7222    13/18
grounding_pass_rate  1.0000
9 段空段落 -> 模型產出 8 筆
```

對照 dev/test 的 triple 0.80。n=18，一筆 = 5.6pp，比例的標準誤約 ±21pp，兩個區間重疊
—— 不能宣稱真的下降。0.7222 是誠實值，不是「差不多 0.8」。

### 六筆分歧複審後：標註零錯誤

```text
S03  Tesla | null | capex_increase          模型掛上原文沒有的 CSP Capex（"CSP" 三字不在文中）
S04  Anthropic | CSP Capex | cap_expansion  模型歸給 AMD（部署機房的是 Anthropic）
S19  null | MLCC | demand_increase          模型歸給 NVIDIA（NVIDIA 是被舉例的平台）
S20  null | Power Semi | tech_transition    模型歸給文中點名的台廠，且方向相反
S03  Tesla | Advanced Node | cap_expansion  模型漏抽
S03  Tesla | null | cap_expansion           模型漏抽
```

S20 最值得記（語料原文不轉錄，只述結構）。該段是一張 PSU 功率元件用量表，主軸是技術
世代在換：低功率級以矽為主，高功率級全面導入氮化鎵。文中點名的那家台廠所在的料號，
是**跨世代都存在、沒有被換掉的那一列**，而且文中明說台廠在碳化矽與氮化鎵上著墨有限。

所以技術轉換是功率架構的，不是那家公司的。把 technology_transition 掛在該公司身上不只
是證據不足，方向是反的。

我第一次判這筆給模型（理由：公司在原文中被指名），使用者指出主體錯了。這是本次唯一
一筆我判錯而被糾正的裁決。

因為沒有標註錯誤，`0.7222` 既是凍結值也是終值，沒有往上修的空間。

### 裁決只審分歧會產生單向偏誤

只重看模型不同意的案例，模型剛好同意的標籤永遠不會被檢查，所以校正後的數字只可能往上
—— 那是上界，不是更好的估計。這次因為零錯誤所以沒有動到，但規則要先寫下來。

判準本來就寫在 `docs/evaluation.md`，而且是事前寫的：修改 expected signal 的理由必須
來自原始文字與標註準則，不能因為某個模型剛好輸出了該答案就修改。

## Unit 9b — 用 held-out 錯誤改 prompt，以及 held-out 就此用完（2026-08-14）

使用者對 S20 的那句話成為 v1.8 的規則：

```text
- company 必須是該段文字直接描述其自身狀況發生變化的一方。造成該變化的上游或下游
  另一方，以及被當作舉例、規格參照或平台範例提到的公司，都不是這個 signal 的 company。
- 若正在變化的是某個環節而不是某家公司，company 請使用 null，並以 supply_chain_node
  表示該環節。文字中出現公司名稱不足以使它成為 company。
```

寫成原則、不含語料字串 —— v1.4 就是寫死具體標記才出問題的。

取捨是明確選的：用 held-out 的錯誤改 prompt，那 21 段就變成開發集。`0.7222` 仍然為真，
但它是 **v1.7 的 held-out 值**；v1.8 沒有 held-out 數字，不假裝有。要再有一個乾淨的值
必須重抽新段落。held-out 本來就是一次性的。

### v1.8 對 dev/test：沒有實質差別，而指標差點說反話

```text
              exact    triple   coverage   produced
v1.7          0.5000   0.8000   0.9000     25
v1.8          0.5000   0.8000   0.8500     24
```

只有兩筆變動。case 15 是純重抽噪音（兩版對該段產出完全相同的訊號，只有
`evidence_level` 翻面）。case 25 才是重點，而它的成因是指標本身，記在
`docs/evaluation.md` 的 Metrics 一節：v1.8 少產一筆沒有標籤要的 `demand_increase`，
那筆原本在撐著一個從未被正確回答的 partial。

留下 v1.8 的理由不是 dev/test 的數字（那邊分不出來），是它修的三個 held-out 錯誤都是
已驗證的錯，而 `triple_match_rate` 與 `exact_match_rate` 都沒有退步 —— 沒有 v1.5 那種
過頭。

### 兩個順帶挖到的問題

```text
段落內重複     108 / 1047 = 10.3%，分布在 76 段
```

prompt 明文寫「不要重複抽取相同 company、supply_chain_node、signal_type 的 signal」，
模型 10% 的時候不遵守。產品層去重把它蓋掉，所以在畫面上看不見，但任何讀 per-segment
記錄的評估都會高估產出。`score_holdout.py` 現在與產品一致，先去重再算，false positive
從 36 降到 30。

第二個是空段落的行為。d16 段40 的末句只是列出四家台廠的名字，標明它們屬於某個技術路線
的既有供應鏈 —— 一份名單，沒有任何事件。模型從那一句掏出 4 筆 `technology_transition`，
一家一筆，佔 9 段空段落全部誤判的一半。dev/test 完全量不到這個行為，
因為那 20 筆全部來自有訊號的段落。負例佔 held-out 的 43%（9/21），是這次標註最不像
「打分數」而最像「測行為」的部分。

## Unit 9c — 全語料統一到 v1.8，以及數字變小才是進步（完成 2026-08-15）

重跑 15 份停在 v1.2 的文件，370 段全部成為 v1.8。

### 訊號數 733 -> 654

```text
                 總數   無公司名     有名但解析不到    已歸屬        無節點
v1.2 全語料      733   127 (17%)   109 (15%)      497 (68%)   66  (9%)
v1.8 全語料      654   171 (26%)    73 (11%)      410 (63%)   92 (14%)
```

減少的 79 筆有 77 筆集中在三種類型：

```text
demand_increase         153 -> 121   -32
capacity_expansion      108 ->  84   -24
technology_transition   110 ->  89   -21
其餘 15 種合計                        -2
```

這三種最容易在一份文件裡對多家公司重複出現。公司歸屬一旦消失，它們就共用
`(null, node, signal_type)` 這個鍵，被既有的文件級去重併成一筆。所以數字下降的
機制是「錯的歸屬讓重複訊號逃過去重」，修好歸屬就會少掉那些重複。

證據是「有名但解析不到」從 109 降到 73：模型少掏出 36 個掛不上圖的公司名。

### 兩個代價，都要記

```text
無節點率      9% -> 14%
段內重複    9.9% -> 12.2%
```

第二個是結構性的，跟上面同一個原因：公司變 null，段落內的訊號更容易撞上同一個鍵。

**第一個是真的退步，而且退在規則明說的方向上。** v1.8 的第二句寫著「若正在變化的是
某個環節而不是某家公司，company 請使用 null，**並以 supply_chain_node 表示該環節**」
—— 它要求節點被填上。結果節點空白率上升了五個百分點。

同一現象在 held-out 上也看得到：S19 是「被當作舉例的公司不算 company」這條規則字面
描述的情況（NVIDIA 只是被引用的平台範例），v1.8 仍然歸給 NVIDIA。

```text
修好  S03  Tesla | null | capex_increase          憑空的 CSP Capex 消失
修好  S20  null | Power Semi | tech_transition    方向反轉的歸屬修正

仍錯  S04  Anthropic | CSP Capex | cap_expansion  仍歸給 AMD
仍錯  S19  null | MLCC | demand_increase          仍歸給 NVIDIA
仍漏  S03  Tesla | Advanced Node | cap_expansion
仍漏  S03  Tesla | null | cap_expansion
```

四筆歸屬錯誤修好兩筆。聚合分數在那 21 段上從 0.6667 升到 0.7778，那 +2 個 case 就是
這兩筆，沒有別的。

**結論：模型把新規則讀成「不確定就留空」，而不是一組條件。** 規則的前半段（不要歸給
成因方、不要歸給被舉例的公司）部分生效，後半段（改用節點表示）沒有生效。寫下規則不
等於模型遵守規則，而分辨這兩件事需要逐筆看，聚合分數會把它藏起來。

### grounding 沒有變化

```text
v1.2   拒絕 3 / 1048   0.3%
v1.8   拒絕 3 / 1009   0.3%
```

bullet 1 的 verbatim substring 自動拒絕在兩個版本都成立且穩定。

### 下一步是可測的，但 held-out 已經用完

節點空白率那一項要改 prompt，而那 21 段已經用來推導 v1.8 了。要有新的盲測數字必須
重抽新段落；不重抽就只能在 dev/test 上量並標明它不是盲測。

## 尚未執行

```text
Unit 6  dump / replay 與 mapping-mode
Unit 10 收斂與合併回 main
```

### 已知待決（都不是 bug，是決定）

```text
全語料版本混雜     d20-d24 是 v1.8，其餘 15 份是 v1.7（370 段重跑約半小時 API）
廠務節點           資料庫第 18 個節點不在 prompt，docs/evaluation.md 已記
自由現金流         無對應 signal_type，docs/evaluation.md 已記
15 個 signal_type  無書面判準（含 technology_transition）
8 家公司           不在 Company 表（環宇-KY、家碩、和淞、敘豐、捷敏、SpaceX、Google、OpenAI）
d16                48/98 區塊重複，語料資料問題
```

## 帶到履歷之外的收穫

```text
評測集的作者如果知道語料內容，就無法用它來發現語料缺口。
使用者自己出的 5 題在半小時內撈出兩個結構性缺口
（記憶體只有國際原廠視角、語料只有單一時間切片所以答不出「什麼變了」），
而我出的 34 題永遠不會發現 —— 因為我只寫我確認有答案的題目。
```
