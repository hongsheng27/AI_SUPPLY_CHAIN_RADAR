# Week 10 預先登記（10.21）

登記日期：2026-12-14。寫在 thesis 2 的任何證據對應、oracle、長 context baseline 之前；
這份檔案的 commit 時間就是「先寫下來」的證明。登記後不改前面各節；要改，就在最後新增
「變更」一節，寫日期和理由。

## 1. 為什麼要先寫下來

量尺量的是「固定檢索漏了多少」。如果先看了結果才挑題目、定門檻，就可以挑出對自己有利的
假設，數字也就沒有意義（D4，`week-10.md` §2.10）。所以評估假設、門檻與規則全部在這裡先寫下。

## 2. 評估用的 thesis

- **thesis 2**，資料庫 `ai_radar_en`。2026-12-14 由使用者自己寫的敘事建立，用
  DeepSeek V4.1 Flash（推理 2,048）拆解一次，沒有重新拆解；使用者確認時沒有改標題。
- **標題**：Ampoc benefits from TSMC CoWoS and ABF/PCB substrate capex cycle driven by NVIDIA Vera Rubin
- **敘事**（使用者撰寫，作為系統的測試輸入，不是投資建議；第三句描述揚博角色的 6 個字
  與語料原文相同，這裡改了措辭，原文留在資料庫 thesis 2）：

> Next-generation NVIDIA GPUs such as Vera Rubin and Rubin Ultra require larger TSMC CoWoS advanced packaging reticle sizes and significantly larger, higher-layer-count ABF substrates and AI server PCBs. Because TSMC's CoWoS expansion and the shift toward 18-to-22-layer substrates consume multiples of prior substrate capacity, major PCB and IC substrate makers including Victory Giant, Zhen Ding Technology-KY, Ibiden, and Unimicron are aggressively raising capital expenditure across 2026 through 2028. This capex cycle directly benefits Ampoc Far-East (2493) as a key vendor of wet-process equipment, driving sustained backlog growth and rising equipment orders through 2027. However, for this demand to translate into realized earnings growth, Ampoc must successfully expand its own production capacity by at least 40% by the end of 2026 through leased facilities and outsourcing, while customer equipment acceptance schedules remain on track without major delays.

拆解出的六條假設（id 是 `ai_radar_en` 裡的 assumption id）：

| id | importance | 節點 | 假設 |
|---|---|---|---|
| 5 | high | CoWoS / Advanced Packaging | NVIDIA's next-generation Vera Rubin and Rubin Ultra GPUs require larger TSMC CoWoS advanced packaging reticle sizes than prior generations. |
| 6 | high | ABF Substrate | Vera Rubin and Rubin Ultra require significantly larger and higher-layer-count ABF substrates and AI server PCBs than prior GPUs. |
| 7 | high | PCB / CCL | Victory Giant, Zhen Ding Technology-KY, Ibiden, and Unimicron aggressively raise capital expenditure across 2026 through 2028 to expand PCB and IC substrate capacity. |
| 8 | high | PCB Wet Process Equipment | Ampoc Far-East's wet-process equipment backlog grows and its equipment orders rise through 2027 on the back of the substrate capex cycle. |
| 9 | high | PCB Wet Process Equipment | Ampoc successfully expands its own production capacity by at least 40% by the end of 2026 through leased facilities and outsourcing. |
| 10 | medium | PCB Wet Process Equipment | Ampoc's customer equipment acceptance schedules remain on track without major delays. |

## 3. 三條評估假設

使用者挑選，只根據假設文字和類型定義，挑的時候沒有任何證據：

| 類型 | 假設 | 為什麼是這一型 |
|---|---|---|
| 直接型 | 7 | 直接點名四家公司和 PCB / CCL 節點，固定檢索應該就夠 |
| 多跳型 | 8 | 點名揚博，但訂單成長的證據多在客戶擴產的消息裡，落在相鄰節點；假設沒有點名這些客戶 |
| 用詞落差型 | 6 | 假設寫「明顯更大、層數更多」；證據可能寫具體的層數、尺寸或材料缺貨 |

三條都是 high，分在三個不同節點。假設 5、9、10 照樣會被對應，但不進量尺。

## 4. 登記的規則與數字

**D10：固定檢索漏了多少（只報告，不決定做不做；`week-10.md` §2.8）**

```text
1. 把 oracle 判為有方向、但 retrieval_v1 沒給出的配對加回去之後，至少一條評估假設
   在 §2.8 觸發規則表裡落的那一列會改變（k 用下面登記的值）
2. retrieval_v1 漏掉的 weaken 配對，三條評估假設加總 ≥ 3 筆
```

兩個條件都照實報告成立與否，附原始筆數。

**D3：做哪一種模式（§2.8）**

```text
漏掉的主要是 weaken 證據           → 只做 seek_counter
漏掉的主要落在 missing 的假設上    → 只做 fill_gap
兩種都有                           → 兩種都做
幾乎沒漏（上面兩條都說不上）       → 兩種都做
```

**觸發規則的 k = 2（D12）**：`mixed` 而且 importance 為 high 的假設，少數方向不超過 2 筆時，
`seek_counter` 去找少數方向。理由：同一則消息常在兩份週報各出現一次，兩筆反證可能只是
同一件事；weaken 判得準不準要到 10.25 才知道。

**10.25 judge 人工抽樣**：從 oracle 隨機抽 weaken、support、neutral 或 unclear 各至多 20 筆，
不足 20 筆就全抽，由使用者標註。這條取代 §2.10 原本「oracle 中所有 support 和 weaken 都抽」：
10.20 一條假設的 80 個候選就有 65 筆有方向，oracle 判完 1,052 筆，support 可能上百筆。

**回報規則**：照 §2.10，列出原始筆數，並寫清楚 oracle 是同一個 judge 判的。

## 5. oracle 與比較的固定設定

| 項目 | 值 |
|---|---|
| 資料庫 | `ai_radar_en` |
| judge 模型 | `deepseek-ai/DeepSeek-V4.1-Flash-1017`，經 DeepInfra，final 模式 |
| 推理預算 | 2,048 tokens |
| judge prompt | prompt version id 7 |
| signal 池 | 1,052 筆目前世代的 signal，指紋 `(1052, 1385, 192605)` |
| oracle 範圍 | 三條評估假設 × 1,052 筆 = 3,156 對；快照存 `outputs/eval/`（git-ignored） |
| 候選策略 | `retrieval_v1`：四個通道，語意 top 30，上限 80 |
| 長 context baseline | 同一個模型，每條評估假設跑 3 次，報告重疊率（§2.10） |

上面任何一項改了，oracle 都要重建，比較才有效；照實記在「變更」一節，不改前面的內容。
