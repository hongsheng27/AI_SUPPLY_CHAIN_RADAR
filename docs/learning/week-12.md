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

全部在資料庫的副本上量，沒有呼叫語言模型。

All of it on a copy of the database, without calling a language model.

| 量什麼 / What | 之前 / Before | 現在 / Now | 樣本 / Sample |
| --- | --- | --- | --- |
| 訊號寫的公司對得到圖 / Signals whose company is in the graph | 625 | 682 | 763 筆寫了公司名的訊號 / 763 signals that name a company |
| Ask 的 recall@5 / Ask's recall@5 | 0.668 | 0.702 | 30 題，3 題變好、0 題變差 / 30 questions, 3 better, none worse |
| 舊論點找到的證據 / Evidence found for the old thesis | 119 | 133 | 312 筆有方向的配對，都是評判 240 次 / 312 pairs that point either way, 240 judgments both times |

recall@5 是前 5 段裡找到了幾成該找到的文件。

Recall@5 is the share of the expected documents found in the first five passages.

## 還不能說什麼 / What this does not show

- **不能說圖讓 Ask 變好。** 30 題太少，3 題的差別可能是運氣。
  That the graph makes Ask better. Thirty questions are too few; three of them could be
  luck.
- **不能說新連線會找到更多證據。** 多出的 14 筆全部在同一個假設裡，而且選連線之前就模擬過這個結果。要用選好連線之後才寫的新論點來測。
  That the new links find more evidence. All 14 extra pairs are in one assumption, and
  this result had been simulated before the links were chosen. It takes a new thesis,
  written after the links.
- **連線沒有業內專家看過。** 是 AI 模型提出和審核，再由使用者同意。
  That an expert agrees with the links. AI models proposed and reviewed them, and the
  user approved them.
- **廠務工程的 4 條線只影響畫面。** 抽取 prompt 沒列這個環節，所以它沒有任何訊號。
  The 4 links of facility engineering change only the pictures. The extraction prompt
  does not list that step, so it has no signals.
