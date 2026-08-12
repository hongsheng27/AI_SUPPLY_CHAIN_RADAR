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

## 4. 重做順序

```text
階段一　基礎設施（不呼叫任何 API）
  1. migration：evaluation_cases 增加 case_set
  2. seed_golden_cases：沿用 week-09-eval-labels.md §A 的 20 筆
  3. citation_coverage 與 grounding_pass_rate 指標
  4. prompt 由 PromptVersion.prompt_text 渲染（§3.1）
  5. --mapping-mode 參數（§3.2）
  6. --dump / --replay
  7. oracle 天花板驗證 -> 必須拿到 20/20

階段二　用既有 dump 驗證 harness 跑得動（零 API 成本）
  8. replay outputs/eval/v1.1-pass{1,2,3}.json，兩種 mapping mode
  9. entity resolution（§3.3）
  10. replay outputs/eval/v2-pass{1,2,3}.json

  這是 smoke test，不是「必須等於 spike 數字」的關卡。**功能正確優先於
  數字重現** —— 硬要對上 16.7/16.7/48.3 等於把 spike 的設計缺陷一起鎖進來。

  但保留紀律：數字若與 takeaways §1 有差，必須能歸因到某個具體的設計改動
  （例如指標定義改了、prompt 版本切分方式改了），不可用「重跑本來就會不同」
  帶過。replay 同一份 dump 的評分本身仍必須是可重現的 —— 那是純計算。

階段三　補上 spike 沒做的（要呼叫 API）
  11. 新標 12-15 筆 extraction test case，凍結
  12. 在 test split 上量 v1.1 與 v2 各一次
  13. 標題前綴進產品索引管線（唯一兩個 split 都同向的改動）
  14. 固定 chunk 邊界重測樣板移除（§3.4 of takeaways 坑 4）

階段四　retrieval
  15. 沿用 week-09-eval-labels.md §B 的 34 題
  16. BM25 + RRF（可參考 spike 的 lexical.py，但自己寫一次）
  17. 消融：dense / title / bm25 / hybrid / +graph
     -> 應重現 test 0.750 / 0.792 / 0.917 / 0.875 / graph 貢獻 0

階段五　收斂
  18. 更新 docs/evaluation.md、docs/rag-design.md
  19. 以 test split 數字更新 docs/resume-bullets.md
  20. 合併回 main
```

階段二的價值在於**免費驗證 harness 能跑、評分邏輯合理**，不在於數字對齊。
評測設計本輪會改（§3），所以數字本來就會變；重點是每個變化都說得出原因。

## 5. 完成標準

```text
prompt 任意版本可在不動 code 的情況下重跑
mapping 模式為參數，exact 與 resolved 皆可指定
oracle dump 拿到滿分
既有 dump replay 出的 A/B/C 與 week-09-takeaways.md §1 一致
extraction 有 dev/test 切分，test 只量過一次
retrieval 34 題消融結果與 takeaways §1 一致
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
