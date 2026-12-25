# AI Supply Chain Radar

[![CI](https://github.com/hongsheng27/AI_SUPPLY_CHAIN_RADAR/actions/workflows/ci.yml/badge.svg)](https://github.com/hongsheng27/AI_SUPPLY_CHAIN_RADAR/actions/workflows/ci.yml)

AI Supply Chain Radar turns a rough investment story about AI infrastructure
into assumptions that can be tested, then shows which supply-chain documents
support or weaken each one, and where evidence is missing.

It does not say whether the story is true, and it is not a buy or sell tool. The
reader draws the conclusion from the evidence.

This is a portfolio project that runs on a fixed set of documents. It does not
browse the web.

## How it works

```mermaid
flowchart TB
    Docs[Source documents] --> Extract[Extract signals<br/>each quote must be in the source]
    Docs --> Chunk[Split into passages<br/>and embed]
    Extract --> DB[(Postgres + pgvector<br/>signals, passages, company graph)]
    Chunk --> DB

    Story[Your investment story] --> Split[Split into assumptions<br/>you confirm them]
    Split --> Find[Find candidate signals<br/>4 channels, 80 at most]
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

More detail: [docs/architecture.md](docs/architecture.md).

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

The last two rows are the weak points: retrieval misses more than half of the
pairs, and the judge gives a direction too easily. Read its labels as leads to
check, not as findings. Sample sizes, limits and the other measurements,
including the search agent, are in [docs/evaluation.md](docs/evaluation.md).

## Run it

You need Docker. No API key is needed, and nothing is charged.

```bash
docker compose up --build
```

Then open <http://127.0.0.1:3010>. To stop it and delete its data:

```bash
docker compose down --volumes
```

This setup uses mock models and starts with 87 companies, the supply-chain
graph and one sample thesis. The articles are not in this repo, so there are no
sources or signals. **Ask always returns the same sample answer here, whatever
you type, and its [S1] and [S2] marks point to no real source.**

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
.venv/bin/python -m backend.scripts.seed_supply_chain_graph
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

Add your own documents on the Sources page. These scripts do the larger jobs;
run them from the repo root as `.venv/bin/python -m backend.scripts.<name>`.
The segment and extract scripts call the model:

| Script | What it does |
| --- | --- |
| `seed_supply_chain_graph` | Loads or updates the companies, nodes and relations |
| `seed_company_aliases` | Adds the other names documents use for a company |
| `segment_source_documents` | Splits documents into segments for extraction |
| `extract_source_documents` | Extracts signals; can resume where it stopped |
| `summarize_trace` | Reports latency, tokens and cost of a run |

## Limits

- **Documents.** 26 documents, translated from Chinese. Results may not carry
  over to other text.
- **Graph.** 87 companies, 18 nodes and 9 links between nodes. The links are
  written by hand and carry no source.
- **Quotes.** The check proves that a signal's quote is in the source, not that
  its summary follows from it. An Ask citation always names a passage that was
  retrieved, but nothing checks that the passage backs the sentence, and 81 of
  199 excerpts were shortened or reworded.
- **Evaluation.** One person labelled the judge sample. The exhaustive run used
  the same model as the product, so it is not independent truth.
- **Ask** recognises one company per question.
- **Security.** There is no login. Run it on your own machine only.

## Stack

Next.js 16 and React 19; FastAPI, SQLAlchemy 2 and Alembic; Postgres 16 with
pgvector; DeepSeek V4.1 Flash on DeepInfra or Claude Sonnet 5; Voyage
embeddings; GitHub Actions and Docker Compose.

```text
backend/app/ai/         prompts and model providers
backend/app/rag/        chunking, embeddings, hybrid retrieval
backend/app/services/   extraction, grounding, thesis mapping, agent
backend/app/models/     database tables
backend/app/api/        HTTP routes
backend/scripts/        one-off and evaluation scripts
backend/tests/          tests, run on in-memory SQLite
frontend/               the web app
docs/                   design, evaluation and weekly notes
```

## Future work

- Give every graph link a source document, then follow links over more than one
  step.
- Check that Ask excerpts match their passage word for word.
- Grow the document set, and measure how large it must be before retrieval or
  the agent beats putting everything in one prompt.

## Documents

- [Architecture](docs/architecture.md)
- [Evaluation results and labelling guide](docs/evaluation.md)
- [Retrieval design](docs/rag-design.md)
- [Data sources](docs/data-sources.md)
- [Development workflow and graph maintenance](docs/development.md)
- [Week 10 design](docs/learning/week-10.md) and
  [weekly notes](docs/learning/README.md), mostly in Chinese

Nothing this project produces is investment advice.
