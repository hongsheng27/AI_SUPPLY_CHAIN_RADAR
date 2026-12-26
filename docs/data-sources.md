# Data Sources

## Week 1 Sample

The first sample source lives at:

```text
backend/app/data/sources/tsmc_advanced_packaging_2025_excerpt.txt
```

It is a short excerpt from TSMC's official 2025 Annual Report online page:

```text
https://investor.tsmc.com/static/annualReports/2025/english/index.html
```

The metadata fixture lives at:

```text
backend/app/data/sources/tsmc_advanced_packaging_2025_metadata.json
```

The metadata is manually prepared source context, not AI extraction output.

For MVP development, source excerpts must be based on real public material. Avoid storing full copyrighted articles when a short excerpt plus metadata is enough.

## Data Sources Strategy

> Purpose: Defines which source types enter the system, how each maps to
> `evidence_level`, which sources are in-scope for the MVP, and how the
> curated dataset should be composed.
> This complements the `source_type` and `evidence_level` enums in the
> data model — those enums define the vocabulary; this file defines how to
> use it in practice.
> Read before ingesting any new source or labeling evidence_level.

---

## 0. Core Principle — Layered Sources, Not One Source Type

The product does NOT choose "columns vs financial reports."
It combines source layers so that OPINION/NARRATIVE sources (what might
happen) can be validated against FACT sources (what did happen).

The product's value lives in the GAP between a tertiary opinion and the
primary fact that later confirms or contradicts it. A single-layer dataset
(all opinion, or all fact) cannot demonstrate this — so the dataset must
be deliberately mixed.

---

## 1. Source Layers and evidence_level Mapping

The single most common labeling error is judging evidence_level by the
CONFIDENCE OF THE WORDING instead of the IDENTITY OF THE SOURCE.
A research firm stating a number with great certainty is still tertiary.

Label by WHO is speaking, not how confident it sounds:

```text
primary   — the company itself is the speaker/source:
            official financial reports, earnings-call management remarks,
            SEC filings, official monthly revenue, official IR presentations.
            (Also: a research piece QUOTING management directly, e.g.
             "Ibiden management stated..." — the underlying speaker is the company.)

secondary — credible media / industry research reporting a fact, or a
            company press release summarized by a reliable outlet;
            a company forecast relayed through a third party.

tertiary  — analyst / research-firm commentary, interpretation, or
            "according to our research" estimates. This is the DEFAULT
            for a research column's own views, even when it cites numbers.

weak      — social media, forums, unsourced speculation.
```

### Worked example (from a real W4 test — 定錨 research column)

The column is from a research firm (研調機構, self-declared "not an
investment advisor"). Its own analysis is therefore **tertiary**, even
when stating specific capex figures with confidence.

```text
"PCB makers are expanding capacity, order visibility to 2028"
  -> the column's own synthesis        -> tertiary   (was mislabeled primary)

"Ibiden management stated they will invest 500B JPY..."
  -> management remark, relayed         -> primary    (correct — company is the speaker)

"our research estimates 勝宏 2026 capex at NT$90-92B / 900-920 億元"
  -> research-firm estimate             -> secondary/tertiary (NOT primary)

a company forecast (EPS/revenue guidance) relayed inside the column
  -> secondary   (primary only if read directly from the company's own filing)
```

Rule of thumb: if the sentence would disappear when the research firm goes
away, it is tertiary. If it comes from the company's own mouth/filing, it
is primary.

---

## 2. MVP Scope — Which Sources to Ingest Now

Ordered by acquisition difficulty. MVP starts with sources that are
ALREADY TEXT and easy to obtain. Hard-to-parse sources are deferred until
the core workflow (extraction → RAG → validation) is proven.

### Tier 1 — MVP now (already text, easy to get)

```text
research columns / industry reports        -> tertiary
earnings-call / IR presentation text notes -> primary or secondary
monthly revenue numbers (manually pasted)  -> primary
```

### Tier 2 — after core workflow works

```text
financial-report narrative sections (MD&A) -> needs PDF parsing, deferred
US SEC filings (10-K / 10-Q)               -> deferred; also check it doesn't
                                              drift from the Taiwan-supply-chain focus
```

### Tier 3 — likely never (ruled out in the [first plan](history/project-plan.md), §13)

```text
real-time news crawlers
paid financial-data APIs
```

Rationale for deferring financial-report PDFs: parsing PDF tables and
mixed-format filings is a large, separate engineering effort. Doing it
before RAG/validation is proven would violate the "one small unit at a
time" principle. Start with text; add PDF parsing later.

---

## 3. Curated Dataset Composition (the 30–50 MVP sources)

Do NOT make the dataset all research columns. Deliberately mix layers for
the SAME companies, so the RAG comparison (Week 6) and thesis validation
(Week 7) can actually surface the opinion-vs-fact gap.

```text
For a core company (e.g. 揚博 / 勝宏), aim to have BOTH:
  - at least one tertiary source (a research column's view), AND
  - at least one primary/secondary source (management remarks,
    monthly revenue, or IR presentation text)

Reason: the product's differentiator only demos when one assumption has
signals of DIFFERENT evidence_level attached. An all-tertiary dataset
cannot show "the column claims X, but the company's own numbers show Y."
```

---

## 4. Known Issue to Fix (links to evaluation)

The W4 test on the 定錨 column revealed a systematic labeling bug: the
extraction prompt tends to mark confident-sounding research synthesis as
`primary`. This is a PROMPT problem, not a schema problem. It is recorded
as a Week 7 evaluation golden case (research synthesis must be tertiary,
management-quoted facts stay primary).

Also flagged in the same test: the pipeline extracted only positive
signals and missed the one negative signal in the source (revenue QoQ
-5.5% due to acceptance-schedule delay). Recorded as a separate Week 7
case — extraction must surface risks/negatives, not only bullish points.
