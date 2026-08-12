# Week 9.7 — Evaluation Rebuild

> **Status: Planned (2026-08-11). Not implemented.**
>
> 定位：把 Week 9.5／9.6 兩輪 spike 的成果**重做一次**，目的是學習與收斂，
> 不是探索 —— 該量的都量過了，數字見 `week-09-takeaways.md`。
>
> 這一輪的價值在於：把四個已知設計錯誤修掉，讓實作乾淨到可以合併回 `main`。
>
> ```text
> main                            week 9 基準（08bd777）
> feat/week-9-5-evaluation-track  兩輪 spike 的完整實作，僅供對照
> feat/week-9-7-evaluation-rebuild 本輪，完成後合併回 main
> ```

## 1. 帶進來的三份文件

```text
week-09-takeaways.md      兩輪的實測數字、五個坑、六條方法論規則
week-09-eval-labels.md    20 筆 extraction 標註 + 34 題 retrieval 問句
week-09-7.md              本文件，重做的順序
```

`outputs/eval/` 裡的 6 份抽取 dump 與 2 份變體索引在檔案系統上，不隨 branch
或資料庫還原消失。**只要段落與問句不改，重建 harness 後直接 replay 就能重現
全部數字，一分錢都不用再花。**

## 2. 資料庫從 week 9 狀態開始

```bash
docker exec -i ai-radar-postgres pg_restore -U ai_radar -d ai_radar --clean --if-exists \
  < outputs/backups/ai_radar_pre_week95_20260807_1918.dump
```

還原後：alembic head 回到 `d2f8a6c4b930`、`evaluation_cases` 只有 5 筆 Week 7
stub、沒有 `case_set` 欄位、`prompt_versions` 只有 v1、20 份文件與 156 chunks
維持不動。

## 3. 四個必須修掉的設計錯誤

這是本輪存在的唯一理由。spike 的 code 不要直接複製。

### 3.1 prompt 必須從 PromptVersion 渲染，不可寫死

spike 的 `build_extract_signal_prompt()` 是寫死的函式，`PromptVersion` 只是
「紀錄」不是「可重放的產物」。改過 prompt 之後無法重跑舊版本，baseline 只能
靠 `git checkout` 舊檔案 —— 這在重複量測時直接導致一筆標籤錯誤的 run。

`PromptVersion.prompt_text` 存的本來就是帶 `{{ source_text }}` 佔位符的模板，
所以 `--prompt-version-id N` 應該直接從資料庫渲染。

```text
必須成立：任意舊 prompt 版本都能在不動 code 的情況下重跑
```

### 3.2 mapping 實作必須是參數，不是寫死

同一個病的另一半。entity resolution 一上線，`v1.1 + exact match` 就不可重現。
spike 後來補了 `--mapping-mode {exact,resolved}` 才解決。**這次從第一天就要有。**

一般化的規則：**凡是會影響評測結果的東西（prompt、mapping、scoring、
chunking、受控詞彙），都必須是可由參數選擇的版本。**

### 3.3 不做 prompt 公司白名單，只做 entity resolution

實測兩者對 `company_accuracy` 是冗餘的（C 相對 B 完全沒動）。而白名單有三個
缺點：把 87 家公司寫死在 prompt 裡、與 `companies` 表之間形成新的漂移面、
處理不了白名單外的公司。

entity resolution 保留 spike 的分界：

```text
通用正規化（去代號括號、去空白、拉丁大小寫不敏感）
  -> 可解 Intel (INTC)、Broadcom (AVGO)、揚博(2493)，完全不碰測試集
  -> 不做前綴比對：台積 不得解析為 台積電
alias 表，每筆 alias 必須能以公司登記名稱或官方簡稱佐證
  -> 例如 家登精密（spike 刻意未解，使 B-A 成為保守下界）
  -> 絕不可從模型輸出反推
```

### 3.4 extraction 要有 held-out split

spike 的 48% 是 in-sample：prompt v2 是依據同一批 20 筆的失敗分析設計的。
retrieval 那側切了 dev/test，量到 5~6pp 的差距；extraction 沒切。

```text
現有 20 筆全部歸 dev（它們的失敗分析已經用過，不能充當 held-out）
新標 12-15 筆為 test，凍結後只量一次
履歷數字報 test split
```

新標的 test case 必須沿用 `week-09-eval-labels.md` 的標註準則與
`docs/evaluation.md` 的規則，段落選擇比照 spike 的段落索引 + anchor 做法。

## 4. 學習計畫（以履歷缺口排序）

排序原則（2026-08-12 修訂：API 成本不再是限制，使用者允許重跑）：

```text
1. 先補「一行 code 都沒有」的履歷主張，而不是先補容易的
2. 每個單元只引入一個新概念，且結束時有可執行的驗證
3. 磁碟上的 dump 與 query 向量仍然優先使用 —— 不是為了省錢，
   而是因為「同一份輸入重跑必須得到同樣結果」本身就是要驗證的性質
```

API 成本解除限制後，Unit 8 的岔路直接定案：**寫一版不含公司白名單的新 v2
並重跑**，不沿用 spike 的 v2 dump。理由是沿用會把已判定為冗餘的設計鎖回來，
也讓「這條 branch 能重現自己的數字」不成立。

每個單元都附「要理解的概念」。這是本輪與 spike 最大的差別：spike 是求快，
這輪的目的是弄懂為什麼這樣設計。

---

### Unit 0 — 資料模型與 prompt 版本化　`已完成`

```text
檔案  alembic/versions/c3a5f81b6e42_*.py
      app/models/evaluation.py、app/schemas/evaluation.py
      app/ai/prompts/rendering.py、app/ai/prompts/extract_signal.py
      tests/test_prompt_rendering.py
驗證  90 tests passed
成本  0
```

**要理解的概念**

- `case_set` 與 `split` 為何是兩個欄位：一個決定「屬於哪個資料集」，
  一個決定「是否被留作 held-out」。spike 只有前者，所以 48% 是 in-sample。
- 為什麼 prompt 必須能從 `PromptVersion.prompt_text` 渲染：否則版本紀錄只是
  歷史，不是可執行的產物，改過之後舊 baseline 就永久失去。
- 為什麼受控節點清單要寫死在 template 裡而不是渲染時填：
  詞彙改動會改變模型可輸出的範圍，必須強制產生新版本。

---

### Unit 1 — BM25 與 RRF　`對應 bullet 2`

```text
檔案  app/rag/lexical.py、tests/test_lexical.py
驗證  單元測試：識別碼不被切碎、含識別碼的文件排第一、
      查不到任何詞時回傳空排序
成本  0
```

**要理解的概念**

- BM25 是什麼：詞頻 × idf，加上文件長度正規化。為什麼它對
  `1-gamma`、`EMIB-T` 這類識別碼強，而 dense embedding 弱。
- 中文沒有空格，為什麼選字元 bigram 而不是引入 jieba 或改 Docker image
  裝 Postgres 的中文斷詞外掛。
- **RRF 為什麼不用加權平均**：cosine 落在 [-1,1]、BM25 無上界，
  尺度不可比；加權需要為每個語料調參，RRF 只看名次。

### Unit 2 — retrieval 評測集與 recall@k　`對應 bullet 2 的數字`

```text
檔案  scripts/retrieval_eval_set.py（資料，自 week-09-eval-labels.md 帶入）
      scripts/run_retrieval_eval.py
驗證  dense-only 在 dev 上跑得出數字；query 向量快取命中、不呼叫 API
成本  0（outputs/eval/query-embeddings.json 已有 34 題的向量）
```

**要理解的概念**

- `recall@5` 的分子分母到底是什麼，以及 **document-level 與 chunk-level 的差別**。
  主指標必須在跑第一次之前宣告，量完才挑數字高的那個報就是作弊。
- 為什麼要切 dev/test，以及 spike 實測的代價：dev→test 每個設定掉 5~6pp。
- 為什麼標註必須在實作 BM25 之前凍結。

### Unit 3 — 消融：一次一個變因　`對應 bullet 2 的因果宣稱`

```text
檔案  run_retrieval_eval.py 加 --config / --graph 參數
      變體索引由 outputs/eval/retrieval-index-{title,clean}.json 讀入
驗證  dense / title / clean / bm25 / hybrid / +graph 各跑一次（dev），
      最後 test 只跑一次
成本  0
```

**要理解的概念**

- 為什麼每個 configuration 只能比前一個多改一件事，否則 delta 無法歸因。
- **標題沒進向量空間**這個發現：chunk 內容是原文切片，
  問句重述標題卻檢索不到，那是索引缺陷不是演算法問題。
- graph 展開為何量出 0：機制存在不等於機制被觸發（34 題只有 5 題觸發）。

---

### Unit 4 — 20 筆 golden cases　`對應 bullet 3`

```text
檔案  scripts/seed_golden_cases.py（標註自 week-09-eval-labels.md §A，不重標）
驗證  重跑冪等（第二次全部 skip）；9 個 group 的 anchor 全部解析成功
成本  0
```

**要理解的概念**

- 為什麼 `input_text` 用「段落索引 + anchor 斷言」而不是手打：
  grounding 是逐字比對，一個半形逗號就讓整筆 case 失效。
- `docs/evaluation.md` 的 distinct signal rule 與 exhaustive labeling：
  漏標會讓模型抽出的合理訊號被算成 false positive。
- 為什麼刻意保留 6 筆 `company = null`。

### Unit 5 — citation coverage 與 grounding pass rate　`對應 bullet 3`

```text
檔案  app/services/evaluation_service.py
驗證  oracle dump（完美答案）replay 後必須 20/20、coverage 1.000
成本  0（outputs/eval/oracle.json 已存在）
```

**要理解的概念**

- 兩個指標量的是**不同的東西**：一個是「多少 golden case 被帶引文的 signal
  覆蓋」，另一個是「模型產出的引文有多少通過逐字檢查」。面試不可混用。
- 為什麼 coverage 的分母是 golden case 數，grounding rate 的分母會浮動。
- **oracle 天花板檢查**為何要在花任何 API 費用之前做：
  拿不到滿分代表評分邏輯有 bug，之後所有真實數字都會被系統性低估。

### Unit 6 — dump / replay 與 mapping-mode　`對應 bullet 3 的 replayable`

```text
檔案  run_evaluation.py 加 --case-set / --split / --dump / --replay /
      --mapping-mode；app/services/graph_mapping.py 加 resolve_company 參數
驗證  replay outputs/eval/v1.1-pass{1,2,3}.json，兩種 mapping mode 各一次，
      同一份 dump 重跑兩次結果必須完全相同
成本  0
```

**要理解的概念**

- 為什麼要把「抽取」與「評分」解耦：抽取要花錢且有抽樣雜訊，評分是純計算。
- **Claude 自 08bd777 移除 temperature 後跑預設 sampling**，
  同一 prompt 兩次結果不保證相同；n=20 時翻一筆就是 5pp。
- 凡是影響評測結果的東西都必須是可選參數 —— spike 在這裡踩過坑，
  entity resolution 一上線 baseline 就不可重現。

### Unit 7 — entity resolution　`解釋 bullet 3 的 coverage 提升`

```text
檔案  app/services/graph_mapping.py
驗證  Intel (INTC) / Broadcom (AVGO) / 揚博(2493) 可解；
      台積 不得解析為 台積電；家登精密 刻意不解
      replay 同一份 dump 比較 exact 與 resolved 兩種模式
成本  0
```

**要理解的概念**

- 通用正規化與 alias 表的分界，以及**為什麼 alias 不可從模型輸出反推**
  （那是在測試集上調參）。
- 為什麼不做前綴比對。
- spike 的實測結果：它對 exact match 貢獻 **0**，只把 coverage 從 0.53 拉到
  0.78。修的是「配對」不是「標註品質」。

---

### Unit 8 — prompt v2　`完成 bullet 3 的數字`　**第一個要花錢的單元**

```text
檔案  app/ai/prompts/extract_signal.py（新版 template）
      scripts/register_prompt_version.py（版本註冊守衛）
驗證  register 拒絕「同一標籤不同內容」與「同一內容兩個標籤」
      在 dev 上跑 3 次
成本  約 27 次 Claude 呼叫（3 passes × 9 groups）
```

**要理解的概念**

- **不做公司白名單**：spike 實測它與 entity resolution 冗餘
  （`company_accuracy` 完全沒動），且在 prompt 與 companies 表之間製造新的
  漂移面。
- **一次只改一件事**：spike 的 v2 一次改五件事，+31.7pp 無法拆解貢獻。
  本輪要拆成兩版分別量測。
- spike 的 +31.7pp 主要來自 `evidence_level` 判準（0.43 → 0.65），
  因為 v1.1 對該欄位一個字的說明都沒有。

### Unit 9 — extraction 的 held-out split　`修掉 in-sample 缺陷`

```text
檔案  scripts/seed_golden_cases.py 新增 12-15 筆 split="test"
驗證  test 只量一次並記錄；現有 20 筆全部維持 split="dev"
成本  約 18 次 Claude 呼叫
```

**要理解的概念**

- 為什麼現有 20 筆永久屬 dev：它們的失敗分析已經用來設計 prompt v2。
- 為什麼 test 只能量一次。
- retrieval 那側量到 5~6pp 的 in-sample 差距，extraction 這側預期類似。

### Unit 10 — 收斂

```text
更新 docs/evaluation.md、docs/rag-design.md
以 test split 的新數字更新 docs/resume-bullets.md（舊的 17%→48%、
  75%→88% 屆時失效）
標題前綴進產品索引管線 —— 唯一兩個 split 都同向的改動，不該只活在評測變體裡
合併回 main
```

---

### 進度與履歷的對應

```text
Unit 0-3 完成  -> bullet 2 完全有 code 與數字支撐（全程 0 API）
Unit 4-7 完成  -> bullet 3 的 harness、指標、A/B 數字齊備（仍 0 API）
Unit 8   完成  -> bullet 3 的 v1->v2 數字齊備
Unit 9   完成  -> 48% 從 in-sample 變成 held-out
Unit 10  完成  -> 可合併回 main
```

前七個單元可以完全靠磁碟上的 dump 與 query 向量完成。API 成本雖已解除限制，
仍優先 replay —— 因為「同一份 dump 重跑必須得到相同評分」是 harness 正確性的
直接證據，比新跑一次更有價值。

## 5. 完成標準

```text
prompt 任意版本可在不動 code 的情況下重跑
mapping 模式為參數，exact 與 resolved 皆可指定
oracle dump 拿到滿分
既有 dump 能被 replay，評分結果可重現；與 spike 的差異皆有歸因
extraction 有 dev/test 切分，test 只量過一次
retrieval 34 題消融跑得完，各 configuration 的貢獻皆已量測
標題前綴已進產品索引管線，不只存在於評測變體
docs/evaluation.md、rag-design.md、resume-bullets.md 皆以 test 數字更新
```

## 6. 誠實性約束

沿用 `week-09-takeaways.md` §8 的六條，另加一條：

```text
7. 評測設計可以改（測試集組成、指標定義、prompt 版本切分），
   數字因此與 spike 不同是可接受的 —— 但每個差異都要能歸因到具體改動，
   不得以「重跑本來就會不同」帶過。
   抽取有抽樣雜訊；replay 同一份 dump 的評分是純計算，必須可重現。
8. 重做完成後，docs/resume-bullets.md 的數字換成新量測值。
   舊的 17%->48% 與 75%->88% 屆時失效，不可繼續使用。
```

## 7. 不做的事

```text
不做 prompt 公司白名單（§3.3）
不做跨模型比較
不做 thesis mapping 的 golden cases
不擴充語料（規模限制是已知的，不在本輪解決）
不換 embedding 模型（會混淆 BM25 的貢獻）
不改 chunking 策略（會使 chunk-level 標註失效）
不改 week-09-eval-labels.md 的來源段落與 retrieval 問句
  —— outputs/eval/ 的 dump 以 input_text 為鍵，改了就全部失效。
  標籤（七個欄位的答案）與測試集組成可以改。
```

## 8. 給下一輪的提醒

Week 10（thesis narrative -> assumptions -> evidence UI）至今未實作，
是功能 MVP 唯一還沒動的部分。本輪合併回 `main` 之後應優先回到它，
而不是繼續擴充評測。

評測的邊際價值已經在遞減：三個元件量出 0、兩個量出有效，
再往下量需要的是更大的語料與更多題目，那是另一個量級的投入。
