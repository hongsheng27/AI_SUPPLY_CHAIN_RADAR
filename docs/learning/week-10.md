# Week 10 — Thesis 端到端：敘事 → 拆解 → 確認 → 批次證據對應

> 定位：功能 MVP 下半場。把 Week 7 的「手寫 seed + 單筆 mapping 腳本」升級成
> 使用者可在 UI 完成的完整流程：貼一段 raw narrative → AI 拆成 assumptions（draft）
> → 使用者確認（confirmed）→ 對整個定錨語料批次 mapping → per-assumption 證據與缺口報告。
> 不需要改 SSOT schema：raw_narrative、thesis_status、ThesisAssumption、ThesisImpact 都已存在。
> 硬邊界不變：不產生整體 verdict；「驗證理論」= per-assumption 證據對應 + 缺口報告。
>
> Per-assumption 顯示狀態的推導規則（讀取時計算，絕不落庫，補完 SSOT §7.2 註解）：
> 只看 impact=support / weaken 的方向列；neutral / unclear 列僅在明細呈現，不影響判定。
>   supported = >=1 support 且 0 weaken
>   weakened  = >=1 weaken 且 0 support
>   mixed     = support 與 weaken 並存
>   missing   = 無任何方向列（完全沒有 ThesisImpact，或僅有 neutral/unclear）
> API 與 UI 必須用同一條規則，避免兩邊各自推導。

## 1. 本週目標

一個使用者真的能用的理論驗證迴圈：以定錨語料為證據池，
從一段自然語言敘事走到每條 assumption 的 support / weaken / missing 畫面。

## 2. 今天要做什麼

```text
1. 敘事拆解（本週核心 AI 邏輯）
   - decompose_narrative prompt + Claude tool schema：
     輸入 raw_narrative，輸出 title + 3~6 條 ThesisAssumption（description、importance、
     盡量對到已知 supply-chain node 名稱）
   - PromptVersion 新增 task_type=thesis_decomposition
   - mock provider 加對應的固定拆解輸出

2. Thesis 寫入流程（目前 theses 路由是純讀）
   - POST /theses：存 raw_narrative，status=draft
   - POST /theses/{id}/decompose：explicit provider action，寫入 draft assumptions
   - POST /theses/{id}/confirm：使用者看過拆解後 draft → confirmed（純狀態切換，非 AI 判斷）
   - 重拆（re-decompose）先做最簡單語義：draft 狀態下清掉舊 assumptions 重寫
   - confirmed 之後不提供 re-decompose 或 assumption 編輯；要修改就 archive
     再另建新 thesis（完整編輯流程屬 future-iterations，本週不做）

3. 批次 mapping
   - POST /theses/{id}/map-evidence：explicit provider action
   - 候選 signal 策略 v1 從簡：全部 ExtractedSignal 都算候選
     （語料就是為這個理論準備的定錨報告，全掃是合理起點；過濾策略留到之後）
   - 對每個 (assumption, signal) 呼叫既有 create_thesis_impact，
     沿用既有 app-level 重複檢查，graph_distance 沿用應用程式計算
   - 逐筆失敗隔離，回傳 mapped / skipped / failed 統計

4. UI
   - theses 頁：新增敘事表單、draft 拆解確認畫面、confirm 與 map-evidence 按鈕
     （皆顯示 provider 模式，同既有 Ask/extract 按鈕慣例）
   - thesis detail：沿用既有 per-assumption evidence 讀取畫面，加上缺口（missing）強調
   - map-evidence 完成後顯示「本次影響摘要」：哪些 assumption 的證據狀態因這批
     mapping 改變（弱版提醒，來自 2026-07-28 使用者模擬結論，後端零額外成本）

5. 誠實記錄已知妥協（寫進 docs，不改 schema）
   - decomposition 與 mapping 沒有專屬 run table：raw output 記入 log，
     provenance 完整化屬 future-iterations Iteration 1，不在本週擅自加欄位
   - 批次 mapping 的 LLM 呼叫次數 = assumptions × signals，費用先估算再由使用者執行
```

## 3. 我需要理解的概念

```text
為什麼拆解（decomposition）與對應（mapping）是兩個分開的 AI 任務
為什麼 confirm 是使用者工作流狀態，絕不能由 AI 寫入
一次只判斷「一個 signal 對一個 assumption」的可靠性理由（SSOT v0.4 changelog）
missing = 沒有任何 ThesisImpact 指向該 assumption，不等於被削弱
批次 mapping 的成本模型：N assumptions × M signals 的呼叫數與省略策略的 tradeoff
```

## 4. AI 可以代做的部分

```text
theses 寫入路由與 schema boilerplate
UI 表單、確認畫面、按鈕與 loading/error 狀態
mock provider 的固定輸出
批次迴圈與統計回報 boilerplate
```

## 5. 我不能跳過的部分

```text
decompose_narrative prompt 與 tool schema（自己手打）
候選 signal 策略與批次語義的決策
真實 Claude 批次 mapping 由使用者親自執行（先看過估算費用）
用一段真實的定錨-based 敘事跑完整流程並檢查拆解品質
```

## 6. 補知識方向

```text
無新工具。回讀 SSOT §0 changelog 與 §7.1-7.3，確認拆解輸出不越界
```

## 7. 完成標準

```text
在 UI 貼一段真實敘事（例如：PCB 廠擴產潮將帶動濕製程設備廠揚博的訂單與營收）
→ AI 拆出 draft assumptions → 使用者修改/確認 → confirmed
→ 一鍵對整個定錨語料批次 mapping（mock 全通過；真實 Claude 由使用者跑一次）
→ thesis detail 顯示每條 assumption 的 supported / weakened / mixed / missing
  （依開頭定義的讀取時推導規則）
→ 全程沒有任何整體 verdict 出現在 API 或 UI
```
