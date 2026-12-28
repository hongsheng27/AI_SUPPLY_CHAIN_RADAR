# Architecture

How the system works, from top to bottom. The reasons for each choice are in
[design-decisions.md](design-decisions.md), and the measurements are in
[evaluation.md](evaluation.md).

## What it does

You write an investment story in your own words. The system splits it into
assumptions that can be checked, then shows which facts in a fixed set of
documents support or weaken each one, and where it found nothing. It never says
whether the story is true.

Five rules shape the code:

1. **The model proposes, code decides.** A model's answer is checked in code
   before anything is stored or shown.
2. **Everything leads back to a quote.** Every fact keeps the exact words it
   came from.
3. **No overall verdict.** Evidence is stored for one assumption and one fact at
   a time.
4. **Nothing costs money until a button is pressed.** Opening a page never calls
   a model.
5. **One process, one database.** No queue, no cache server, no second data
   store.

## Words used here

| Word | Meaning | In the code | Count |
| --- | --- | --- | --- |
| Document | An article, stored as it was added | `SourceDocument` | 26 |
| Segment | A part of a document about one subject. Facts are extracted from one segment at a time | `DocumentSegment` | 557 |
| Passage | 2,000 characters of a document, overlapping the next by 250. Search returns passages | `DocumentChunk` | 205 |
| Signal | One fact about a company or a node, with its quote | `ExtractedSignal` | 1,052 |
| Node | A step of the supply chain, such as HBM | `SupplyChainNode` | 18 |
| Graph | 97 companies and the nodes, with the links between them | `CompanyNodeExposure`, `SupplyChainNodeRelation` | 96 company links, 41 node links |
| Thesis | An investment story and its assumptions | `InvestmentThesis`, `ThesisAssumption` | |
| Judgment | Whether one signal supports or weakens one assumption | `ThesisImpact` | |
| Evidence state | What an assumption's judgments add up to | `AssumptionEvidenceState` | |
| Run | One extraction of a document, or one evidence search for a thesis | `ExtractionRun`, `PipelineRun` | |

The counts are from the English database that the results were measured on.

## The whole picture

```mermaid
flowchart LR
    Browser -->|pages and button presses| Next[Next.js server]
    Next -->|HTTP| API[FastAPI]
    API --> Services[Services]
    Services --> DB[(Postgres + pgvector)]
    Services -->|on a button press| Model[Language model<br/>DeepInfra, Claude or mock]
    Services -->|on a button press| Embed[Embeddings<br/>Voyage or mock]
    Services -.-> Trace[Trace files<br/>one line per model call]
```

- **The browser talks only to the Next.js server.** Server Components read,
  Server Actions write, and both call the API from the server side.
- **The API is one Python process.** It holds no work of its own between
  requests: whatever has to survive is in Postgres.
- **Postgres holds everything**: documents, signals, vectors, the graph, theses,
  and the record of each run.
- **Two outside services** are called, and each has a mock with the same
  interface, so the whole product runs without a key.

Three paths run through this picture.

## Path 1: an article becomes signals

1. **Add.** The article is stored as it was written, with plain line breaks. One
   that is already there is recognised by its URL, or by its title and text when it
   has no URL.
2. **Segment.** The model names the parts of the document: the first words of
   each part, and the company it is about. Code finds those words in the text and
   cuts there. The words must be in the text, the parts in order, and the first
   part at the very start. An answer that fails is asked for once more, and if
   that one fails too, the document is not extracted.
3. **Extract.** The model reads one segment at a time and returns signals in a
   fixed form: company, node, type, sentiment, summary and the quote. Eight
   segments are read at once, and each is tried twice.
4. **Check.** A signal is dropped if its quote is not an exact part of the
   segment. Signals about the same company, node and type are merged, and the
   strongest is kept.
5. **Link.** The company is looked up by name, English name, ticker or alias, and
   the node by its exact name. If there is no match, the link stays empty.
6. **Show.** Every extraction is a new run. Pages show the signals of the newest
   successful run of each document, and older runs stay in the database.

A second button, **Index for search**, splits the same document into passages and
stores a vector for each. Ask reads passages; the thesis pages read signals.

**Why two kinds of split?** Extraction needs parts that are about one subject, so
that a fact is not cut off from the company it is about. Search needs parts of
even size, because each part gets one vector and five of them go into one prompt.

## Path 2: a question becomes an answer

1. **Recognise companies.** Every company the question names, by any name the
   graph knows, matched as a whole word.
2. **Look around in the graph.** For each company: the nodes it works in, and the
   nodes linked to those. The type of a link says which one is the supplier.
3. **Search.** Once with the question as it was asked, and once more for each
   company with its node names added. Each search ranks passages twice, by
   meaning (pgvector) and by keywords (BM25). All the rankings are merged, and
   the first five passages are kept.
4. **Answer.** The model gets the question, the graph around it, and the five
   passages marked S1 to S5. It returns an answer, citations, a confidence and
   what is missing.
5. **Check.** A citation is kept only if it names one of the five passages.

Nothing is stored. How search works in detail is in
[rag-design.md](rag-design.md).

## Path 3: a thesis becomes evidence

**First, a thesis is written and confirmed.** The model proposes one to six
assumptions, each with a node and an importance. You read them and confirm. After
that they cannot be edited, because judgments point at them; a confirmed thesis
can only be archived.

**Then a mapping run looks for evidence**, one short request at a time:

```mermaid
sequenceDiagram
    participant Page
    participant API
    participant DB as Postgres
    participant Judge as Language model
    Page->>API: start
    API->>DB: choose candidates, write the plan
    API-->>Page: run number, pairs to judge
    loop until no pair is left
        Page->>API: continue this run
        API->>Judge: 24 pairs, 8 at a time
        Judge-->>API: support, weaken, neutral or unclear
        API->>DB: save each answer as it arrives
        API-->>Page: progress
    end
    API->>DB: record each state before and after
```

### Choosing candidates

Comparing every assumption with every signal would be over a thousand calls per
assumption. So up to 80 signals are chosen for each assumption, by four rules
that call no language model:

| Rule | Finds signals about |
| --- | --- |
| Meaning | The 30 summaries closest in meaning to the assumption |
| Company | A company the assumption names |
| Same node | The assumption's own node |
| One step away | A node linked to that one, in either direction |

When there are more than 80, signals found by several rules go first, then the
order of this table.

### Judging

The judge sees one assumption and one signal, and nothing else. Its answer is
support, weaken, neutral or unclear, with a reason. The evidence state is worked
out from those answers whenever a page is opened:

| Judgments on signals that are still shown | Evidence state |
| --- | --- |
| None | Missing |
| Only neutral or unclear | Inconclusive |
| Support, no weaken | Supported |
| Weaken, no support | Challenged |
| Both | Mixed |

### What a run keeps

A run is worked through over many requests, so whatever the next one needs is saved
on the run itself, as JSON in `PipelineRun.run_metadata`: the candidates of each
assumption and how many of them are judged, the evidence states before and after,
and the model, prompts and settings the run works under. Only
`theses/run_ledger.py` reads or writes it, through typed models. A field that was
added later may be missing in an old run, and the run still loads.

### The search agent

Off unless `THESIS_AGENT=on`. After the first round, an agent looks again where
the evidence is thin or one-sided:

| State after round one | Importance | The agent looks for |
| --- | --- | --- |
| Missing or inconclusive | High or medium | Either side |
| Supported | High | Weakening evidence |
| Challenged | High | Support |
| Mixed, with at most 2 on the smaller side | High | The smaller side |

The agent has three tools that only read (search passages, find signals, look
around in the graph) and one that ends its work by handing in signal numbers.
Code checks each number: the signal must exist, be current, not be judged yet,
and have been shown to the agent. What passes goes to the same judge, which is
not told why the agent chose it. One agent may use up to 8 turns, 16 tool calls,
about 80,000 input tokens and 120 seconds.

## Where the code is

Each layer imports only from the layers below it, and
`backend/tests/test_architecture.py` fails if one does not.

```text
main.py            puts the app together
  api/             HTTP in, HTTP out, and the commit
    services/      what the product does
      ai/          prompts, and the clients that call a language model
      rag/         splitting, embedding and searching text
        schemas/   the shapes that go in and out
        models/    the database tables
          core/    settings and the database connection
```

Inside `services/`, a package may use only the ones above it in this table that
it needs; `ask`, `theses` and `evaluation` never call each other.

| Package | What it does | Start reading at |
| --- | --- | --- |
| `common/` | Rules every page shares; the trace | `current_extraction_run_ids` |
| `graph/` | Recognises companies, reads what is around them | `detect_companies_in_text`, `expand_graph_context` |
| `documents/` | Adds, segments and indexes documents | `segment_source_document`, `index_source_document` |
| `signals/` | Extracts, checks and merges signals | `run_source_extraction` |
| `ask/` | Answers questions | `answer_question` |
| `theses/` | Theses, candidates, judging, the agent | `advance_mapping_run`, then `judge_next_pairs` and `run_agent` |
| `evaluation/` | Scores extraction against labelled cases | `evaluate_group_with_provider` |
| `reports/` | The dashboard and the weekly report | `get_dashboard_summary` |

The other folders:

| Folder | What is in it |
| --- | --- |
| `frontend/app/` | One folder per page, with its Server Actions in `actions.ts` |
| `frontend/components/` | The parts of the pages |
| `frontend/lib/api/` | The only code that calls the API, and the types of its answers |
| `backend/scripts/` | Loading data, larger jobs and measurements ([list](../backend/scripts/README.md)) |
| `backend/tests/` | The tests |
| `backend/alembic/` | 17 migrations |

## Data model

```mermaid
erDiagram
    SourceDocument ||--o{ DocumentSegment : "split by subject"
    SourceDocument ||--o{ DocumentChunk : "split by size"
    SourceDocument ||--o{ ExtractionRun : "read by"
    ExtractionRun ||--o{ ExtractedSignal : "produces"
    DocumentSegment ||--o{ ExtractedSignal : "quoted by"
    Company |o--o{ ExtractedSignal : "about"
    SupplyChainNode |o--o{ ExtractedSignal : "about"
    ExtractedSignal ||--o{ SignalEmbedding : "has vector"
    Company ||--o{ CompanyAlias : "also called"
    Company ||--o{ CompanyNodeExposure : "works in"
    SupplyChainNode ||--o{ CompanyNodeExposure : "holds"
    SupplyChainNode ||--o{ SupplyChainNodeRelation : "linked by"
    InvestmentThesis ||--o{ ThesisAssumption : "split into"
    ThesisAssumption ||--o{ ThesisImpact : "judged in"
    ExtractedSignal ||--o{ ThesisImpact : "judged in"
```

Seven more tables are not drawn:

| Table | What it holds |
| --- | --- |
| `PromptVersion` | The exact text of every prompt that was used |
| `PipelineRun` | A mapping run: its plan, its progress and its result, as JSON |
| `DocumentChunkVariant` | Other ways of splitting the documents, for experiments |
| `EvaluationCase`, `EvaluationRun`, `EvaluationResult` | The labelled cases, and how a model scored on them |
| `WeeklyReport` | Saved reports |

Four things worth knowing:

- A segment stores where it starts and ends, not its text. The document's own
  text is the one to quote from.
- A signal keeps the names the model wrote and, separately, the links to the
  graph. A name that matched nothing is still visible.
- A judgment belongs to one assumption and one signal. No table has a column for
  a verdict on the thesis.
- Statuses and types are stored as plain strings and checked by the enums in
  `schemas/`.

## What always holds

| Rule | Where it is enforced |
| --- | --- |
| A signal's quote is an exact part of its segment | `signals/grounding.py` |
| Segments cover a document from start to end, with no gap | `resolve_segments` |
| A company or node is matched by an exact name, or not at all | `graph/entity_resolution.py`, `graph/graph_mapping.py` |
| Every page shows the same signals | `common/current_signals.py` |
| A citation names a passage the model was given | `resolve_cited_chunk` |
| A pair is judged once, and saved as soon as it is paid for | `pending_pairs`, `judge_next_pairs` |
| A run uses one model, one reasoning setting and one prompt | `check_run_can_continue` |
| A thesis has one open run, and one step at a time | `open_mapping_run`, `one_step_at_a_time` |
| The agent cannot write evidence | `theses/agent_tools.py` |
| Every signal leads to the model and prompt that produced it | `prompt_version_id` and `model_name` on `ExtractionRun` |
| No model is called without a button press | `require_explicit_provider_action` |
| Trial runs write only into the trial database, and official runs use only the two measured models | `ai/providers/run_guard.py` |

## When something fails

| What happens | What the system does |
| --- | --- |
| The model or embedding service is down | Answers 502 with the reason |
| The prompt in the code is not on record | No call is made, and the page names the command that records it |
| It goes down during an extraction | The run is marked failed, and the page keeps showing the previous run's signals |
| One segment cannot be extracted, after two tries | The same: a document with a silent gap would look fully read |
| A document cannot be split into segments, after two tries | It is not extracted, and the page says why |
| It goes down during a mapping run | Judged pairs are kept, and the run stays open to be continued |
| One judgment cannot be used | That pair is counted as failed, the run goes on, and the next run tries it again |
| An answer was cut off at the token limit | It counts as a failure, even if part of it could be read |
| The page is closed or reloaded during a run | The run waits. The button continues it from the saved plan |
| Two tabs continue the same run | The second one gets 409 and judges nothing |
| The API stops during a step | Saved pairs are kept. The calls that were on their way are made again when the run is continued |
| The model or the judge's prompt changed since the run opened | The run is closed as failed, its judgments are kept, and a new run carries on |

## HTTP API

| Area | Reads | Writes | Calls a paid service |
| --- | --- | --- | --- |
| System | `GET /health`, `/capabilities` | | |
| Documents | `GET /sources`, `/sources/{id}` | `POST /sources` | `POST /sources/{id}/extract`, `/sources/{id}/index`, `/sources/extract-all`, `/sources/index-all` |
| Graph | `GET /companies`, `/companies/{id}`, `/nodes`, `/nodes/{id}`, `/graph` | | |
| Ask | | | `POST /ask` |
| Theses | `GET /theses`, `/theses/{id}`, `/theses/{id}/runs` | `POST /theses`, `/theses/{id}/confirm`, `/theses/{id}/archive` | `POST /theses/{id}/decompose`, `/theses/{id}/map-evidence` |
| Overview | `GET /dashboard`, `/evaluation`, `/evaluation/{id}`, `/reports`, `/reports/{id}` | `POST /reports` | |

A route in the last column needs the header `X-Confirm-Provider-Action: true` and
answers 428 without it. The Evaluation and Reports pages work but are not in the
menu.

## How it is tested

- **Tests** run on in-memory SQLite with fake models, so they need no key and no
  network.
- **CI** runs them on every push, with the linters and the frontend build. A
  separate job uses a real Postgres for what SQLite cannot do: the migrations, and
  the search by vectors.
- **Quality** is measured apart from the tests, by scripts that run on the real
  database. The results are in [evaluation.md](evaluation.md).

## Left out on purpose

- **No login.** Run it on your own machine only.
- **No background worker.** A mapping run moves only while its page is open. It
  can be continued later, but it does not finish by itself.
- **One API process.** The rule of one step at a time is kept in memory, and no
  database rule stops a pair from being stored twice. A second process would need
  one.
- **A judgment does not point at its run.** The run's record lists the pairs it
  chose, so the link can be worked out, but it is not a column.
- **Links in the graph are followed one step only.** They were written by hand, and
  the pages say which ones do not show their source
  ([how the graph is kept](graph-seeding-guideline.md)).
- **No live data.** Ask answers from the stored documents and says what is
  missing.
