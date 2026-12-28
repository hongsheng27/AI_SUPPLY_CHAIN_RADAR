# Week 12 預先登記：連線有沒有幫 Ask 找到對的文件 / Week 12 registration: do the links help Ask find the right documents?

登記日期：2026-12-28，寫在任何一次搜尋之前。這份檔案的 commit 時間就是「先寫下來」的證明。登記後不改前面各節；要改，就在最後一節寫日期和理由。

Registered on 2026-12-28, before any of these questions was searched. The commit time of
this file is the proof. The sections below do not change after this; a change goes in the
last section, with its date and reason.

這是圖的最後一次 Ask 測試，不管結果如何都不再重測。

It is the last test of the graph on Ask, whatever the result.

## 1. 比什麼 / What is compared

同一批問題，用三種方法各搜尋一次。全部用產品自己的搜尋程式，只多花問題的向量，不呼叫語言模型。

The same questions are searched once in three ways, all with the product's own search
code. The only calls are for the questions' vectors, never to a language model.

| 名稱 / Name | 怎麼搜尋 / How it searches |
| --- | --- |
| `no_graph` | 混合搜尋，只用問題本身 / Hybrid search with the question alone |
| `links_9` | Ask 現在的做法，圖上是加連線之前的 9 條 / What Ask does, with the 9 links of before |
| `links_41` | Ask 現在的做法，圖上是現在的 41 條 / What Ask does, with today's 41 links |

兩個有圖的版本，公司、公司名稱、公司到環節的連線都一樣（97 家），只差環節之間的連線。

Both graph versions have the same 97 companies, names and company-step links. Only the
links between steps differ.

## 2. 固定的東西 / What is fixed

| 項目 / Item | 值 / Value |
| --- | --- |
| 問題和文件 / Questions and documents | `backend/scripts/ask_links_eval_set.py`, 33 題，73 組「問題配文件」 / 33 questions, 73 question-and-document pairs |
| 它們的 sha256 / Their sha256 | `19335aa8fd71543f870b496ba2969c9d6204bc7e04ff856b3c61383879e3d4bd` |
| 41 條連線的 sha256 / sha256 of the 41 links | `45b47171be2eafaa3ca52c9cb7217896a749b0f5121b314840243486d6372a44` |
| 9 條連線的 sha256 / sha256 of the 9 links | `4066f24bc5c9e89c6cdf041f57119a215098da65c3165b148b110c5ef59b21f0` |
| 分數 / Score | 每題的 recall@5（文件），再取平均 / recall@5 by document, averaged over the questions |
| 資料庫 / Database | 用完就刪的副本 / A copy that is deleted afterwards |

recall@5 是前 5 段裡找到了幾成該找到的文件。

Recall@5 is the share of the expected documents found in the first five passages.

## 3. 問題怎麼來的 / Where the questions came from

- 用固定種子（20261228）抽 44 家公司，分散在 18 個環節，一家一題。**只抽有環節的公司**，因為圖只對這種問題有作用。
  A fixed seed (20261228) drew 44 companies, spread over the 18 steps, one question each.
  **Only companies with a step were drawn**, because the graph does nothing for any other
  question.
- 寫題目的 AI 只拿到公司名稱和主題，看不到文件和連線。它的背景裡有這個專案的筆記；它說沒有用到，這點無法證明。
  The AI that wrote them got only company names and the topic, no documents and no links.
  It had notes about this project in its context. It says it did not use them, which cannot
  be proved.
- 11 題沒有文件能回答，在搜尋前拿掉，剩 33 題：7 題一開始就沒有，4 題是重讀後沒有了。題目都留在同一個檔案裡。
  Eleven have no document that answers them and were left out before any search, which
  leaves 33: seven never had one, and four lost theirs in the second reading. They are
  kept in the same file.
- 33 題裡，22 題點名一家公司，11 題點名兩家。
  Of the 33, 22 name one company and 11 name two.

## 4. 答案怎麼來的 / Where the answers came from

1. 兩個 AI 分開讀完 26 份文件，看不到圖，也看不到搜尋結果。它們標出的 88 組「問題配文件」有 83 組相同；剩下 5 組由第三個 AI 決定，2 組算、3 組不算。
   Two AI readers separately read all 26 documents, without the graph or any search
   result. Of the 88 question-and-document pairs they marked, 83 were the same. A third
   settled the other 5: 2 count and 3 do not.
2. 使用者檢查隨機抽的 10 題，同意 7 題，在另外 3 題各拿掉 1 份文件（24 份裡的 3 份）。
   The user checked 10 questions drawn at random, agreed with 7 and removed one document
   from each of the other 3 (3 of the 24 listed).
3. 拿掉的 3 份有同樣的問題：公司或主題對，但沒有回答問的事。所以另一個 AI 用這個標準重讀其他 27 題的 61 組。它不確定的 12 組，由再另一個 AI 決定。兩者在這 12 組裡有 5 組看法不同，表示邊界上的答案不穩。最後拿掉 9 組，沒有加。
   The 3 had the same fault: the right company or topic, but not an answer to what was
   asked. So another AI reread the 61 pairs of the other 27 questions by that standard.
   The 12 it was unsure of were decided by yet another. The two differed on 5 of those 12,
   so labels at the edge are not firm. In the end 9 were removed and none added.

總共從 85 組拿掉 12 組：使用者 3 組，重讀 9 組。所有修改都在搜尋之前。

In all, 12 of 85 pairs were removed: 3 by the user and 9 by the second reading. Every
change was made before any search.

## 5. 規則 / The rule

`links_41` 比 `no_graph`：

```text
passed   三個條件都成立 / all three hold
         1. 平均 recall@5 至少高 0.05 / mean recall@5 at least 0.05 higher
         2. 變好的題數多於變差的 / more questions got better than worse
         3. 符號檢定 p < 0.05，雙尾，只算有變化的題 /
            two-sided sign test over the questions that changed, p below 0.05
lost     平均沒有比較高，一樣也算 / the mean is not higher; equal counts as lost
unclear  其他情況，什麼都不宣稱 / anything else, and nothing is claimed
```

`links_41` 比 `links_9` 用同一條規則，分開報告。

`links_41` against `links_9` uses the same rule and is reported apart.

三個平均、每個比較變好／變差／不變的題數、p 值，以及點名一家和多家公司的分別結果，全部列出。

All three means are given, with the better, worse and same counts and the p value of each
comparison, and the results for questions that name one company and more than one.

每種方法只跑一次。看到結果之後，不調整搜尋設定或連線。

Each way runs once. Neither the search settings nor the links are tuned afterwards.

## 6. 先說清楚的限制 / Limits known beforehand

- **不容易得到明確答案。** 至少要 6 題有變化而且全部變好，或 8 好 1 壞，p 才會低於 0.05。之前的 30 題只有 4 題有變化。所以「不清楚」很可能出現，而且不等於「圖沒有用」。
  **A clear answer is not likely.** The p value falls below 0.05 only with at least 6
  changed questions, all better, or 8 better and 1 worse. Of the earlier 30 questions only
  4 changed. "Unclear" is therefore likely, and does not mean "no effect".
- **問題對圖有利。** 每一題都點名一家有環節的公司，問的是供應關係。結果不能推到一般問題。
  **The questions favour the graph.** Each names a company with a step and asks about
  supply relations, so the result does not carry over to questions in general.
- **答案是 AI 標的，** 使用者只檢查了 10 題。標的都是同一個模型，可能犯同樣的錯。
  **AI made the answer key,** and the user checked 10 questions. The readers are the same
  model and can share a mistake.
- **有 2 題要找 6 份文件，** 前 5 段最多只能找到 5 份。三種方法都一樣。
  **Two questions expect 6 documents,** and five passages can hold at most 5. That is the
  same for all three ways.
- **只量找文件，** 不量回答的品質。
  **It measures finding documents,** not the quality of the answers.

## 7. 變更 / Changes

（沒有 / none）
