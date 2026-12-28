# AI Supply Chain Radar

[![CI](https://github.com/hongsheng27/AI_SUPPLY_CHAIN_RADAR/actions/workflows/ci.yml/badge.svg)](https://github.com/hongsheng27/AI_SUPPLY_CHAIN_RADAR/actions/workflows/ci.yml)

AI Supply Chain Radar turns a rough investment story about AI infrastructure
into assumptions that can be tested, then shows which supply-chain documents
support or weaken each one, and where evidence is missing.

It does not say whether the story is true, and it is not a buy or sell tool. The
reader draws the conclusion from the evidence.

This is a portfolio project that runs on a fixed set of documents. It does not
browse the web.

## What it looks like

![A thesis split into four assumptions, above a chart where each block is one signal, with one signal opened below it](docs/images/thesis-board.png)

A thesis is split into assumptions. Each block on the chart is one signal from a
document: blue is for the open assumption, red is against it. Opening a block shows
the sentence in its document and the model's reason.

![An article with five quotes highlighted, and beside them what the model took from each one](docs/images/document-signals.png)

Each signal points at words that are really in the document. The first one here
is for one assumption and against two others.

![A question with its answer on the left and the highlighted source on the right](docs/images/ask-answer.png)

Ask answers from the stored documents and shows where each claim comes from.

These pictures come from a copy of the data with
[the sample article](docs/samples/sample-article.md) added. The other documents are
private, so only the sample article's text is shown. A two-minute walk through the
app is in [docs/demo-script.md](docs/demo-script.md).

## How it works

```mermaid
flowchart TB
    Docs[Source documents] --> Extract[Extract signals, one subject at a time<br/>each quote must be in the source]
    Docs --> Chunk[Split into passages<br/>and embed]
    Extract --> DB[(Postgres + pgvector<br/>signals, passages, company graph)]
    Chunk --> DB

    Story[Your investment story] --> Split[Split into assumptions<br/>you confirm them]
    Split --> Find[Find candidate signals<br/>4 rules, 80 at most]
    DB --> Find
    Find --> Judge[Judge one pair at a time<br/>support, weaken, neutral or unclear]
    Judge --> View[Evidence and gaps<br/>for each assumption]
    Judge -.-> Agent[Search agent, off by default<br/>can only suggest signals]
    Agent -.-> Judge

    DB --> Ask[Ask a question<br/>answer with citations]
```

Four rules are built into the code rather than left to a prompt:

- A signal is stored only if its quote appears word for word in its source.
- An answer in Ask can only cite passages that were actually retrieved.
- Each judgment covers one assumption and one signal, and no table stores an
  overall verdict.
- A model is called only after the user presses a button. Opening or refreshing
  a page never costs anything.

How the parts fit together is in [docs/architecture.md](docs/architecture.md), and
the reason for each choice, with what it costs, is in
[docs/design-decisions.md](docs/design-decisions.md).

## Results

Measured on the English system in December 2026. The samples are small, so
results are shown as counts with their size.

| What | Result |
| --- | --- |
| Extraction model | DeepSeek V4.1 Flash overlaps Claude Sonnet 5 on recall and precision at about 1/7 of the cost (37 labelled cases, 3 passes each) |
| Ask citation ids that match a retrieved passage | 121/171 before the fix, 199/199 after (30 questions) |
| Embedding 1,052 signals | 92.3 s, then 2.2 s once the vectors are stored |
| Evidence found for a thesis | 39/108, 40/147 and 22/57 of the pairs an exhaustive run by the same model marked support or weaken |
| Judge against a human | Agrees on 9/20 support and 3/14 weaken (54 pairs, one labeller) |
| The company graph | No clear difference in Ask. On 33 questions written about supply relations, recall@5 is 0.737 with it and 0.720 without (3 better, 1 worse: unclear). On 30 earlier ones it is 0.702 and 0.664 (4 better, none worse). For a thesis, 31 of 312 pairs were found only by one step along the graph, measured with 9 of today's 41 links between nodes. The other 32 found nothing extra in a test on eight new assumptions: 353 pairs of 640 against 354 |

The weak points are the evidence search, which misses more than half of the pairs,
and the judge, which gives a direction too easily. Read its labels as leads to
check, not as findings. Sample sizes, limits and the other measurements, including
the search agent, are in [docs/evaluation.md](docs/evaluation.md).

## Run it

You need Docker. No API key is needed, and nothing is charged.

```bash
docker compose up --build
```

Then open <http://127.0.0.1:3010>. To stop it and delete its data:

```bash
docker compose down --volumes
```

This setup uses mock models and starts with 97 companies, the supply-chain
graph and one sample thesis. The articles are not in this repo. To see one go
through, open **Documents**, press **Add a document** and paste
[the sample article](docs/samples/sample-article.md). Then press **Find signals** and
**Make searchable for Ask**. The mock's
signals are made up, so the page does not show them. **Ask always returns the same
sample answer here, whatever you type, and its quotes come from no document.**

### Local development

Python 3.14, Node 22 and Docker. Create `.env` in the repo root:

```env
DATABASE_URL=postgresql+psycopg://ai_radar:ai_radar@localhost:5432/ai_radar_dev
LLM_PROVIDER=mock
EMBEDDING_PROVIDER=mock
```

Start Postgres:

```bash
docker run --name ai-radar-postgres \
  -e POSTGRES_USER=ai_radar -e POSTGRES_PASSWORD=ai_radar \
  -e POSTGRES_DB=ai_radar_dev \
  -p 127.0.0.1:5432:5432 -v ai_radar_pgdata:/var/lib/postgresql/data \
  -d pgvector/pgvector:pg16
```

Install, create the tables and load the starting data:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt -r backend/requirements-dev.txt
.venv/bin/alembic upgrade head
.venv/bin/python -m backend.scripts.register_prompt_version --all
.venv/bin/python -m backend.scripts.seed_supply_chain_graph
.venv/bin/python -m backend.scripts.seed_company_aliases
.venv/bin/python -m backend.scripts.seed_sample_thesis
```

Start the backend:

```bash
.venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8010
```

Start the frontend in a second terminal, then open <http://127.0.0.1:3001>:

```bash
cd frontend && npm install && npm run dev -- --port 3001
```

Run the checks that CI runs:

```bash
.venv/bin/ruff check backend
DATABASE_URL=sqlite+pysqlite:///:memory: .venv/bin/python -m pytest -q backend/tests
cd frontend && npm run lint && npm run build
```

### Using real models

Real models cost money. Set these in `.env` and restart the backend:

| Setting | Values |
| --- | --- |
| `LLM_PROVIDER` | `deepinfra` (needs `DEEPINFRA_API_KEY`) or `claude` (needs `ANTHROPIC_API_KEY`) |
| `EMBEDDING_PROVIDER` | `voyage` (needs `VOYAGE_API_KEY`) |
| `LLM_RUN_MODE` | `dev` (default) writes only to the database `ai_radar_dev`. `final` writes to any database, but only with the two models the results were measured on |
| `DEEPINFRA_THINKING_BUDGET` | `2048` is the setting the results used |
| `THESIS_AGENT` | `on` turns the search agent on; the default is `off` |

Add your own documents on the **Documents** page. With DeepInfra, extracting the sample
article takes 14 to 25 seconds and costs less than one cent.

There are scripts for larger jobs, such as extracting many documents and working out
what a run cost. [backend/scripts/README.md](backend/scripts/README.md) lists them
all, and says which ones cost money and what each one changes.

After changing a prompt, run `register_prompt_version --all` again. A run refuses to
start with a prompt whose text is not on record.

## Limits

- **Documents.** 26 documents, translated from Chinese. Results may not carry
  over to other text.
- **Graph.** 97 companies, 18 nodes and 137 links, kept by hand. Most links do not
  name the document they came from, and the graph page says so.
- **Quotes.** The check proves that a signal's quote is in the source, not that
  its summary follows from it. An Ask citation always names a passage that was
  retrieved, but nothing checks that the passage backs the sentence, and 81 of
  199 excerpts were shortened or reworded.
- **Evaluation.** One person labelled the judge sample. The exhaustive run used
  the same model as the product, so it is not independent truth.
- **Ask** knows a company only by the names in the graph. It has no filter by date,
  and it always answers from five passages.
- **Security.** There is no login. Run it on your own machine only.

## Stack

Next.js 16 and React 19; FastAPI, SQLAlchemy 2 and Alembic; Postgres 16 with
pgvector; DeepSeek V4.1 Flash on DeepInfra or Claude Sonnet 5; Voyage
embeddings; GitHub Actions and Docker Compose.

```text
backend/app/api/        HTTP routes
backend/app/services/   what the product does, in eight packages
backend/app/ai/         prompts and model providers
backend/app/rag/        chunking, embeddings, hybrid retrieval
backend/app/schemas/    the shapes that go in and out
backend/app/models/     database tables
backend/scripts/        setup, larger jobs and measurements
backend/tests/          tests, run on in-memory SQLite
frontend/               the web app
docs/                   design, evaluation and weekly notes
```

## Future work

- Label more pairs for the judge, and find out why it gives a direction too easily.
- Give every graph link a source document, then follow links over more than one
  step.
- Check that Ask excerpts match their passage word for word.
- Grow the document set, and measure how large it must be before retrieval or
  the agent beats putting everything in one prompt.

## Documents

Read these three first, in this order:

1. [Architecture](docs/architecture.md): what it does and how the parts fit together
2. [Design decisions](docs/design-decisions.md): what was chosen, what was turned
   down, and what it costs
3. [Evaluation](docs/evaluation.md): how well it works, and the labelling guide

[docs/README.md](docs/README.md) lists the rest: the model calls, the search, the
graph, the scripts, and the weekly notes, which are mostly in Chinese.

Nothing this project produces is investment advice.
