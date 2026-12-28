# Week 12：把圖的連線補齊 / Week 12: completing the graph's links

圖告訴系統誰供應誰。原本 18 個環節之間只有 9 條連線，5 個環節完全沒有，所以很多證據沒有路可以走到。

The graph tells the system who supplies whom. Its 18 steps had only 9 links between
them, and 5 steps had none, so much of the evidence could not be reached.

## 改什麼 / What changes

| | 之前 / Before | 現在 / Now |
| --- | --- | --- |
| 環節之間的連線 / Links between steps | 9 | 41 |
| 沒有連線的環節 / Steps without a link | 5 | 0 |
| 公司 / Companies | 87 | 97 |
| 公司到環節的連線 / Links from a company to a step | 84 | 96 |
| 公司的其他名稱 / Other names of companies | 78 | 90 |
| 沒有環節的公司 / Companies without a step | 14 | 12 |

- **動哪些檔案 / Files**：`seed_supply_chain_graph.py`、`seed_company_aliases.py` 和它們的測試；圖的頁面；提到這些數字的文件。
  `seed_supply_chain_graph.py`, `seed_company_aliases.py` and their tests; the graph
  page; the documents that state these numbers.
- **加什麼 / Added**：32 條連線、10 家公司，並替 Oracle 和營邦補上環節。每一條的來源都在[來源紀錄](../history/week-09-graph-evidence.md)：20 條新連線來自文件，12 條來自公開網頁。
  32 links and 10 companies, and a step for Oracle and 營邦 (AIC). The source of each is
  in the [record of sources](../history/week-09-graph-evidence.md): 20 of the new links
  come from documents and 12 from public pages.
- **動不動既有行 / Existing lines**：舊連線只改一條。AI 晶片和 HBM 從「有關」改成「依賴」，因為 HBM 跟晶片封裝在一起。18 個環節和抽取 prompt 都沒有動。
  One old link changes: AI chips and HBM go from "related" to "depends on", because HBM
  sits in the same package as the chip. The 18 steps and the extraction prompt stay as
  they are.

圖的頁面從 3 欄變成 7 欄，原本的卡片會疊在一起。現在卡片變窄，只畫選中環節的線，而且線不會從卡片後面穿過去；不然看起來會像連到中間那張卡片。

The graph page goes from 3 columns to 7, and the old cards would have overlapped. The
cards are narrower now, and only the chosen step's lines are drawn. No line runs behind
a card, because it would look like a link to that card.

## 量到什麼 / What was measured

這一節全部在資料庫的副本上量，沒有呼叫語言模型。

Everything in this section was measured on a copy of the database, without calling a
language model.

| 量什麼 / What | 之前 / Before | 現在 / Now | 樣本 / Sample |
| --- | --- | --- | --- |
| 訊號寫的公司對得到圖 / Signals whose company is in the graph | 625 | 682 | 763 筆寫了公司名的訊號 / 763 signals that name a company |
| Ask 的 recall@5 / Ask's recall@5 | 0.668 | 0.702 | 30 題，3 題變好、0 題變差 / 30 questions, 3 better, none worse |
| 舊論點找到的證據 / Evidence found for the old thesis | 119 | 133 | 312 筆有方向的配對，都是評判 240 次 / 312 pairs that point either way, 240 judgments both times |

recall@5 是前 5 段裡找到了幾成該找到的文件。

Recall@5 is the share of the expected documents found in the first five passages.

## 用新論點測 / The test with new theses

先[登記](week-12-registration.md)連線、8 個新假設和通過標準，再開始評判。每個假設用三種方法各選 80 筆訊號，由同一個評判各看一次。一共 929 筆不同的配對，花了 US$0.27，沒有失敗。

The links, eight new assumptions and the pass rule were
[registered](week-12-registration.md) first. For each assumption, three ways picked 80
signals each, and the same judge read every pair once: 929 different pairs, US$0.27, none
failed.

被判為「支持」或「削弱」的筆數，每格最多 80：

Pairs called support or weaken, 80 at most in each cell:

| 假設 / Assumption | 只看語意 / Meaning only | 9 條連線 / 9 links | 41 條連線 / 41 links |
| --- | --- | --- | --- |
| 1 雲端資本支出 / Cloud capital spending | 45 | 47 | 52 |
| 2 伺服器機櫃出貨 / Server rack shipments | 66 | 64 | 62 |
| 3 缺零件 / Part shortages | 56 | 55 | 50 |
| 4 光通訊零件 / Optical parts | 29 | 33 | 33 |
| 5 先進製程產能 / Leading-edge capacity | 35 | 47 | 45 |
| 6 每一代的 HBM / HBM per generation | 12 | 21 | 20 |
| 7 自研晶片 / Cloud providers' own chips | 19 | 19 | 23 |
| 8 設備訂單 / Tool orders | 62 | 68 | 68 |
| **合計 / Total** | **324** | **354** | **353** |

- **41 條比 9 條：輸了。** 少 1 筆。新連線換進 107 筆不同的配對，其中 47 筆有方向；被換掉的 107 筆裡有 48 筆。
  41 links against 9: lost, by one pair. The new links brought in 107 different pairs, 47
  of them with a direction. The 107 they pushed out had 48.
- **41 條比只看語意：不清楚。** 8 個假設贏 6 個，拿掉最好的一個也還領先，但只多 9%，沒到登記的 10%。
  41 links against meaning only: unclear. Ahead on 6 of 8, and still ahead without the best
  one, but by 9%, short of the registered 10%.
- **盲標還沒做。** 40 列等使用者標，在那之前沒有任何結果算確認。標完也不會把「不清楚」變成「通過」，只會說明領先的那 29 筆可不可信。
  The blind labels are not in yet, and nothing is confirmed before that. They cannot turn
  "unclear" into "passed". They show how far the lead of 29 pairs can be trusted.

假設是 AI 讀過部分文件之後寫的，而且偏向訊號少的環節，那裡新連線比較容易有作用。即使這樣，也沒有多找到。

An AI wrote the assumptions after reading parts of the documents, and they lean towards
steps with few signals, where new links can do more. Even so, there was no gain.

## 還不能說什麼 / What this does not show

- **不能說圖讓 Ask 變好。** 30 題太少，3 題的差別可能是運氣。
  That the graph makes Ask better. Thirty questions are too few; three of them could be
  luck.
- **不能說新連線會找到更多證據。** 舊論點多出的 14 筆全部在同一個假設裡，而且選連線之前就模擬過這個結果。換成新論點，就沒有多找到（上一節）。
  That the new links find more evidence. All 14 extra pairs for the old thesis are in one
  assumption, and this result had been simulated before the links were chosen. With new
  theses there was no gain (the section above).
- **連線沒有業內專家看過。** 是 AI 模型提出和審核，再由使用者同意。
  That an expert agrees with the links. AI models proposed and reviewed them, and the
  user approved them.
- **廠務工程的 4 條線只影響畫面。** 抽取 prompt 沒列這個環節，所以它沒有任何訊號。
  The 4 links of facility engineering change only the pictures. The extraction prompt
  does not list that step, so it has no signals.
