# Week 9.5 / 9.6 Takeaways

> 兩輪 spike 的精華。實作已丟棄，程式碼保存在
> `feat/week-9-5-evaluation-track` 供對照，但**不要直接複製** —— 其中有四個
> 已知的設計錯誤，`week-09-7.md` 的重做計畫已把修正前置。
>
> 標註資料現在住在 `backend/scripts/seed_golden_cases.py`（extraction）與
> `backend/scripts/retrieval_eval_set.py`（retrieval）。兩者都是可執行的：
> anchor 斷言、名稱解析、切分組成檢查都在載入時執行，所以標籤無法安靜地
> 與語料脫節。要沿用，不要重標。

## 1. 量到的數字

### Extraction（20 golden cases，3 次重複，claude-sonnet-5）

```text
                                   3 次觀測          平均     全距
A  prompt v1.1 + exact match      20/15/15%        16.7%   15-20%
B  prompt v1.1 + entity resolution 20/15/15%        16.7%   15-20%
C  prompt v2   + entity resolution 50/50/45%        48.3%   45-50%

citation_coverage    A 0.533 -> B 0.783 -> C 0.833
grounding_pass_rate  全程 1.000（23-30 個產出 signal 引文逐字全對，零改寫）

欄位平均              A      B      C
company             0.53   0.78   0.83
node                0.53   0.78   0.83
evidence_level      0.43   0.43   0.65
evidence_directness 0.43   0.68   0.82
sentiment           0.45   0.68   0.77
salience            0.37   0.57   0.72
signal_type         0.42   0.65   0.73
```

`exact match` = 七個欄位全對。這是絕對值偏低的唯一原因，與語料規模無關。

### Retrieval（34 題，dev 22 / test 12，document-level recall@5）

```text
config                          dev(22)   test(12)
dense    現行索引                  0.826     0.750
title    + chunk 前綴文件標題        0.848     0.792
clean    + 移除定錨警語樣板           0.788     0.833
bm25     純詞彙比對                0.962     0.917   <- test 最佳
hybrid   RRF(dense_clean, bm25)   0.939     0.875
dense + graph 展開                0.826     0.750   <- 與不展開完全相同
hybrid + graph 展開               0.939     0.875   <- 完全相同
```

## 2. 三個「以為有用、實測為 0」

```text
entity resolution   exact match 貢獻 0
                    它讓 signal 配對得上（fail 9->4、coverage +25pp），
                    但其他欄位仍然錯，case 停在 partial。
                    修的是「配對」不是「標註品質」。

移除警語樣板         三次量測方向不一致（-5pp / +4pp / -6pp），是雜訊。
                    原因是移除段落會改變 chunk 邊界（156->154），
                    測到的是 re-chunking 擾動而非樣板效果。

graph 展開          recall 貢獻 0。34 題只有 5 題、test 12 題只有 1 題
                    會被 detect_company_from_question 認出公司，
                    展開機制幾乎不啟動。
```

**共同教訓：元件存在不等於元件有貢獻。** 沒有消融就寫進履歷，等於在賭。
這三個如果沒量，都會被當成功勞寫上去。

## 3. 兩個真正有效的改動

```text
chunk 前綴文件標題    test +4.2pp，dev +2.2pp，兩邊同向
                    根因：chunk 內容是 raw_text 的原始切片，
                    文件標題從未進入向量空間。
                    有一題問句幾乎就是文件標題，dense 卻 recall 0.00。
                    這是索引缺陷，不是演算法問題 —— 應直接進產品管線。

BM25 詞彙檢索        dense 0.750 -> bm25 0.917（test）
                    中文 dense embedding 對字母數字代號不敏感
                    （1-gamma、EMIB-T、SCA/RPO），BM25 剛好相反。
                    分詞：英數 token 保持完整，中文走字元 bigram。
                    副作用是這個 tokenizer 本來就能吃英文。
```

`hybrid` 兩個 split 都輸給純 BM25（0.875 vs 0.917、0.939 vs 0.962）。
RRF 買到的是跨題型的穩定性，不是更高的平均值。

## 4. held-out split 買到了什麼

```text
dev -> test 每個設定都掉 2~8pp
  bm25    0.962 -> 0.917
  hybrid  0.939 -> 0.875
  title   0.848 -> 0.792
```

沒切 test 的話履歷會寫 0.95，實際可外推的是 0.88。
**那 5~6pp 就是 in-sample 灌水的實際大小**，也是面試「你怎麼知道沒 overfit」
唯一能拿出來的證據。

Extraction 那側**沒有** held-out split，所以 48% 是 in-sample。這是已知缺口。

## 5. 值得保留的技術做法

```text
段落索引 + anchor 定義 golden case
  input_text 以 (source_document_id, paragraph_index) 從 raw_text 切出，
  並斷言該段落含指定 anchor。中文全形標點手打極易出錯，而 grounding
  是逐字比對。語料變動時腳本明確報錯，不會默默寫入錯誤資料。

oracle 天花板驗證
  花任何 API 費用之前，先產一份「完美預言者」dump（每個 group 輸出與
  golden 完全相符、引文逐字取自原文），然後 replay。
  結果必須是滿分；拿不到滿分代表評分邏輯有 bug，之後所有真實數字
  都會被系統性低估。實測拿到 20/20 與 citation_coverage 1.000。

抽取與評分解耦（dump / replay）
  dump 存未經 grounding/dedupe 的原始 LLM 輸出。好處：同一次抽取可用
  不同 mapping 實作評分兩次、改評分邏輯不必再付 API 費用、
  dump 以 (source_document_id, input_text) 為鍵所以跨資料庫還原仍有效。
  代價：機制不小，而它讓 B-A 精確量到的值是 0。此規模的專案可以省。

變體索引存成快取檔案，不覆寫 document_chunks
  否則量過的 baseline 在第一次改動後就永久消失。
```

## 6. 五個踩過的坑

```text
(1) prompt 與 mapping 寫死在 code，baseline 改一次就永久消失
    重複量測時才發現 extract_signal.py 已改成 v2、graph_mapping.py 已含
    正規化，「v1.1 + exact match」在兩個維度上都不可重現，只能 git checkout
    舊檔案，並產生一筆標籤錯誤的 run。
    -> 凡是會影響評測結果的東西都必須是可由參數選擇的版本。

(2) prompt v2 一次改五件事
    白名單、三組判準、補節點全部一起上，+31.7pp 無法拆解貢獻，
    而且事後發現白名單與 entity resolution 冗餘（company_accuracy 沒動）。
    -> 逐項加入並各量一次，或至少把「擴充受控詞彙」單獨成一版。

(3) 擴充 allowed node 清單造成回歸
    補上第 18 個節點後，一筆原本 partial 的 case 變 fail，
    因為模型改選了更精確的新節點。
    -> 受控詞彙的增刪等同改變 prompt 語義，必須視為版本變更並重新量測。

(4) 樣板移除實驗設計錯誤
    移除段落會改變 chunk 邊界，混淆因子在跑之前就該想到。
    -> 要驗證文字內容的影響，必須固定 chunk 邊界只置換文字。

(5) 診斷順序錯誤，浪費 40 分鐘
    Voyage 卡住時先猜網路、DNS、輸出緩衝，答案其實寫在 429 的回應內文裡。
    -> 先讀錯誤訊息全文，再開始推測。
```

## 7. 環境限制

```text
Voyage 帳號未綁付款方式 -> 免費層 3 RPM / 10K TPM
  逐筆呼叫 156 chunk 需 52 分鐘以上，多數時間在 retry backoff
  批次 4 段 + 每 22 秒 1 次請求 -> 約 14 分鐘／變體
  任何需要重新 embed 語料的工作都受此上限支配
  綁付款方式即可解除，免費額度（voyage-3 系列 2 億 tokens）仍適用

Claude 自 08bd777 移除 temperature 後跑預設 sampling
  同一 prompt 兩次結果不保證相同，n=20 時翻一筆就是 5pp
  6 次真實 run 中 3 次遇到 tool input 被序列化成字串
  （合法 JSON 陣列後面多一個 }），與 prompt 長度無關，是抽樣層行為
  -> 用 json.JSONDecoder().raw_decode() 解析第一個完整值、忽略殘料

.env 是 import backend/app/core/database.py 的副作用載入的
  只 import rag.embeddings 的腳本會靜默拿到 MockEmbeddingProvider
  provider 選擇取決於 import 順序，這是隱藏地雷
```

## 8. 不可違反的方法論規則

```text
1. 標註在量測前凍結，不得看過系統輸出後修改。
2. 一個 delta 只能有一個變因。
3. 主指標在跑第一次之前宣告，不得事後改選定義。
4. alias / 標籤不可從模型輸出反推，否則是在測試集上調參。
5. test split 只量一次；若因故重量，必須記錄重量次數。
6. 若某個改動沒有提升，據實記錄並改寫履歷，
   不得調整標註、重挑 case 或放寬指標定義來製造提升。
```

規則 6 實際被觸發過三次（見 §2），每一次都照實記錄了。
