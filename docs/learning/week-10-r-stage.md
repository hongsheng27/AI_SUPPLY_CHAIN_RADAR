# Week 10 R 階段計畫 / Week 10 R-Stage Plan

雙軌 API 與英文語料重建 / A dual-track API and a rebuild on the English corpus

> 草稿，2026-12-12；同日修訂：模型只留 Sonnet 5 和 Flash，只做英文。§6 的決定只剩 D4，它只影響 R7，要等 R4 的
> 結果。同日 R1b 實測後再修訂：§4 的三個問題都有了答案，D6 也查過了。最後的「參考」是實作細節，可以不讀。
>
> Draft, 2026-12-12, revised the same day: only two models, Sonnet 5 and Flash, and English only. Of the decisions in
> §6 only D4 is open; it affects only R7 and waits for R4's results. Revised again the same day after R1b's live
> checks: the three questions in §4 are answered, and D6 has been looked into. The Reference section at the end holds
> implementation details and can be skipped.

## 1. 這份計畫做什麼 / What This Plan Does

R 階段排在 Week 10 的 10.01b 和 10.02 之間，要做兩件事。第一，開發和除錯改用便宜的 DeepSeek Flash，Week 10 也用
Flash；語料的完整抽取用哪個模型，等 R4 比較完再定（D4）。第二，改用你翻好的英文語料重建整套資料，之後只做英文，
學校報告的結果也全是英文。

The R stage sits between versions 10.01b and 10.02 of Week 10 and does two things. First, development and debugging
move to the cheap DeepSeek Flash, and Week 10 uses Flash too; which model runs the full corpus extraction is settled
after R4's comparison (D4). Second, the whole dataset is rebuilt from your English translation, and from then on the
project runs in English only, so the school report's results are all in English.

## 2. 為什麼現在做 / Why Now

本機資料庫遺失後，9.7 的分段、抽出的 654 筆 signal、held-out 評估案例（調 prompt 時不看、留到最後檢驗的人工標註）
都不在了，不管做不做英文都得重建。趁這次重建一起加入英文和便宜模型，額外的工作最少。期限是 10.20：10.02 到 10.19
用假資料（mock）開發，到 10.20 才需要真正的資料。

When the local database was lost, 9.7's segments, its 654 extracted signals and the held-out test cases (hand-labelled
cases kept aside for the final check) went with it, so they have to be rebuilt whether or not English is added. Adding
English and the cheap model during that rebuild means the least extra work. The deadline is 10.20: versions 10.02 to
10.19 are built on mock data, and only 10.20 needs the real data.

## 3. 已經完成的 / Already Done

26 份英文譯文已經校對，兩批共修正 95 行。公司別名補了 65 個（commit `fd400f9`）：英文裡提到公司的 854 處，現在有
853 處能對到正確的公司；中文 833 處對到 832 處。兩邊各剩的一處，是原文本身把股票代號標錯了。

The 26 English translations have been proofread, with 95 lines corrected in two passes. 65 company aliases were added
(commit `fd400f9`). Of the 854 company mentions in the English, 853 now resolve to the right company; in Chinese, 832
of 833 do. The one miss on each side is a wrong ticker in the source text itself.

## 4. 雙軌 API / The Dual-Track API

### 兩條軌道 / Two Tracks

開發軌用 Flash 試跑、調整、除錯，結果只用來確認流程有沒有通。正式軌照本節最後「模型分工」指定的模型跑，只有它的
數字可以寫進報告和履歷。另外，不花錢的假資料（mock）照舊給畫面和單元測試用。

The development track uses Flash to try things out, tune and debug; its results only show whether the pipeline works.
The final track runs on the models assigned in "Which Model Does What" at the end of this section, and only its
numbers may go into the report or the resume. Mock data, which costs nothing, stays in place for the UI and unit tests.

兩條軌道的結果絕不能混在一起。程式把每份文件最近一次的抽取當作「目前的結果」，所以只要在正式資料庫跑一次開發軌，
畫面和統計就會悄悄換成試跑的結果；就算兩條軌道用的是同一個模型也一樣。對策是讓開發軌只能在另一個複製出來的資料庫
（`ai_radar_dev`）跑，正式資料庫只接受指定模型的正式執行；程式在建立模型連線時就檢查，不符合就拒絕執行。

The two tracks must never mix. The program treats each document's most recent extraction as its current result, so a
single development run in the main database would silently replace what the screens and statistics show, even when
both tracks use the same model. The safeguard: development runs may happen only in a separate copy of the database
(`ai_radar_dev`), and the main databases accept only final runs of the assigned model. The program checks this as it
creates the model connection and refuses to run otherwise.

### 開發軌為什麼用 DeepInfra / Why DeepInfra for Development

DeepInfra 是美國公司，在自己的伺服器上執行 DeepSeek 公開釋出的模型，請求不會送到中國的 DeepSeek。它的隱私說明寫明
不記錄請求內容、也不拿來訓練模型，但沒寫伺服器在哪個國家。註冊可以用 Google、GitHub 或 email，不需要中國手機。

DeepInfra is a US company that runs DeepSeek's openly released models on its own servers, so requests never reach
DeepSeek in China. Its privacy page says it neither logs request content nor uses it to train models, though it does
not say which country its servers are in. You can sign up with Google, GitHub or email; no Chinese phone number is
needed.

它也便宜。開發軌用 DeepSeek V4.1-Flash（1017 版）：以每百萬 token 計，目前打折後輸入約 $0.10、輸出約 $0.29，
原價是 $0.20 和 $0.60；Sonnet 5 是輸入 $2、輸出 $10。照我們的用量算，Flash 每次呼叫只要 Sonnet 5 的 3%–6%。
公開評測上，它也不輸貴上好幾倍的 V4-Pro，所以不用 V4-Pro。

It is also cheap. The development track uses DeepSeek V4.1-Flash (the 1017 release): per million tokens it currently
costs about $0.10 for input and $0.29 for output on discount, or $0.20 and $0.60 at list price, against Sonnet 5's $2
and $10. At our usage, a Flash call costs 3–6% of a Sonnet 5 call. Public benchmarks also show it holding its own
against V4-Pro, which costs several times as much, so V4-Pro is not used.

### 三件事的實測結果 / The Three Questions, Answered

原本有三件事要實測：DeepInfra 能不能「強制指定工具」（要求模型一定照我們給的 JSON 格式回答；抽取、分段、問答都靠
它）、快取有沒有生效、能不能關掉 Flash 的推理。R1b 在 2026-12-12 用 Flash 實測，三件都可以。

Three things needed a live check: whether DeepInfra supports a forced tool call (which makes the model answer in the
JSON format we provide; extraction, segmentation and question answering depend on it), whether caching works, and
whether Flash's reasoning can be turned off. R1b tested them on Flash on 2026-12-12, and all three work.

第一，強制指定工具可以，但要換寫法。Claude 的寫法 `{"type": "tool", "name": …}` 是指名要哪個工具，DeepInfra 會回
400；改用 `{"type": "any"}`，也就是一定要用工具、但不指名，就可以。我們每次只給一個工具，所以結果一樣。第二，快取
有生效：重複送相同的開頭時，後面的呼叫會從快取讀取。第三，推理預設就是關的；要打開得用 Claude 格式的 `thinking`，
DeepInfra 自己的 `reasoning_effort` 在這個入口沒有作用。推理和強制指定工具也能同時開。另外，Week 10 的 agent 需要
的多輪工具呼叫也能用。

First, forced tool calls work, written another way. Claude's form, `{"type": "tool", "name": …}`, names the tool, and
DeepInfra refuses it with a 400; `{"type": "any"}`, which requires a tool call without naming one, works. Every request
offers a single tool, so the outcome is the same. Second, caching works: when the same opening is sent again, later
calls read it from the cache. Third, reasoning is off by default; Claude's `thinking` field turns it on, while
DeepInfra's own `reasoning_effort` has no effect on this endpoint. Reasoning and a forced tool call also work together.
Multi-turn tool use, which Week 10's agent needs, works as well.

所以不需要 R1c 的備案。推理開關的設定改名為 `DEEPINFRA_THINKING_BUDGET`，代表推理最多能用多少 token，不設或設 0
就不開；R4 的「Flash 開推理」那組就用它。只有將來改用不接受強制指定工具的 Claude 新模型（例如 Sonnet 5.5）時，才
需要「讓模型自己選、程式檢查、沒用就重試」的做法，這不在 R 階段。每次呼叫的數字在最後的參考。

So R1c's fallback is not needed. The reasoning setting is renamed `DEEPINFRA_THINKING_BUDGET`: the most tokens Flash
may spend reasoning, with reasoning off when it is unset or 0. R4's "Flash with reasoning on" setup uses it. Only a
later move to a newer Claude model that refuses forced tool calls, such as Sonnet 5.5, would need the "let the model
choose, check, retry" approach, and that is outside the R stage. Per-call figures are in the Reference section.

### 模型分工 / Which Model Does What

模型只留兩個：Sonnet 5 和 Flash。開發軌和 Week 10 都用 Flash（D5）。Ask、Week 10 的拆解和對應這些互動功能，使用者
可以在兩個模型之間自己選，預設是 Flash。R3 的重新分段照舊用 Sonnet 5 跑一次，之後固定不變。

Only two models remain: Sonnet 5 and Flash. The development track and Week 10 both use Flash (D5). In the interactive
features (Ask, and Week 10's decomposition and mapping), users can pick either model; the default is Flash. R3's
re-segmentation runs once on Sonnet 5, as before, and then stays fixed.

語料的完整抽取（R7）用哪個模型還沒定（D4）。R4 用 30 段人工標註的英文段落比較三組：Sonnet 5、Flash 不開推理、
Flash 開推理，各跑 3 次。我把三組的 recall、precision、失敗率、成本和延遲並排給你看，由你決定，不事先訂門檻。

Which model runs the full corpus extraction (R7) is still open (D4). R4 compares three setups on the 30 hand-labelled
English segments, three runs each: Sonnet 5, Flash with reasoning off, and Flash with reasoning on. I put their
recall, precision, failure rates, cost and latency side by side, and you decide; no threshold is set in advance.

## 5. 英文語料重建 / Rebuilding with the English Corpus

### 兩個資料庫 / Two Databases

只做英文，但中文資料庫還是要留著，因為分段和評估案例都從中文來。現有的 `ai_radar` 放中文，只做分段、不做抽取；
新建的 `ai_radar_en` 放英文，之後的抽取、檢索和 Week 10 都在這裡跑。英文資料庫從中文資料庫複製出來，所以公司和節點
的編號完全一樣；每份英文文件也沿用中文原文的編號，評估案例可以直接搬過去用。

The project runs in English only, but the Chinese database stays, because the segments and the test cases come from
the Chinese side. The existing `ai_radar` holds Chinese and is only segmented, never extracted; a new `ai_radar_en`
holds English, and all later extraction, retrieval and Week 10 work runs there. The English database is copied from
the Chinese one, so company and node ids are identical, and each English document keeps the id of its Chinese
original, so the test cases carry over unchanged.

### 分段直接照搬 / Reusing the Chinese Segments

英文不再請模型重新分段。譯文和中文原文逐行對齊，所以中文的分段位置可以照行號直接搬到英文。這樣兩種語言的段落
一一對應，評估案例可以直接搬過去，也省下一筆費用。唯一要先修的是功率元件那份：英文把表格裡同一格的兩行合成了
一行，匯入前要拆回去。

The English is not segmented by the model again. The translation is aligned line by line with the Chinese original, so
the Chinese segment boundaries can be carried over to the English by line number. The segments then match one to one,
the test cases carry over directly, and a round of model calls is saved. The one fix needed first is in the
power-semiconductor file, where the English merged two lines of one table cell; they are split back before import.

### 英文 prompt / English Prompts

抽取用的 prompt 要出英文版（v1.9-en）：規則逐條翻譯、不增不減，摘要改用英文寫。Week 10 用來判斷 thesis 的 prompt
目前也是中文；Week 10 用英文跑（D5），所以它也要出英文版。

The extraction prompt needs an English version (v1.9-en), translated rule for rule with nothing added or dropped, and
with summaries written in English. The prompt Week 10 uses to judge theses is also in Chinese today; Week 10 runs in
English (D5), so it needs an English version too.

### 評估做到什麼程度 / How Far the Evaluation Goes

2026-12-13 定案：R 階段不加新的評估機制，對外只報業界通用的幾個數字，而且換成英文系統的量測值。對外報告的是：訊號層級
的 recall 和 precision（只比公司、節點、類型三欄，golden 和 held-out 合成一組算）、9 段無訊號段落上的 false
positive、grounding 擋下幾筆、跑完整語料的成本和延遲中位數。7 欄位 exact match、證據等級等三個主觀欄位、bootstrap
區間、dev／test 的切法，留作面試追問時的素材，不當主打數字。不做 LLM-as-judge：輸出是結構化欄位，程式比對才是標準
做法。寫數字的規則：寫出樣本數，小樣本用「幾筆中幾筆」；一組資料只用來做一次決定；限制先自己講。

Decided 2026-12-13: the R stage adds no new evaluation machinery; externally it reports only a few industry-standard
figures, re-measured on the English system. Reported: signal-level recall and precision (company, node and type only,
golden and held-out combined), false positives on the 9 no-signal segments, grounding rejections, and the cost and
median latency of a full corpus run. Seven-field exact match, the three subjective annotation fields, bootstrap
intervals and the dev/test split stay as interview material, not headline figures. No LLM-as-judge: the outputs are
structured fields, where deterministic matching is the standard. Rules for every figure: state the sample size, use
counts ("33 of 38") at small n, let one dataset make one decision, and state the limits first.

### 不做雙語比較 / No Bilingual Comparison

只做英文（D1），所以不做中英文的比較報告，也不再跟 9.7 的中文結果對照。英文結果好不好，改看 R4 的三組比較和評估
案例。

With English only (D1), there is no Chinese-English comparison report and no comparison with 9.7's Chinese results.
The quality of the English results is judged instead by R4's three-way comparison and by the test cases.

## 6. 決定 / Decisions

### D1 雙語並行，還是只做英文？ / Both languages, or English only?

已定：只做英文。中文資料庫只用來產生分段和評估案例，不做中文抽取，也不做雙語比較和 9.7 對照。

Decided: English only. The Chinese database only supplies segments and test cases; there is no Chinese extraction,
no bilingual comparison and no comparison with 9.7.

### D2 用哪些文件？ / Which documents?

已定，照建議：用 26 份有中英對照的文件。其中 2493 那份是資料庫 id 6 那段摘錄的全文，id 6 直接換成全文，不然同一份
報告會被抽兩次。

Decided as recommended: the 26 documents that exist in both languages. One of them, 2493, is the full text of the
excerpt stored as id 6, so id 6 is replaced with the full text; otherwise the same report would be extracted twice.

### D3 開發軌接哪裡？ / Where does the development track connect?

已定，照建議：DeepInfra，走它模仿 Claude API 格式的入口，現有程式幾乎原樣沿用，也不用加新套件。DeepSeek 官方 API
需要中國手機，不採用。

Decided as recommended: DeepInfra, through its entry point that mimics the Claude API, so the existing code is reused
almost as is and no new package is needed. DeepSeek's official API requires a Chinese phone number, so it is ruled out.

### D4 完整抽取用哪個模型？ / Which model runs the full extraction?

> **已定 2026-12-14：Flash 開推理（預算 2,048 token）。** R4 裡它的 recall、precision 跟 Sonnet 5 範圍重疊，無訊號段落抽錯得更少，費用約七分之一；R7 照這個跑，估計不到 $1。下面是當初的分析，原樣保留。
>
> **Settled 2026-12-14: Flash with reasoning on (budget 2,048 tokens).** In R4 its recall and precision overlap Sonnet 5's, it extracts less from no-signal segments, and it costs about a seventh as much; R7 runs on it, estimated under $1. The original analysis follows unchanged.

待定，等 R4。R7 會把 26 份英文文件完整抽一次，抽出來的 signal 是之後畫面上的清單，也是 Week 10 判斷 thesis 的證據；
報告裡的準確度也用同一個模型量。只做英文之後，選 Sonnet 5 原本最大的理由（能跟 9.7 比）已經不在了，剩下的取捨是
品質和錢。

Open until R4. R7 extracts the 26 English documents once; the resulting signals fill the lists on screen and are the
evidence Week 10 uses to judge theses, and the report's accuracy figures are measured on the same model. With English
only, the main reason to pick Sonnet 5 (comparing with 9.7) is gone, which leaves quality against cost.

| 項目 Item | Flash | Sonnet 5 |
|---|---|---|
| 費用（跑一次）Cost (one run) | ≈ $0.1–3 | ≈ $4–14 |
| 品質 Quality | R4 才知道；公開評測看可能略差 known after R4; public benchmarks hint slightly lower | 可能最好 likely the best |
| 好處 Upside | 全程同一個模型，最單純 one model throughout, the simplest | 底子最好，Week 10 讀到的 signal 較乾淨 the strongest base; Week 10 reads cleaner signals |
| 代價 Downside | 抽錯的 signal 會一路帶進 Week 10 和報告 extraction errors carry into Week 10 and the report | 跟 Week 10 用不同模型，報告要交代原因 differs from Week 10's model; the report must say why |

建議：抽取只跑一次，兩者只差約 $4–11，但它的品質會影響後面所有東西，是整個專案最值得花錢買品質的地方；Week 10
呼叫次數多，用 Flash 省得最多。所以 R4 裡 Flash 跟 Sonnet 5 差不多，就全用 Flash；差得明顯，就只在這一次用
Sonnet 5。兩種結果都好講：「全程用便宜模型，品質只差一點」，或「一次性的抽取用強模型，大量互動用便宜模型」。

Recommended: extraction runs only once and the two options differ by only about $4–11, yet its quality affects
everything after it, so this is where paying for quality is most worth it; Week 10 makes many calls, so Flash saves the
most there. If Flash is close to Sonnet 5 in R4, use Flash throughout; if the gap is clear, use Sonnet 5 for this one
run only. Either outcome makes a good story: "a cheap model throughout, with little loss in quality", or "a strong
model for the one-off extraction and a cheap one for high-volume interaction".

### D5 Week 10 用哪個模型、哪種語言？ / Which model and language for Week 10?

已定：Flash，英文。互動功能裡，使用者也能改選 Sonnet 5。

Decided: Flash, in English. Users can still switch to Sonnet 5 in the interactive features.

### D6 Ask 按鈕要不要現在查？ / Fix the Ask button now?

已定，照建議，R1b 查過了。錯誤是模型沒用工具回答就結束了，原本猜和 Sonnet 5 預設開啟推理有關。用畫面上的範例問題在
Sonnet 5 試了三種寫法：原樣、關掉推理、prompt 改成指名工具。三次都正常用工具回答，錯誤沒有重現；三次的推理 token
也都是 0，所以「推理造成」的猜測不成立。當初出錯的問題沒有留下紀錄，沒辦法用同一題重試。

Decided as recommended, and looked into in R1b. The model stopped without answering through the tool, and the guess
was that Sonnet 5's default reasoning caused it. The UI's sample question went to Sonnet 5 in three forms: as is, with
reasoning off, and with the prompt naming the tool. All three answered through the tool, so the error did not recur,
and all three used zero reasoning tokens, so the reasoning guess does not hold. The question that failed was not
logged, so it cannot be retried.

還是先修了兩處。第一，Ask 的 prompt 結尾原本要求「回傳一個 JSON object」並附上格式範本，但請求其實強制要用工具，
等於同時要兩種回答方式；現在只用一句話要模型用 `answer_with_citations` 工具回答，跟 `map_thesis_impact` 的寫法一
致。第二，模型沒用工具就結束時，錯誤訊息會列出它回了什麼（區塊的類型和長度，不含內容），再出錯就看得出它是改用
文字回答、只推理沒回答，還是什麼都沒回。

Two fixes went in anyway. First, the Ask prompt used to end by asking for "a JSON object", with a template of its
shape, while the request forces a tool call, so it asked for two ways of answering at once; it now just tells the
model to answer with the `answer_with_citations` tool, as the `map_thesis_impact` prompt does. Second, when a model
stops without calling the tool, the error lists what it returned (block types and sizes, never the text), so a
recurrence will show whether the model answered in prose, reasoned without answering, or returned nothing.

## 7. 步驟 / Steps

每一版做完就停，等你說「下一版」。會花錢的版本先估金額、問過你才跑；建立新資料庫之前也會先問。只做英文以後，R4 要用
英文段落比較，所以排到 R5、R6 之後。R8 做完後回到 10.02。

Each version stops when it is done and waits for you to say "next version". Versions that cost money are estimated and
run only after you approve, and so is creating any new database. With English only, R4 compares the models on the
English segments, so it now comes after R5 and R6. After R8, work returns to 10.02.

| 版本 | 做什麼 | What it does | 花費 Cost |
|---|---|---|---|
| R1 | 接上 DeepInfra（程式和測試） | Connect DeepInfra (code and tests) | $0 |
| R1b | 實測強制指定工具、快取、Flash 能否關推理、Ask 按鈕 | Test forced tool calls, caching, turning off Flash's reasoning, and the Ask button | < $0.1（實際 actual ≈ $0.09） |
| R2 | 加上檢查：開發軌只能在 dev 資料庫跑，正式資料庫只接受指定模型 | Add the checks: development runs stay in the dev database, and the main databases accept only the assigned model | $0 |
| R3 | 重建中文分段：換掉 id 6、加入 8 份新文件、用 Sonnet 5 重新分段、對齊評估案例；不抽取 | Rebuild the Chinese segments: replace id 6, add 8 new documents, re-segment on Sonnet 5, re-align the test cases; no extraction | ≈ $1 |
| R5 | 建英文資料庫，匯入 26 份，搬分段和評估案例 | Build the English database, import 26 documents, carry over segments and test cases | $0 |
| R6 | 英文抽取 prompt（用 Flash 試） | English extraction prompt (tried on Flash) | < $1 |
| R4 | 用英文比較三組（Sonnet 5、Flash 不開推理、Flash 開推理），只跑 30 個人工標註的段落，各跑 3 次；跑完你決定 D4 | Compare three setups in English (Sonnet 5, Flash with reasoning off, Flash with reasoning on) on the 30 hand-labelled segments, three runs each; you then settle D4 | ≈ $1–4 |
| R7 | 英文完整抽取，模型照 D4 | Full English extraction on the model chosen in D4 | Flash ≈ $0.1–3；Sonnet 5 ≈ $4–14 |
| R8 | 英文重做檢索 | Rebuild English retrieval | $0（免費額度 free tier） |

### 各版要做的事 / What Each Version Does

下面照實際執行的順序，列出每一版要做的事。每一版做完照樣停下來，等你說「下一版」；R1b 和 R4 的結果可能讓後面幾版
需要調整，到時會先說明。

The work items below follow the order in which the versions run. Each version still stops and waits for you to say
"next version". R1b's and R4's results may call for changes to later versions; any change is explained first.

#### R1 接上 DeepInfra / Connect DeepInfra（$0）

| # | 工作項目 | Work item |
|---|---|---|
| 1 | 新增 `DeepInfraProvider`，繼承 `ClaudeProvider`，讀 `DEEPINFRA_API_KEY`、`DEEPINFRA_MODEL`（預設 Flash-1017）、`DEEPINFRA_BASE_URL`、推理開關（R1 時是 `DEEPINFRA_REASONING_EFFORT`，R1b 改成 `DEEPINFRA_THINKING_BUDGET`，預設 0 不開） | Add `DeepInfraProvider`, a subclass of `ClaudeProvider` that reads `DEEPINFRA_API_KEY`, `DEEPINFRA_MODEL` (default Flash-1017), `DEEPINFRA_BASE_URL` and a reasoning switch (`DEEPINFRA_REASONING_EFFORT` in R1, replaced in R1b by `DEEPINFRA_THINKING_BUDGET`, default 0, reasoning off) |
| 2 | `ClaudeProvider` 小改：可從外面傳入 client 和 max_tokens、新增 `request_options()`、錯誤訊息改用 `display_name`；Claude 的行為不變 | Small changes to `ClaudeProvider`: it accepts a client and max_tokens from outside, gains `request_options()`, and names itself through `display_name` in errors; Claude behaves exactly as before |
| 3 | `config.py` 加 `LLMProviderName.DEEPINFRA`，`factory.py` 依設定建立它；前端的 `llm_provider` 型別加上 `"deepinfra"` | Add `LLMProviderName.DEEPINFRA` to `config.py` and build it in `factory.py`; add `"deepinfra"` to the frontend's `llm_provider` type |
| 4 | 測試：DeepInfra 六個、Claude 一個，全部用假的 client | Tests: six for DeepInfra and one for Claude, all with a fake client |
| 5 | 版本表 `week-10-versions.md` 插入 R1–R8 | Add R1–R8 to the version table in `week-10-versions.md` |
| 驗證 Check | 後端測試全過、前端 lint 乾淨；不打 API | Backend tests pass and the frontend lint is clean; no API calls |

#### R1b 實測 / Live Checks（< $0.1，⚠）

| # | 工作項目 | Work item |
|---|---|---|
| 前置 Before | 你把 DeepInfra 的 key 貼進 `.env` 的 `DEEPINFRA_API_KEY` | You put the DeepInfra key into `DEEPINFRA_API_KEY` in `.env` |
| 1 | 寫一支小探測腳本，用 Flash 每項打一兩次：強制指定工具、快取（同一前綴連打兩次，看第二次有沒有快取讀取）、關推理有沒有效、開推理時能不能強制指定工具、多輪工具呼叫（Week 10 的 agent 要用） | Write a small probe script that calls Flash once or twice per question: forced tool calls; caching (the same prefix twice, checking the second call for cache reads); whether reasoning turns off; whether a forced tool call works with reasoning on; multi-turn tool use, which Week 10's agent needs |
| 2 | 依結果調整 provider，例如推理開關改用 Claude 格式的 `thinking`，或拿掉不支援的快取標記 | Adjust the provider to the results, for example switching the reasoning control to Claude's `thinking` field or dropping unsupported cache markers |
| 3 | 查 Ask 按鈕（D6）：用 Sonnet 5 重現 `stop_reason='end_turn'` 的錯誤，找出原因並修好 | Fix the Ask button (D6): reproduce the `stop_reason='end_turn'` error on Sonnet 5, find the cause and fix it |
| 4 | 實測結果和實際花費寫回這份文件 | Record the results and the actual spend in this document |
| 註 Note | 強制指定工具不能用（或開推理時不能用），「自動呼叫工具＋檢查＋重試」的備案另切一版 R1c | If forced tool calls do not work, or not with reasoning on, the "auto tool + check + retry" fallback gets its own version, R1c |
| 結果 Result | 完成 2026-12-12，實際花費約 $0.09。三個問題的答案見 §4，Ask 見 D6。provider 改用 `{"type": "any"}` 強制工具、用 `thinking` 開推理；Ask 的 prompt 結尾改成指名工具；沒用工具就結束時，錯誤訊息列出回應的區塊。強制指定工具可用，不需要 R1c | Done 2026-12-12 for about $0.09. §4 has the three answers and D6 the Ask findings. The provider forces the tool with `{"type": "any"}` and turns reasoning on with `thinking`; the Ask prompt now ends by naming the tool; an answer without the tool call is reported by its blocks. Forced tool calls work, so R1c is not needed |

#### R2 防混用檢查 / The Mixing Guard（$0）

| # | 工作項目 | Work item |
|---|---|---|
| 1 | 新增執行模式設定 `LLM_RUN_MODE`：`dev`（預設）或 `final` | Add a run-mode setting, `LLM_RUN_MODE`: `dev` (the default) or `final` |
| 2 | 建立模型連線時檢查：`dev` 只能連 `ai_radar_dev`；`final` 只能用允許清單上的模型（Sonnet 5、Flash-1017）；mock 不受限 | Check when the model connection is created: `dev` may connect only to `ai_radar_dev`; `final` may use only the allow-listed models (Sonnet 5, Flash-1017); mock is exempt |
| 3 | 擋下時，錯誤訊息寫清楚原因和改法 | When a run is refused, the error says why and how to fix it |
| 4 | 從 `ai_radar` 複製出 `ai_radar_dev`（建資料庫前先問你） | Copy `ai_radar` into `ai_radar_dev`, asking you before creating it |
| 5 | 測試：每種組合都正確放行或擋下 | Tests: every combination is allowed or refused correctly |
| 結果 Result | 程式完成 2026-12-13，$0。檢查放在 `build_llm_provider()`，所有呼叫模型的地方都經過它；API 被擋時回 409，訊息寫明原因和改法。Ask 只讀不寫，所以不檢查。資料庫只讀名稱，密碼不會出現在錯誤訊息裡。新測試 23 個。`ai_radar_dev` 同日從 `ai_radar` 複製建立，遷移版本和各表筆數都跟來源一致 | Code done 2026-12-13 for $0. The check sits in `build_llm_provider()`, which every model call goes through; the API answers a refusal with 409 and a message that says why and how to fix it. Ask writes nothing, so it is not checked. Only the database name is read, so the password never reaches an error message. 23 new tests. `ai_radar_dev` was copied from `ai_radar` the same day; its migration version and row counts match the source |

#### R3 重建中文分段 / Rebuild the Chinese Segments（≈ $1，⚠）

| # | 工作項目 | Work item |
|---|---|---|
| 1 | 先備份 `ai_radar` | Back up `ai_radar` first |
| 2 | id 6 換成 `2493.txt` 的全文，id 不變 | Replace id 6 with the full text of `2493.txt`, keeping the id |
| 3 | 加入資料庫還沒有的 8 份文件 | Add the 8 documents the database does not have yet |
| 4 | 用 Sonnet 5 重新分段有英文的 26 份；只分段、不抽取 | Re-segment the 26 documents that have English, on Sonnet 5; segmentation only, no extraction |
| 5 | 對齊評估案例（golden 20 個、held-out 21 個）；跟新分段對不上的，程式擋下，逐筆對齊並寫明原因 | Re-align the test cases (20 golden, 21 held-out); any that no longer match a segment are stopped and aligned one by one, with the reason recorded |
| 6 | 舊的 5 個 legacy 案例不搬：id 2 沒有英文，id 6 換成了全文 | The 5 legacy cases are not carried over: id 2 has no English, and id 6 becomes the full text |
| 驗證 Check | 26 份都有分段，30 個標註段落都剛好對上一段 | All 26 documents are segmented and all 30 labelled segments match exactly one segment |
| 結果 Result | 完成 2026-12-13，實際 $0.58。26 份用 Sonnet 5 分成 557 段（版本 `v2`），每段都從行首開始。golden 的 9 段原本就對齊；held-out 有 3 段要調整（d12 合併 1 段，d16、d19 各切出 1 段），紀錄在 `outputs/r3/`。第 16 份原文把開頭 8,609 字整段重複了一次，你決定刪掉重複的部分，資料庫裡的副本從 17,294 字剩 8,685 字，再重新分段。held-out 的 S17 標註「矽品」對不到公司，你決定加別名 矽品 → ASE（英文的 SPIL 也一起加）。golden 的 dev／test 分組照標註表補回（9.5 的 dump 全標成 dev）。結果：golden 20 個、held-out 17 個案例加 9 段無訊號，全部剛好對上一段（held-out 原本 18 個，S17 兩筆因別名變成同一家公司，合成一個）。已知限制：有 39 段在 30 字以下，多是圖表標題，也有和內容分開的小節標題；都不在評估集裡，決定不修 | Done 2026-12-13 for $0.58. Sonnet 5 split the 26 documents into 557 segments (version `v2`), each starting a line. The 9 golden paragraphs already lined up; 3 held-out segments needed adjusting (one merged in d12, one cut out in each of d16 and d19), logged in `outputs/r3/`. Document 16 repeated its first 8,609 characters; at your decision the repeat was cut, taking the database copy from 17,294 to 8,685 characters, and it was re-segmented. Held-out S17 named 矽品, which resolved to no company; at your decision the alias 矽品 → ASE was added, with the English SPIL alongside. The golden dev/test split was restored from the label set, since the 9.5 dump had marked every case dev. Result: 20 golden cases, 17 held-out cases and 9 no-signal segments, each exactly one segment (held-out had 18; S17's two labels became one company through the alias and were merged). Known limitation: 39 segments are 30 characters or shorter, mostly figure captions but also section headings split from their text; none is in the evaluation set, so they are left as they are |

#### R5 英文資料庫 / The English Database（$0）

| # | 工作項目 | Work item |
|---|---|---|
| 1 | 從 `ai_radar` 複製出 `ai_radar_en`（建資料庫前先問你） | Copy `ai_radar` into `ai_radar_en`, asking you before creating it |
| 2 | 功率元件那份英文的第 56 行拆回兩行，確認 26 份都逐行對齊 | Split line 56 of the power-semiconductor English back into two lines and confirm that all 26 files align line by line |
| 3 | 新腳本 `import_translated_corpus.py`：26 份英文全文換進對應的 id，語言標成英文；沒有英文的 id 2、7 移除 | New script `import_translated_corpus.py`: put each English text under its Chinese original's id and mark it as English; remove ids 2 and 7, which have no English |
| 4 | 照行號把分段搬到英文：重算每段的起訖位置和開頭摘句，公司對應沿用 | Carry the segments over by line number: recompute each segment's offsets and anchor, keeping its company mapping |
| 5 | 評估案例的段落原文換成英文，標註欄位（公司、節點、類型、情緒等）原樣沿用 | Replace each test case's segment text with the English, keeping the labelled fields (company, node, type, sentiment and so on) as they are |
| 6 | `ai_radar_dev` 改從 `ai_radar_en` 重新複製（先問你） | Re-copy `ai_radar_dev` from `ai_radar_en`, asking you first |
| 註 Note | 第 16 份的英文也要在同一處截斷：中文從第 236 行中間開始重複，英文第 236 行同樣是前一句的結尾接上全文第一行，切在第一行重新出現的地方 | Document 16's English must be cut at the same place: the Chinese repeat starts mid-way through line 236, and English line 236 likewise ends one sentence and then restarts the first line, so the cut goes where the first line reappears |
| 驗證 Check | 每份的段數跟中文一樣；抽查幾段中英對照；30 個標註段落（golden 9 段、held-out 21 段）都對上英文段落 | Each document has as many segments as in Chinese; a few segments are spot-checked against the Chinese; all 30 labelled segments (9 golden, 21 held-out) match an English segment |
| 結果 Result | 完成 2026-12-13，$0，沒有呼叫模型。功率元件英文第 56 行在「; 」拆成兩行後，26 份都逐行對齊（行數和空行位置都跟中文一樣，腳本不一致就擋下）。第 16 份英文用同一個函式截在開頭重複處。26 份換成英文全文、英文標題、語言 `en`；id 2、7 連同 2 個 chunk 移除。557 段照行號搬過去，每份段數跟中文完全一樣，每段都從行首開始、前後相接。golden 20 個換成同一行的英文，held-out 17 個換成同一段的英文，標註不動；30 個標註段落都剛好對上一段。中文的抽取結果全部清掉（訊號 333、抽取 29 次、評估 24 次及 371 筆結果、週報 1、thesis 影響 1、legacy 案例 5），因為它們引用的是中文原文；`ai_radar` 裡都還在。保留 thesis 範例和 4 個假設；154 個中文 chunk 留給 R8。另外查了公司對應：256 段有公司，中文原文提到該公司的有 172 段，英文 179 段；只有 1 段中文有提、英文沒有，原因是英文把 營邦 寫成 AIC，而 AIC 刻意不當別名。`ai_radar_dev` 已改從 `ai_radar_en` 重新複製。給後面的提醒：標註表和 `seed_golden_cases.py` 的定位文字是中文，不能對英文資料庫重跑；R4 的 1b 在英文資料庫要用段落編號找 held-out 的 21 段（R5 保持編號跟中文一致） | Done 2026-12-13 for $0, with no model call. Once line 56 of the power-semiconductor English was split at its "; ", all 26 files aligned line by line (same line count and same blank lines as the Chinese; the script refuses any file that does not). Document 16's English was cut where its opening repeats, by the same function as the Chinese. The 26 documents now hold the English text, the English title and language `en`; ids 2 and 7 were removed with their 2 chunks. The 557 segments were carried by line number: every document has exactly as many segments as in Chinese, and every segment starts a line and meets the next. The 20 golden cases took the English of the same line and the 17 held-out cases the English of the same segment, with their labels unchanged; all 30 labelled segments match exactly one segment. Every Chinese extraction result was cleared (333 signals, 29 extraction runs, 24 evaluation runs with 371 results, 1 weekly report, 1 thesis impact, 5 legacy cases), since they cite the Chinese text; `ai_radar` still has them all. The sample thesis and its 4 assumptions stay; the 154 Chinese chunks wait for R8. Company mapping was checked as well: of the 256 segments with a company, the Chinese names it in 172 and the English in 179; only one names it in Chinese but not in English, because the English writes 營邦 as AIC, which is deliberately not an alias. `ai_radar_dev` was re-copied from `ai_radar_en`. For later versions: the worksheet and `seed_golden_cases.py` locate text in Chinese and cannot be re-run against the English database; on it, R4 item 1b finds the 21 held-out segments by segment number, which R5 kept the same as the Chinese |

#### R6 英文 prompt / English Prompts（< $1，⚠）

| # | 工作項目 | Work item |
|---|---|---|
| 1 | 抽取 prompt 出英文版 v1.9-en：規則逐條翻譯、不增不減；摘要改寫英文；中文的標題提示換成英文對應 | English extraction prompt v1.9-en: rules translated one for one, nothing added or dropped; summaries in English; the Chinese title cues replaced by English equivalents |
| 2 | Week 10 判斷 thesis 的 prompt（`map_thesis_impact`）也出英文版 | The Week 10 thesis-judging prompt (`map_thesis_impact`) gets an English version too |
| 3 | 兩個都登記成新的 prompt 版本 | Register both as new prompt versions |
| 4 | 在 `ai_radar_dev` 用 Flash 試跑幾段，檢查格式和輸出語言 | Try a few segments on Flash in `ai_radar_dev`, checking the format and the output language |
| 註 Note | 分段和 Ask 的 prompt 本來就是英文，不用改 | The segmentation and Ask prompts are already in English and stay as they are |
| 結果 Result | 完成 2026-12-13，實際約 $0.005（Flash）。抽取 prompt 33 條規則逐條翻成英文（v1.9-en）：summary 改寫英文；財報摘要的提示改用英文標題的 "Earnings Call Summary"；全形標點那幾條改成保留彎引號和破折號（英文語料沒有全形標點，有 23 份用了彎引號或破折號）。`map_thesis_impact` 也逐條翻成英文。換掉中文版之前，先把它以 v1.8 登記進 `ai_radar`，這只表示「最後一版中文 prompt」，不代表舊的 333 筆訊號是它產生的。v1.9-en 登記進 `ai_radar_en`，`ai_radar_dev` 再從它重新複製。另外發現英文資料庫的段落主詞有 239 個是中文，新腳本 `translate_segment_subjects.py` 把它們換成英文：有對到公司的 161 個用公司英文名（營邦用譯文的 AIC），沒對到的 78 個（40 種）用對照表，譯名都對過英文語料；公司對應不變。試跑：Flash 在 `ai_radar_dev` 跑 12 段（標註集以外，涵蓋法說會 3、研討會 3、週報 3、Computex 2、公司評論 1），沒有失敗；抽出 29 個訊號，grounding 擋下 0 個，summary 全是英文；法說會摘要的 7 個訊號都判成 secondary，節點都在清單裡。有公司名稱的 19 個訊號中 15 個對到公司，對不到的 Kuo Toong International 和 Capxon 本來就不在公司表裡。thesis prompt 的版本登記留到 10.02（需要遷移），英文資料庫裡 4 個 thesis 假設還是中文，也留到 10.02。中文資料庫的抽取 prompt 從此會顯示 DRIFT，因為程式裡只剩英文版；D1 定了不再做中文抽取，所以這是預期的 | Done 2026-12-13 for about $0.005 on Flash. The extraction prompt's 33 rules were translated one for one (v1.9-en): summaries in English; the earnings-call-summary cue now uses the English titles' "Earnings Call Summary"; the full-width punctuation rules became a rule to keep curly quotes and dashes (the English corpus has no full-width punctuation, and 23 documents use curly quotes or dashes). `map_thesis_impact` was translated rule for rule as well. Before the Chinese version was replaced it was recorded in `ai_radar` as v1.8, a label meaning only "the last Chinese prompt", not proof that it produced the old 333 signals. v1.9-en was recorded in `ai_radar_en`, and `ai_radar_dev` was re-copied from it. The English database also turned out to hold 239 Chinese segment subjects; a new script, `translate_segment_subjects.py`, put them in English: the 161 matched to a company take its English name (營邦 becomes AIC, as the translation writes it), and the 78 unmatched (40 kinds) come from a table whose names were checked against the English corpus; the company matches are unchanged. Trial: Flash ran 12 segments in `ai_radar_dev`, all outside the labelled set (3 earnings calls, 3 seminar, 3 weekly, 2 Computex, 1 company review), with no failures; it found 29 signals, grounding rejected none, and every summary was English; the earnings-call summaries' 7 signals were all judged secondary, and every node was on the list. 15 of the 19 signals naming a company resolved; the two that did not, Kuo Toong International and Capxon, are not in the company table. Registering the thesis prompt waits for 10.02, which needs a migration; so do the 4 thesis assumptions, which are still Chinese in the English database. The Chinese database will now report DRIFT for extraction, since the code holds only the English prompt; D1 rules out Chinese extraction, so this is expected |

#### R4 英文比較三組 / Comparing Three Setups in English（≈ $1–4，⚠）

| # | 工作項目 | Work item |
|---|---|---|
| 1 | 抽取腳本加「只跑標註段落」的選項 | Give the extraction script an option to run only the labelled segments |
| 1b | 評分腳本改讀 `v2`：`score_golden_cases.py`、`score_holdout.py` 寫死了 `"v1"`；`score_holdout.py` 還用 9.x 的段落編號（`select_holdout_segments.py`）找 held-out 的 21 段，要改成用標註表的原文找。R3 沒改，因為只改版本名稱會讓它對到錯的段落 | Point the scoring scripts at `v2`: `score_golden_cases.py` and `score_holdout.py` hard-code `"v1"`, and `score_holdout.py` finds the 21 held-out segments by 9.x numbers (`select_holdout_segments.py`); it must find them by the worksheet's text instead. R3 left them alone, because changing only the version name would match the wrong segments |
| 2 | 在 `ai_radar_dev`，三組各把 30 段跑 3 次，每次呼叫都計時：Sonnet 5、Flash 不開推理、Flash 開推理（用 `DEEPINFRA_THINKING_BUDGET` 打開，預算跑前先跟你確認） | In `ai_radar_dev`, run the 30 segments three times on each setup, timing every call: Sonnet 5, Flash with reasoning off, Flash with reasoning on (set with `DEEPINFRA_THINKING_BUDGET`, its budget agreed with you before the run) |
| 3 | 用整組標註資料（golden 20 個、held-out 17 個案例加 9 段無訊號）算一次，不分 dev／test：recall、precision、無訊號段落的 false positive、失敗次數、成本、延遲中位數；3 次的波動寫成最小值到最大值，比對只看公司、節點、類型 | Score the whole labelled set once (20 golden and 17 held-out cases plus 9 no-signal segments), with no dev/test split: recall, precision, false positives on no-signal segments, failures, cost and median latency; the spread of the three runs as a min–max range, matching on company, node and type only |
| 4 | 三組並排成一張表給你決定 D4，結果寫回這份文件 | Put the three side by side in one table for you to settle D4, and record the outcome here |
| 5 | 英文結果跟標註對不上的地方，逐筆查是不是譯文的問題 | Wherever English results disagree with the labels, check each case for a translation problem |
| 註 Note | 這組資料用來選模型後，就不再拿它調 prompt | Once this set has chosen the model, it is not used to tune prompts |
| 結果 Result | 跑完 2026-12-14，實際約 $0.83（Sonnet 5 $0.67，Flash 兩組合計最多 $0.16）。第 1 項改了做法：不在抽取腳本加選項，而是新增只讀的 `extract_labelled_segments.py`，結果存成 `outputs/r4/` 的 JSON；因為產品顯示每份文件最新一次成功的抽取，只跑幾段的紀錄存進資料庫會蓋掉整份文件的訊號。評分腳本加了 `--version`（預設 v2）和 `--recorded`；held-out 在 v2 用 R3 定位的 21 段，v1 照舊抽樣。270 次呼叫沒有失敗，grounding 擋下 0 個。37 個案例、3 次的範圍：Flash 不開推理 recall 0.46–0.70、precision 0.26–0.34、9 段無訊號抽出 9–10 個；Flash 開推理（預算 2,048）recall 0.68–0.84、precision 0.39–0.46、無訊號 5 個；Sonnet 5 recall 0.62–0.73、precision 0.40–0.46、無訊號 6–8 個。每輪 30 段的費用 $0.02／$0.03／$0.22，延遲中位數 2.0／5.9／4.3 秒。開推理的 Flash 和 Sonnet 5 範圍重疊，n 小，只能說不比 Sonnet 5 差，不能說比較好。三組都漏掉的 5 個案例和三組都會抽東西的 3 段無訊號段落逐筆對過中英文，翻譯都忠實，差別在標註的判讀（例如 Tesla 段標成產能擴張、模型讀成資本支出），不是翻譯造成的。precision 偏低的主因是模型抽出標註沒有的訊號，或公司和節點對、類型不同。你在 2026-12-14 定了 D4：Flash 開推理 | Ran 2026-12-14 for about $0.83 (Sonnet 5 $0.67; the two Flash setups at most $0.16 together). Item 1 changed: rather than an option on the extraction script, a new read-only `extract_labelled_segments.py` saves JSON in `outputs/r4/`, because the product shows each document's newest successful extraction and a run over a few segments stored there would replace the whole document's signals. The scorers gained `--version` (default v2) and `--recorded`; held-out uses R3's 21 positions under v2, and v1 keeps the draw. 270 calls, no failures, no grounding rejections. Over 37 cases, the range across three runs: Flash with reasoning off, recall 0.46–0.70, precision 0.26–0.34, 9–10 signals on the 9 no-signal segments; Flash with reasoning on (budget 2,048), recall 0.68–0.84, precision 0.39–0.46, 5 on no-signal; Sonnet 5, recall 0.62–0.73, precision 0.40–0.46, 6–8 on no-signal. Cost per pass of 30 segments $0.02 / $0.03 / $0.22; median latency 2.0 / 5.9 / 4.3 seconds. Flash with reasoning and Sonnet 5 overlap and n is small, so Flash is no worse than Sonnet 5 here, not better. The 5 cases every setup missed and the 3 no-signal segments every setup extracted from were checked against the Chinese: the translation is faithful in each, and the gap is how the label was read (the Tesla segment labelled as capacity expansion, read by the models as capex), not the translation. Precision is low mainly because the models produce signals the labels do not have, or get company and node right with a different type. you settled D4 on 2026-12-14: Flash with reasoning on |

#### R7 英文完整抽取 / Full English Extraction（Flash ≈ $0.1–3；Sonnet 5 ≈ $4–14，⚠）

| # | 工作項目 | Work item |
|---|---|---|
| 1 | 先用 D4 選的模型跑一兩份，量出實際花費，再問你 | Run one or two documents on the model chosen in D4 to measure the real cost, then ask you |
| 2 | 在 `ai_radar_en` 用 `final` 模式跑完 26 份 | Run all 26 documents in `ai_radar_en` in `final` mode |
| 3 | 失敗的段落重跑，確認每份都有成功的抽取 | Re-run failed segments and confirm that every document has a successful extraction |
| 4 | 跑評估腳本，算出寫進報告的正式數字；履歷第 1 條要的是「26 份報告 → 幾筆訊號、grounding 擋下幾筆」 | Run the scoring scripts for the figures that go into the report; resume bullet 1 needs "26 reports → N signals, M rejected by grounding" |
| 5 | 在畫面上看一遍：signal 清單和首頁數字都換成英文的新結果 | Check the screens: the signal lists and the home-page counts show the new English results |
| 結果 Result | 完成 2026-12-14，Flash 開推理（預算 2,048），費用上限約 $0.68（照定價、每次呼叫以 R4 平均快取 2,231 token 計；實際走折扣價會更低），比估計的 $0.5 高，因為推理讓輸出變長（67 萬 token）。開跑前備份 `ai_radar_en`；抽取紀錄多存一個 `thinking_budget`，因為 R4 裡同一個模型開不開推理分數不同，只看模型名稱分不出來。先跑 d21、d25 再問你，其餘 24 份接著跑，共約 70 分鐘。26 份全部成功、557 段沒有失敗：grounding 前 1,365 個、擋下 5 個，去重後存 1,052 個訊號；summary 和原文引用都沒有中文。正式準確率還是 R4 的範圍（n = 37）；這次的抽取拿來對同一組標註，recall 0.78（29/37）、precision 0.44（29/66）、9 段無訊號抽出 5 個，都在 R4 開推理那組的範圍內。有公司名稱的 763 個訊號中 149 個（20%）對不到公司，多數是公司表 87 家以外的公司；真正漏掉的別名只有「-KY」後綴（Zhen Ding、BizLink，11 個），留到 10.02。畫面：首頁顯示 26 份來源、1,052 個訊號，TSMC 頁的訊號和來源標題都是英文。人工審核（2026-12-14，$0）：每份文件抽 1 個、再加 14 個，共 40 個對照原文，30 個完全正確、7 個部分對、3 個錯；沒有捏造的公司或數字（summary 裡原文沒有的 3 個數字，2 個是模型加總或相乘、1 個是把「一半」寫成 50%）。已知限制，不重跑，因為標註集選完模型後不拿來調 prompt：(1) 總體經濟段落抽出和 AI 供應鏈無關或空泛的訊號，沒有公司也沒有節點的 49 個，多在 d19、d31、d18、d30；(2) 證據只引用一半，例如 summary 寫毛利率從 X 升到 Y、證據只有 Y，短於 40 字的 30 個證據裡約 10 個撐不起 summary；grounding 只檢查證據在原文裡，不檢查 summary；(3) 少數節點選錯，另有 1 個用了清單外的 "Memory"；(4) 採購價上漲有時標 pricing_pressure、有時標 pricing_power；(5) 文中點名受惠公司時 company 有時留空；(6) evidence_directness 95% 是 direct、salience 54% 是 high，幾乎沒有區分度。10.02 可做、不用重跑的：補「-KY」別名後重新對應公司；列表把沒有公司也沒有節點的訊號排在後面 | Done 2026-12-14 on Flash with reasoning on (budget 2,048), for at most about $0.68 (at list price, counting R4's average of 2,231 cached tokens per call; the discounted rate is lower). That is above the $0.5 estimate, because reasoning lengthens the output (670,000 tokens). `ai_radar_en` was backed up first, and each extraction run now also records `thinking_budget`, since in R4 the same model scored differently with reasoning on and off and the model name alone cannot tell them apart. d21 and d25 ran first and you were asked; the other 24 followed, about 70 minutes in all. All 26 documents and all 557 segments succeeded: 1,365 signals before grounding, 5 rejected, 1,052 stored after deduplication; no summary or quoted evidence contains Chinese. The official accuracy stays R4's range (n = 37); scored on the same labels, this run gives recall 0.78 (29/37), precision 0.44 (29/66) and 5 signals on the 9 no-signal segments, all inside the R4 range for reasoning on. Of the 763 signals naming a company, 149 (20%) resolve to none, mostly companies outside the 87 in the table; the only missing aliases are the "-KY" suffix (Zhen Ding and BizLink, 11 signals), left for 10.02. Screens: the home page shows 26 sources and 1,052 signals, and the TSMC page shows English signals and source titles. Manual review (2026-12-14, $0): 1 signal per document plus 14 more, 40 in all, checked against the source: 30 fully correct, 7 partly right, 3 wrong; no invented company or figure (of the 3 summary numbers absent from the source, 2 are the model's own sums or products and 1 writes "half" as 50%). Known limitations, not re-run, because the labelled set is not used to tune prompts once it has chosen the model: (1) macroeconomic passages yield signals that are off-topic or vague, 49 with neither company nor node, mostly in d19, d31, d18 and d30; (2) evidence covers half the claim, e.g. the summary says margin rises from X to Y and the evidence holds only Y; of the 30 quotes under 40 characters about 10 cannot support their summary; grounding checks that the evidence is in the source, not the summary; (3) a few wrong nodes, plus 1 signal using "Memory", which is not on the list; (4) rising purchase prices are tagged pricing_pressure in some signals and pricing_power in others; (5) company is sometimes left empty when the text names the companies that benefit; (6) evidence_directness is direct 95% of the time and salience high 54%, so they barely discriminate. For 10.02, with no re-run: add the "-KY" aliases and re-resolve companies; list signals with neither company nor node last |

#### R8 英文重做檢索 / Rebuild English Retrieval（$0，免費額度 free tier）

| # | 工作項目 | Work item |
|---|---|---|
| 1 | 刪掉英文資料庫裡舊的中文 chunk，26 份英文重新切 chunk、算 embedding | Delete the old Chinese chunks from the English database, then re-chunk the 26 English documents and compute their embeddings |
| 2 | 用英文在 Ask 問一兩題，確認引用的來源正確 | Ask one or two questions in English and confirm the citations point at the right sources |
| 2b | 到時決定：履歷第 2 條的 recall@5 67%→77% 量的是中文語料，換成英文後就不再描述產品。建議把 30 題 held-out 問題翻成英文（正確答案是文件編號，可直接沿用），同樣兩組設定重量一次（免費額度） | Decide here: resume bullet 2's recall@5 67%→77% was measured on the Chinese corpus and stops describing the product once it is English. Suggested: translate the 30 held-out questions (their answers are document ids, which carry over) and measure the same two configurations once more, on the free tier |
| 3 | 回到 10.02 | Return to 10.02 |
| 結果 Result | 完成 2026-12-14，$0（Voyage 免費額度）；Ask 試問用 Flash，約 $0.01。先備份 `ai_radar_en`，刪掉 154 個中文 chunk。英文是中文的 2.58 倍字數，所以改用 2,000 字、重疊 250 切 chunk，讓每塊的內容量跟 9.7 量過的中文 800 字相當：26 份共 205 塊，全部加上標題並算好 embedding（16.5 分鐘）。BM25 不用改：英文單字原樣轉小寫，jieba 只處理中文；沒有詞幹還原，也沒有英文停用詞。2b 做了：30 題 held-out 翻成英文，存在新檔 `retrieval_eval_set_en.py`，題號不變，連出題者原本的誤解也照翻。標註沿用中文版，因為譯文逐行對齊；d7 沒有英文版，從 H21 拿掉。新加入文件池的 9 份（d6 全文、d25–d32）每題都用公司名和主題詞搜尋、讀過段落後判斷，標準跟中文標註一樣，16 題因此有變。這些都在跑任何英文檢索之前定好，載入時會檢查。新腳本 `build_baseline_variant.py` 用同樣的 chunk 邊界建一份不加標題的 embedding，當作基準；`run_retrieval_eval.py` 加了 `--lang en`。結果（n = 30，文件池 26 份、205 塊）：基準 macro recall@5 0.643、micro 0.609、hit rate 0.867；產品設定（加標題 + hybrid）0.664、0.623、0.900。3 題變好、2 題變差、25 題不變，差 2.1 個百分點，一題就值 3.3 個百分點，所以分不出是不是雜訊。只用沿用的標註算是 0.667 → 0.717。這是新文件池上的新數字，不是重現 9.7。履歷第 2 條的 67%→77% 量的是中文語料，不能再拿來描述英文產品。Ask 用英文問兩題：Micron 那題的引用都指向法說會摘要（d21），同業內容有標明不是 Micron 說的。CoWoS 那題內容合理，但引用全部消失；重問兩次都一樣。原因是 Flash 從同一份來源引多段時，會自己把編號寫成 S3-1、S3-2，`build_ask_response` 對不到編號就默默丟掉。已修（2026-12-14）：先找完全相同的編號，找不到再看是不是「來源編號＋分隔符號＋任何標籤」，是就對回那個來源。第一版只處理數字（S3-1），實測下一次 Flash 改用文字標籤（S3-die-size），引用又全掉，所以改成看形狀不看標籤；沒有分隔符號的 S31 不會被當成 S3。仍然對不到的會記一筆警告，不再默默丟掉。新增 6 個測試；重問一次，14 個引用全部保留並對到正確的 chunk。另外，產品的 `source_index_service.py` 還是預設 800/100，從畫面重新索引一份文件會切成不同大小。 | Done 2026-12-14 for $0 on Voyage's free tier, plus about $0.01 on Flash for the Ask check. `ai_radar_en` was backed up and its 154 Chinese chunks deleted. The English is 2.58 times the Chinese character count, so chunks are now 2,000 characters with a 250-character overlap, holding about as much content as the 800 Chinese characters measured in 9.7: 205 chunks over 26 documents, all titled and embedded (16.5 minutes). BM25 needs no change: English words are kept as-is in lowercase and jieba touches only Chinese; there is no stemming or English stopword list. 2b was done. The 30 held-out questions were translated into a new file, `retrieval_eval_set_en.py`, keeping their ids and the author's own misconceptions. The Chinese labels carry over, since the translation is line-aligned; d7 has no English version and leaves H21. The 9 documents new to the pool (d6's full text and d25–d32) were checked for every question by company and topic search and by reading the passages, to the Chinese labels' standard, which changed 16 questions. All of this was fixed before any English retrieval ran, and the set is checked when it loads. A new script, `build_baseline_variant.py`, embeds the same chunk boundaries without titles as the baseline; `run_retrieval_eval.py` gained `--lang en`. Results (n = 30, 26 documents, 205 chunks): baseline macro recall@5 0.643, micro 0.609, hit rate 0.867; the product setup (titles plus hybrid) 0.664, 0.623, 0.900. 3 questions improved, 2 got worse and 25 stayed the same: a 2.1-point gap where one question is worth 3.3 points, so it cannot be told from noise. On the carried-over labels alone it is 0.667 → 0.717. This is a new figure on a new pool, not a reproduction of 9.7. Resume bullet 2's 67%→77% was measured on the Chinese corpus and no longer describes the English product. Ask, two English questions: the Micron answer's citations all point at the earnings-call summary (d21) and it labels peer material as not Micron's. The CoWoS answer reads well but lost every citation, on two re-asks as well: when Flash quotes one source several times it numbers the excerpts S3-1, S3-2, and `build_ask_response` silently drops any id it cannot match. Fixed 2026-12-14: an exact id is tried first, then the shape "source id, separator, any label", which maps back to that source. The first version handled only numbers (S3-1); on the next live call Flash used word labels (S3-die-size) and every citation was lost again, so the rule keys on the shape rather than the label; S31, with no separator, is never read as S3. An id that still matches nothing is logged as a warning instead of vanishing. 6 new tests; on a re-ask all 14 citations were kept and mapped to the right chunks. Also, the product's `source_index_service.py` still defaults to 800/100, so re-indexing a document from the app would chunk it at a different size. |
| 引用根源修正 Citation spec fix | 完成 2026-12-14，Flash 約 $0.09。原因在規格不清楚：引用清單的 `citation_id` 沒有說明，字面像「這筆引用自己的編號」，prompt 也只規定內文的 [S1]；同一批回答裡內文標記全對，只有清單出錯。現在三處講同一件事：欄位說明（填摘錄所屬來源的編號，同一來源重複同一個編號）、工具 schema 每次只列這次的來源編號（`enum`，由 `ask_service` 傳入）、prompt 一條規則。容錯對應和警告保留，給不照規格的模型或服務用。量法：30 題英文 held-out，在 Flash（不開推理）上修正前、後各問一輪；兩輪共用同一份查詢向量，30 題檢索到的 5 段完全相同。結果：編號完全正確 121/171 → 199/199；有非正規編號的題 11/30 → 0/30；被丟掉的引用 13 → 0；內文 [S#] 兩輪都全對（270/270、253/253）。修正前還出現第三種寫法 S1b、S2c（沒有分隔符號），容錯規則接不住，只有警告看得到；修正後沒再出現，容錯規則不擴充。各跑一次；DeepInfra 有沒有在生成時強制 `enum` 仍不知道，199/199 兩種情況都說得通。已知限制：摘錄能在它標的段落逐字找到的只有 75/158 → 118/199，其餘是改寫或刪節，畫面卻當引文顯示，不在這次範圍。新增 5 個測試。 | Done 2026-12-14, about $0.09 on Flash. The cause was an unclear spec: the citations list's `citation_id` had no description and read as each citation's own id, and the prompt only governed the [S1] markers in the text; in the same answers the markers were all right and only the list went wrong. The rule is now stated in three places: the field's description (the id of the source the excerpt comes from; excerpts from one source repeat it), the tool schema listing only this request's source ids (an `enum`, passed in by `ask_service`), and one prompt rule. The tolerant matching and its warning stay, for models or services that stray. Measured on the 30 English held-out questions, one pass on Flash (reasoning off) before the fix and one after, sharing one set of query vectors so all 30 retrieved the same five chunks. Exact ids 121/171 → 199/199; questions with any non-standard id 11/30 → 0/30; dropped citations 13 → 0; the [S#] markers in the text were all exact in both passes (270/270, 253/253). Before the fix a third form appeared, S1b or S2c with no separator, which the tolerant rule missed and only the warning showed; it did not appear after the fix, so the rule is not extended. One pass each; whether DeepInfra enforces the `enum` while generating is still unknown, and 199/199 fits either. Known limit: excerpts found word for word in the chunk they name were 75/158 → 118/199; the rest are paraphrased or trimmed yet shown as quotes, outside this fix. 5 new tests. |

## 8. 費用 / Cost

R 階段總共約 $2–9（R7 用 Flash）或 $6–20（R7 用 Sonnet 5），差別全在 R7。Week 10 原本估計開發期要 $30–60；Week 10
改用 Flash 後，開發和正式跑都降到兩成以下，通常不到一成。每次花錢前都會先小量實測，以實測金額為準。

The R stage costs about $2–9 in total if R7 uses Flash, or $6–20 if it uses Sonnet 5; the whole difference is R7.
Week 10's development was estimated at $30–60; with Week 10 on Flash, both its development and its final runs fall
below a fifth of that, usually below a tenth. Before each paid step, a small measured run sets the actual figure.

## 9. 主要風險 / Main Risks

| 中文 | English |
|---|---|
| 強制指定工具、快取、關推理在 DeepInfra 上都可行（R1b，見 §4），原本這兩項風險已排除。 | Forced tool calls, caching and turning reasoning off all work on DeepInfra (R1b, see §4), so the two risks listed here before are gone. |
| 重新分段若跟 9.7 不同、評估案例對不上，程式會擋下，逐筆處理並寫明原因。 | If the new segmentation differs from 9.7 and test cases no longer line up, the program stops, and each case is handled with its reason recorded. |
| 少了雙語比較，還沒發現的翻譯錯誤比較難看到：R4 和評估案例裡英文結果跟標註對不上的地方，逐筆回頭查譯文，照既有規則修正。 | Without the bilingual comparison, translation errors not yet found are harder to spot: wherever English results disagree with the labels in R4 or the test cases, the translation is checked and fixed under the existing rules. |
| 譯文不能進 git：語料資料夾已被 git 忽略，但 `work/` 還沒有，每次 commit 前檢查。 | The translation must never be committed: the corpus folder is git-ignored, but `work/` is not, so it is checked before every commit. |

## 10. 開工前你要做的事 / What You Need to Do First

在 R1b 之前：註冊 DeepInfra，綁卡或預付 $5（夠整個 R 階段用），建立一把 API key，自己貼進 `.env` 的
`DEEPINFRA_API_KEY`。請不要把 key 貼在對話裡。

Before R1b: sign up for DeepInfra, add a card or prepay $5 (enough for the whole R stage), create an API key, and paste
it yourself into `DEEPINFRA_API_KEY` in `.env`. Please do not paste the key into the chat.

---

## 參考：實作細節（可不讀）/ Reference: Implementation Details (Optional)

| 項目 Item | 內容 Details |
|---|---|
| DeepInfra 入口 Endpoints | `https://api.deepinfra.com/anthropic`（主要 primary）；`https://api.deepinfra.com/v1/openai`（退路 fallback） |
| 模型 Models | `deepseek-ai/DeepSeek-V4.1-Flash-1017`（開發軌、Week 10 development track, Week 10）、`claude-sonnet-5`（R3 分段、R7 的選項 R3 segmentation, R7 option） |
| 價格 Prices（每百萬 token per 1M tokens：輸入 in／快取 cached／輸出 out） | V4.1-Flash 0.098 / 0.003 / 0.294（折扣價 discounted；原價 list 0.20 / 0.006 / 0.60）；Sonnet 5 2 / – / 10 |
| 每次呼叫估算 Per-call estimate | 依 9.7 估算 estimated from 9.7：快取前綴 cached prefix 5K＋新輸入 new input 0.8K＋輸出 output 0.6K token；每 1000 次 per 1,000 calls：Sonnet 5 ≈ $8.6，Flash ≈ $0.27–0.55 |
| 推理開關 Reasoning switch | Claude 格式的 `thinking: {"type": "enabled", "budget_tokens": N}`；DeepInfra 自己的 `reasoning_effort`（`none` 和 `high` 都試過）在 Anthropic 入口沒有作用（R1b） Claude's `thinking` field; DeepInfra's own `reasoning_effort` (`none` and `high` both tried) has no effect on the Anthropic endpoint (R1b) |
| 強制指定工具 Forcing a tool | `{"type": "any"}` 可用 works；`{"type": "tool", "name": …}` 回 400，錯誤訊息提到 OpenAI 的 tool choice 型別，看來 DeepInfra 內部轉成 OpenAI 格式時轉不過去 returns a 400 whose message names OpenAI's tool-choice type, so the conversion DeepInfra does internally seems to fail on it；OpenAI 的 `"required"` 和 function 寫法也都回 400 OpenAI's `"required"` and function forms also return 400 |
| 新設定 New settings | `DEEPINFRA_API_KEY`、`DEEPINFRA_MODEL`（預設 default：Flash-1017）、`DEEPINFRA_BASE_URL`、`DEEPINFRA_THINKING_BUDGET`（預設 default：0，不開推理 reasoning off；必須小於 must be below max_tokens 16384）、`LLM_RUN_MODE`（`dev` 預設 default／`final`） |
| 新程式 New code | `DeepInfraProvider`（繼承 subclasses `ClaudeProvider`）、R1b 探測腳本 probe script、`import_translated_corpus.py`、抽取腳本只跑標註段落的選項 extraction option for labelled segments only |
| 資料庫 Databases | `ai_radar`（中文，只做分段和評估案例 Chinese, segments and test cases only；R3 後 28 份 docs）、`ai_radar_en`（英文，正式使用 English, the working database；26 份 docs）、`ai_radar_dev`（開發軌用的複本 copy for development runs） |
| 評估案例 Test cases | golden 20 個（dev 10、test 10）在 id 20–24；held-out 21 段在 id 8–19：17 個案例在 12 段（S17 的日月光和矽品都對到 ASE，合成一個），另 9 段無訊號；標註表 worksheet：`outputs/review/holdout-worksheet.md` golden 20 cases (10 dev, 10 test) in ids 20–24; held-out 21 segments in ids 8–19: 17 cases over 12 segments (S17's 日月光 and 矽品 both resolve to ASE and became one case) plus 9 no-signal segments |
| 9.7 基準 9.7 baseline | 370 段 segments、654 筆 signals；完整抽取 full extraction ≈ $3–10（Sonnet 5） |
| R3 分段 R3 segments | `v2`：26 份 documents、557 段 segments，全部 Sonnet 5；第 16 份截斷後 30 段 d16 after the cut: 30 segments；id 2、7 不分段 not segmented。新文件 new documents：id 25–32 |
| R3 花費 R3 spend | 26 次呼叫 calls：輸入 in 161,268／輸出 out 23,076 token，$0.5533；第 16 份重分段 d16 re-run：8,649／1,088，$0.0282；合計 total $0.58（免費的 token 計數先量過 measured first with the free token count：161,268） |
| R3 紀錄 R3 records | 備份 backup：`outputs/backups/ai_radar-before-r3-20261213-210406Z.dump`；對齊紀錄 alignment log：`outputs/r3/segment-alignment-20261213-210929Z.json`（只有位置 offsets only）；腳本 scripts：`import_corpus_documents.py`、`align_labelled_segments.py` |
| R5 英文資料庫 R5 English database | `ai_radar_en`（也是 `ai_radar_dev` 的來源 source of `ai_radar_dev`）：26 份 documents、557 段 segments、37 個案例 cases、0 個訊號 signals；腳本 script：`import_translated_corpus.py`（只對 `ai_radar_en` 執行、不加 `--apply` 不寫入 runs only against `ai_radar_en`, writes nothing without `--apply`）；功率元件英文的備份 power-semiconductor English backup：`outputs/backups/corpus_en_before_r5_split_20261213/` |
| 抽取 prompt 未登記 Extraction prompt unrecorded | `register_prompt_version --check` 顯示目前的抽取 prompt 不在 `prompt_versions` 裡（DRIFT）；R6 出英文版時一併登記 shows the current extraction prompt is not in `prompt_versions` (DRIFT); R6 registers it along with the English version。R6 已處理 Resolved in R6：中文 v1.8 登記在 Chinese v1.8 recorded in `ai_radar`，英文 v1.9-en 登記在 English v1.9-en recorded in `ai_radar_en`／`ai_radar_dev` |
| R6 試跑 R6 trial | 段落 segments：d21#7、d21#11、d23#11、d17#23、d17#5、d17#1、d30#22、d9#10、d8#10、d25#20、d25#11、d6#11；token：未快取輸入 uncached input 5,536、輸出 output 5,260（固定前段走快取 the fixed prefix was cached）；完整輸出 full output：`outputs/r6/flash-trial-20261214-010507Z.json` |
| 譯文修正 Translation fixes | 兩批共 95 行 95 lines in two passes；備份 backups：`outputs/backups/` |
| 要拆的行 Line to split | 功率元件 power semiconductors：英文第 56 行 = 中文第 56–57 行 English line 56 = Chinese lines 56–57 |
| 價格查詢 Prices checked | 2026-12-12；每次花錢前重查 re-check before each paid step |
| R1b 抽取實測 R1b extraction call | 用自編的短文（不送語料）invented short text, no corpus：強制工具 forced 輸入 in 2,276／輸出 out 478 token；同一開頭再送 same opening again：新輸入 new input 100＋快取讀取 cache read 2,176；開推理 reasoning on（預算 budget 2048）：輸出 out 1,072，那次沒有快取讀取 no cache read on that call。認證 auth：`X-Api-Key` 或 or `Authorization: Bearer` 都接受 both accepted；max_tokens 16384 接受 accepted |
| R1b 花費 R1b spend | DeepInfra 計費 10 次 10 billed calls，$0.00116（後台實際數字，按折扣價 dashboard figure, at the discount price；另有 6 次回 400 不計費 6 more calls returned 400 and were not billed）；Ask 探測 Ask probe（Sonnet 5）3 次 calls $0.0836；合計 total ≈ $0.085 |
| R1b 紀錄 R1b records | `outputs/probes/`（git 忽略 git-ignored）：`deepinfra-r1b-20261213-041615Z.json`、`deepinfra-r1b-follow-up-20261213-043530Z.json`、`ask-end-turn-20261213-041750Z.json`；檔名是 UTC 時間 file names use UTC，實測在當地 2026-12-12 runs were on 2026-12-12 local |
| 重試 Ask 錯誤 Retrying the Ask error | 想起當初的問題時 if the original question turns up：`uv run python -m backend.scripts.probe_ask_end_turn --run --question "…"`，Sonnet 5 兩次呼叫 two Sonnet 5 calls ≈ $0.04 |

來源 Sources：

- DeepInfra：<https://deepinfra.com/pricing>、<https://docs.deepinfra.com/integrations/anthropic.md>、
  <https://docs.deepinfra.com/chat/tool-calling.md>、<https://docs.deepinfra.com/chat/reasoning.md>、
  <https://docs.deepinfra.com/account/data-privacy.md>、<https://docs.deepinfra.com/account/signing-in.md>
- 公開評測 Public benchmarks：<https://arena.ai/leaderboard/agent/tool-efficiency>、
  <https://artificialanalysis.ai/models/deepseek-v4-1-flash-1017>、<https://artificialanalysis.ai/models/deepseek-v4-pro>
- DeepSeek 官方 official：<https://api-docs.deepseek.com/quick_start/pricing>
- Claude：<https://platform.claude.com/docs/en/about-claude/models/overview>
