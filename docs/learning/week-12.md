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

## 用新問題測 Ask / The last test on Ask

上面的 30 題不是為圖寫的。所以另外寫了 33 題，每題都點名一家有環節的公司，問它的供應關係。問題、標準答案、連線和通過標準都先[登記](week-12-ask-registration.md)，再把三種方法各跑一次。這是圖的最後一次 Ask 測試。

The 30 questions above were not written for the graph. So 33 new ones were, each naming a
company that has a step and asking about its supply relations. The questions, the expected
documents, the links and the pass rule were [registered](week-12-ask-registration.md)
first, and each of the three ways ran once. It is the last test of the graph on Ask.

| | 不用圖 / No graph | 9 條連線 / 9 links | 41 條連線 / 41 links |
| --- | --- | --- | --- |
| 平均 recall@5，33 題 / Mean recall@5, 33 questions | 0.720 | 0.674 | 0.737 |
| 點名一家公司，22 題 / One company named, 22 | 0.682 | 0.652 | 0.731 |
| 點名兩家公司，11 題 / Two companies named, 11 | 0.795 | 0.720 | 0.750 |

| 比較 / Comparison | 平均差 / Difference | 變好 / Better | 變差 / Worse | 不變 / Same | p | 結果 / Result |
| --- | --- | --- | --- | --- | --- | --- |
| 41 條比不用圖 / 41 links against no graph | +0.018 | 3 | 1 | 29 | 0.63 | 不清楚 / unclear |
| 41 條比 9 條 / 41 links against 9 | +0.063 | 5 | 0 | 28 | 0.063 | 不清楚 / unclear |
| 9 條比不用圖 / 9 links against no graph | −0.045 | 1 | 5 | 27 | 0.22 | 沒有登記規則 / no registered rule |

- **圖有沒有幫 Ask 找到對的文件，這個測試看不出來。** 平均只高 0.018，登記的標準是 0.05。
  The test does not show that the graph helps Ask find the right documents. The mean is
  0.018 higher, and the registered bar was 0.05.
- **41 條沒有輸給 9 條的題目，但也不算通過。** 5 題變好、0 題變差，p 是 0.063，標準是低於 0.05。
  41 links lost no question to 9, but did not pass either: 5 better and none worse gives a
  p value of 0.063, and the bar was below 0.05.
- **幫到哪裡、害到哪裡。** 和不用圖比，變好的 3 題都只點名一家公司，變差的 1 題點名兩家。題數太少，不能當成規律。
  Where it helped and hurt: against no graph, the 3 better questions each name one company
  and the worse one names two. That is too few to call a pattern.
- **「不清楚」不等於沒有作用。** 33 題裡只有 4 題有變化，而至少要 6 題全部變好才可能通過。這在登記時就寫明了。
  "Unclear" does not mean no effect. Only 4 of the 33 questions changed, and a pass needs
  at least 6, all better. The registration said so beforehand.
- **限制。** 問題是照圖的用途寫的，所以對圖有利。標準答案是 AI 標的，使用者檢查了 10 題，改了 3 題；之後照同樣的標準重讀，又拿掉 9 組。換回修改前的答案，三個比較的題數和結果都一樣（事後才算的）。這裡只量找文件，不量回答的品質。
  Limits: the questions were written to favour what the graph is for. AI made the answer
  key; the user checked 10 questions and corrected 3, and a second reading by the same
  standard removed 9 more labels. With the labels as they were before those corrections,
  the counts and results of all three comparisons are the same (worked out afterwards).
  This measures finding documents, not the quality of the answers.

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
- **沒有人檢查過評判的答案。** 原本要請使用者盲標 40 列，使用者決定不做，因為這個結果不是贏，標完也不會變成贏。所以領先的那 29 筆可不可信，並不知道。
  No person has checked the judge's answers in this test. The user was to label 40 rows
  blind and decided to skip it: the result was not a win, and labels could not turn it
  into one. So how far the lead of 29 pairs can be trusted is not known.

假設是 AI 讀過部分文件之後寫的，而且偏向訊號少的環節，那裡新連線比較容易有作用。即使這樣，也沒有多找到。

An AI wrote the assumptions after reading parts of the documents, and they lean towards
steps with few signals, where new links can do more. Even so, there was no gain.

### 第二次嘗試：停在免費檢查 / A second try, stopped by a free check

第一次的結果是「不清楚」，所以又問了一次：**如果證據在相鄰的環節，圖有沒有幫助？** 這次的假設都跨環節，例如「某個環節的訂單，是另一個環節帶動的」。開始評判之前先做一個免費檢查：相鄰環節要在 80 個名額裡拿到至少 15 個，而且不算語意最接近的 30 筆。16 個假設要有 8 個合格，才會往下做。

The first test came out unclear, so a second one asked: **does the graph help when the
evidence sits at a neighbouring step?** Its assumptions cross steps, such as orders at one
step that follow from another. A free check, set in advance, came before any judging:
neighbours had to get at least 15 of the 80 places, not counting the 30 signals closest in
meaning. Eight of 16 assumptions had to pass for the test to go on.

**只有 5 個合格，所以測試停了。** 沒有評判，沒有花錢，也沒有登記。使用者決定不補寫新的假設。這不是一個輸贏的結果，因為從來沒有量到輸贏。

**Only 5 passed, so the test stopped.** Nothing was judged, spent or registered, and the
user decided against writing more assumptions. It is neither a win nor a loss, because
neither was measured.

| | 假設放在哪個環節 / Step it is about | 原因在哪個環節 / Step of the cause | 環節自己的訊號 / Step's own signals | 相鄰環節得到的名額 / Places neighbours got | 合格 / Passes |
| --- | --- | --- | --- | --- | --- |
| 1 | HBM | AI 晶片需求 / AI Chip Demand | 15 | 35 | 是 / yes |
| 2 | 記憶體 / Memory (DRAM/NAND/NOR) | HBM | 106 | 0 | 否 / no |
| 3 | 先進封裝 / CoWoS/Advanced Packaging | 半導體與封裝設備 / Semiconductor & Advanced Packaging Equipment | 58 | 5 | 否 / no |
| 4 | AI 伺服器廠 / AI Server ODM | 雲端資本支出 / CSP Capex | 22 | 33 | 是 / yes |
| 5 | 被動元件 / Passive Components/MLCC | AI 伺服器廠 / AI Server ODM | 97 | 0 | 否 / no |
| 6 | 廠務工程 / Semiconductor Facility Engineering/Cleanroom | 先進製程 / Advanced Node | 0 | 50 | 是 / yes |
| 7 | 成熟製程 / Mature/Specialty Foundry | 先進製程 / Advanced Node | 13 | 39 | 是 / yes |
| 8 | 光通訊 / Data Center Optical Interconnect | 雲端資本支出 / CSP Capex | 57 | 4 | 否 / no |
| 9 | 電路板 / PCB/CCL | 濕製程設備 / PCB Wet Process Equipment | 55 | 0 | 否 / no |
| 10 | 封裝測試 / Semiconductor Packaging & Testing (OSAT) | 先進封裝 / CoWoS/Advanced Packaging | 60 | 0 | 否 / no |
| 11 | ABF 載板 / ABF Substrate | AI 晶片需求 / AI Chip Demand | 63 | 0 | 否 / no |
| 12 | 半導體與封裝設備 / Semiconductor & Advanced Packaging Equipment | HBM | 75 | 0 | 否 / no |
| 13 | 電源與散熱 / Power/Cooling | AI 伺服器廠 / AI Server ODM | 51 | 7 | 否 / no |
| 14 | 功率半導體 / Power Semiconductors/Power IC | 成熟製程 / Mature/Specialty Foundry | 63 | 0 | 否 / no |
| 15 | 雲端資本支出 / CSP Capex | 電源與散熱 / Power/Cooling | 18 | 37 | 是 / yes |
| 16 | 先進製程 / Advanced Node | AI 晶片需求 / AI Chip Demand | 47 | 6 | 否 / no |

- **為什麼這麼少。** 名額先給語意最接近的 30 筆，再給環節自己的訊號，最後才輪到相鄰環節。18 個環節裡有 11 個，自己就有 47 筆以上的訊號，名額常常先用完。所以在這些環節，限制在名額的數量，不在連線的數量。
  Why so few: 30 places go to the signals closest in meaning, then come the step's own
  signals, then the neighbours. Eleven of the 18 steps have 47 or more signals of their
  own, which often fill the places first. On those steps the limit is the number of
  places, not the number of links.
- **為什麼不改順序。** 在第一次測試裡，圖換進來的訊號，環節自己的 173 筆有 99 筆有用（評判說支持或削弱），相鄰環節的 79 筆有 36 筆。讓相鄰環節排前面，整體上會用比較有用的去換比較沒用的。這是事後才數的，而且不是每個假設都一樣：有幾個假設是相鄰環節比較有用。
  Why the order stays: of the signals the graph brought in during the first test, 99 of
  the 173 from the step itself were useful (the judge called them support or weaken), and
  36 of the 79 from neighbours. Putting neighbours first would, overall, trade more useful
  signals for less useful ones. This was counted after the fact and is not the same for
  every assumption: in some, the neighbours' signals were the more useful ones.
- **對第一次測試的意義。** 8 個假設裡有 3 個（4、5、8），相鄰環節只拿到 7 個以下的名額。所以第一次測試對那些環節的連線說明不了什麼。登記的結果不變。
  What it means for the first test: in three of its eight assumptions (4, 5 and 8)
  neighbours got 7 places or fewer, so it says little about links on those steps. The
  registered result does not change.
- **限制。** 寫假設的 AI 看得到專案筆記，它說沒有用到，這點無法證明。使用者沒有檢查這 16 句，因為測試在那之前就停了。
  Limits: the AI that wrote the assumptions could see the project notes. It says it did not
  use them, which cannot be proved. The user did not review the 16 sentences, because the
  test stopped before that.
- **沒有做的事。** 每個假設多給一些名額，連線才有空間，但評判也要多花錢。這只是一個選項，不是計畫。
  Not done: more places for each assumption would give links room, but costs more judging.
  It is an option, not a plan.

## 還不能說什麼 / What this does not show

- **不能說圖讓 Ask 變好。** 30 題太少，3 題的差別可能是運氣。專門為供應關係寫的 33 題，結果也是「不清楚」。
  That the graph makes Ask better. Thirty questions are too few; three of them could be
  luck. The 33 questions written for supply relations came out unclear as well.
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
