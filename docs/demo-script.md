# Demo script

How to show this project in about two minutes, live or as a recording.

## Before you start

**What may be on screen.** The 26 documents are private, so their text must not
appear in anything public. The only text to show is
[the sample article](samples/sample-article.md), which was written for this repo.
Counts and document titles are fine. In practice:

| Page | Safe to show | Keep out of the picture |
| --- | --- | --- |
| Theses (home) | All of it | |
| A thesis | The cards and the chart. The chosen signal only when it comes from the sample article | The lists of quotes under the chart |
| Document | The sample article | Every other document |
| Ask | An answer that cites the sample article | Any part that cites another document |
| Graph | The map | The page behind "Stated in a document" |

**Use a copy of the database.** The demo adds a document and new judgments. Restore
a dump into a second Postgres, and start the backend with its `DATABASE_URL`.

**Start both servers.** Build the frontend first, so the developer badge is not in
the picture:

```bash
.venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8010
```

```bash
cd frontend && npm run build && npm run start -- --port 3001
```

**Cost.** With DeepInfra and Voyage, the whole demo costs about one or two cents.
The mock models are free, but their signals and answers are made up, so they only
show that the buttons work.

**The model does not answer the same way twice.** The sample article gives 5 to 11
signals, and the judgments can differ. Go through it once before you record.

## The two minutes

| Time | Screen | Do | Say |
| --- | --- | --- | --- |
| 0:00 | Theses | Point at the blue and red marks | You have a story about AI hardware. This splits it into assumptions, and shows which documents speak for or against each one. |
| 0:15 | Documents, **Add a document** | Upload the sample article, set its date, save | Saving calls no model. Every paid step waits for a button. |
| 0:25 | The article | **Make searchable for Ask**, then **Find signals** | The model reads it once and returns typed signals. |
| 0:40 | The article, **In the text** | Scroll past the yellow sentences | Each signal must quote the article word for word. If the quote is not in the text, the code drops the signal. |
| 0:50 | The thesis, **Judge new signals** | Tick the box, **Start judging** | Each call sees one assumption and one signal. A pair that was judged before is not paid for again. |
| 1:05 | The chart | Open the new block, then the card of another assumption | The same sentence can be for one assumption and against another. There is no overall score: the reader decides. |
| 1:25 | Ask | Type "Why does packaging capacity tend to run short before wafer capacity?" | Each claim leads to its source. Only words that the document really has are highlighted. |
| 1:35 | Graph | Click **ABF Substrate** | A supply map, mostly entered by hand. It finds signals one step away that the other searches miss. |
| 1:45 | [Evaluation](evaluation.md) | Show the results table | What was measured, and where it is weak. |

## If you have one minute

Skip Ask and the graph. Show the article with its yellow sentences, then the chart
with the new block open. Those two pictures carry the main idea: every judgment
leads back to a sentence that is really there.

## What not to claim

- **Not that the judge is accurate.** A human reader agreed with 12 of the 34 labels
  that pointed either way. Call each one a lead to check.
- **Not that the graph improves Ask.** It made no measurable difference there. It
  helps a thesis: 31 of 312 pairs were found only through it, when it had 9 links
  between nodes instead of 41.
- **Not that a word-for-word quote proves the summary.** It proves that the sentence
  exists.
- **Not a buy or sell signal.** The project gives no investment advice.
