# Week 12 預先登記：新連線有沒有找到更多證據 / Week 12 registration: do the new links find more evidence?

登記日期：2026-12-28，寫在任何一次評判之前。這份檔案的 commit 時間就是「先寫下來」的證明。登記後不改前面各節；要改，就在最後一節寫日期和理由。

Registered on 2026-12-28, before any pair was judged. The commit time of this file is
the proof. The sections below do not change after this; a change goes in the last
section, with its date and reason.

## 1. 比什麼 / What is compared

每個假設用三種方法各選 80 筆訊號，再由產品用的同一個評判各看一次。

For each assumption, three ways pick 80 signals each, and the product's judge reads
every picked pair once.

| 名稱 / Name | 怎麼選 / How it picks |
| --- | --- |
| `meaning` | 只看語意，最接近的 80 筆 / The 80 closest in meaning, nothing else |
| `links_9` | `retrieval_v2`，圖上是加連線之前的 9 條 / `retrieval_v2` with the 9 links of before |
| `links_41` | `retrieval_v2`，圖上是現在的 41 條 / `retrieval_v2` with today's 41 links |

- `retrieval_v2` 選不滿 80 筆時，用語意最接近的補滿，所以三種方法的評判次數一樣。
  Where `retrieval_v2` finds fewer than 80, the closest in meaning fill it up, so every
  way costs the same number of judgments.
- 分數是 80 筆裡被判為「支持」或「削弱」的筆數。
  The score is how many of the 80 the judge calls support or weaken.

## 2. 固定的東西 / What is fixed

| 項目 / Item | 值 / Value |
| --- | --- |
| 連線 / Links | `RELATIONS` in `backend/scripts/seed_supply_chain_graph.py`, 41 links |
| 連線的 sha256 / Their sha256 | `45b47171be2eafaa3ca52c9cb7217896a749b0f5121b314840243486d6372a44` |
| 評判模型 / Judge | `deepseek-ai/DeepSeek-V4.1-Flash-1017`, reasoning 2,048, prompt `v1-en` |
| 訊號 / Signals | 1,052，和 10.22 相同 / the same as in 10.22 |
| 資料庫 / Database | 用完就刪的副本 / A copy that is deleted afterwards |
| 費用上限 / Cost limit | US$0.45，到了就停 / the run stops there |

## 3. 八個假設 / The eight assumptions

使用者在 2026-12-28 同意用這兩個論點，文字沒有改。重要性全部設為 high。沒有一條點名公司，所以公司比對幫不上任何一種方法。

The user approved both theses on 2026-12-28, as written. Every importance is high. None
names a company, so matching companies helps none of the three ways.

**A. Cloud spending reaches the server makers / 雲端公司的支出會傳到伺服器廠**

| | 環節 / Step | 假設 / Assumption |
| --- | --- | --- |
| 1 | CSP Capex | The largest cloud providers raise AI capital spending again in 2027. 最大的幾家雲端公司，2027 年會再增加 AI 資本支出。 |
| 2 | AI Server ODM | Taiwanese makers' AI server rack shipments keep growing through 2027. 台灣廠商的 AI 伺服器機櫃出貨量，到 2027 年會持續成長。 |
| 3 | AI Server ODM | Part shortages, not weak orders, limit AI server shipments in 2026. 2026 年限制 AI 伺服器出貨的是缺零件，不是訂單變弱。 |
| 4 | Data Center Optical Interconnect | Data-center orders for optical parts exceed supply through 2027. 資料中心對光通訊零件的訂單，到 2027 年都會超過供給。 |

**B. Leading-edge wafers and HBM set the pace / 先進製程晶圓和 HBM 決定速度**

| | 環節 / Step | 假設 / Assumption |
| --- | --- | --- |
| 5 | Advanced Node | Leading-edge wafer capacity stays short of AI chip demand through 2027. 先進製程的產能，到 2027 年都不夠 AI 晶片用。 |
| 6 | HBM | Each new AI accelerator generation uses more HBM than the last. 每一代新的 AI 加速器，用的 HBM 都比上一代多。 |
| 7 | AI Chip Demand | Cloud providers' own chips take a larger share of AI chip shipments in 2026 and 2027. 2026 和 2027 年，雲端公司自研晶片占 AI 晶片出貨的比例會上升。 |
| 8 | Semiconductor & Advanced Packaging Equipment | Orders for chip-making and packaging tools keep rising through 2027. 晶片製造和封裝設備的訂單，到 2027 年會持續增加。 |

這些是系統的測試輸入，不是投資建議。

They are test input for the system, not investment advice.

## 4. 規則 / The rule

`links_41` 比 `meaning`：

```text
passed   三個條件都成立 / all three hold
         1. 總筆數至少多 10% / at least 10% more pairs in total
         2. 8 個假設裡至少 5 個領先，平手不算 / ahead on at least 5 of 8, a tie is not ahead
         3. 拿掉領先最多的那個假設，總筆數還是領先 / still ahead without its best assumption
lost     總筆數沒有領先 / not ahead in total
unclear  其他情況，什麼都不宣稱 / anything else, and nothing is claimed
```

`links_41` 比 `links_9` 用同一條規則，分開報告。三個總數和 8 個假設的數字全部列出，包括對新連線不利的。

`links_41` against `links_9` uses the same rule and is reported apart. All three totals
and all eight rows are given, including those that go against the new links.

## 5. 使用者盲標 / The user's blind labels

評判完抽 40 列（種子 20261228），不顯示評判的答案，也不顯示是哪種方法找到的：

After the run, 40 rows are drawn (seed 20261228), without the judge's answer or the way
that found them:

- 15 列：有方向，只有 `links_41` 找到，`meaning` 沒有。/ 15 with a direction that `links_41` found and `meaning` did not.
- 15 列：有方向，只有 `meaning` 找到，`links_41` 沒有。/ 15 with a direction that `meaning` found and `links_41` did not.
- 10 列：評判說中立或看不出來。/ 10 that the judge called neutral or unclear.

兩邊各自的筆數乘上使用者同意的比例，再相減。結果不大於 0，就寫「未確認」。使用者標完之前，不說任何結果已經確認。

Each side's count is multiplied by the share the user agrees with. If the new links no
longer lead, the result is "not confirmed". Until the labels are in, nothing is called
confirmed.

## 6. 先說清楚的限制 / Limits known beforehand

- 假設是 AI 讀過部分文件之後寫的，不是完全盲寫。
  An AI wrote the assumptions after reading parts of the documents, so not blindly.
- 假設偏向訊號少的環節。那裡空位多，新連線比較容易有作用，所以結果不能推到訊號多的環節。
  They lean towards steps with few signals. More places are free there, so new links can
  do more, and the result does not carry over to steps with many.
- 評判自己不準：上次抽查，使用者同意 9/20 的支持和 3/14 的削弱。
  The judge is not accurate: in the last check the user agreed with 9 of 20 support and
  3 of 14 weaken.
- 只有 8 個假設、26 份文件。
  There are only 8 assumptions and 26 documents.

## 7. 變更 / Changes

（沒有 / none）
