# Design decisions

Why the system is built the way [architecture.md](architecture.md) describes. Each
entry gives the problem, the choice, what was turned down, what the choice costs,
and what would make it the wrong one.

The numbers are from the English system in December 2026 unless an entry says
otherwise. Their sample sizes and limits are in [evaluation.md](evaluation.md).

| | Question | Choice | Turned down |
| --- | --- | --- | --- |
| [1](#1-the-model-proposes-code-decides) | Can a model's answer be trusted? | Check it in code | A schema alone; a model checking itself |
| [2](#2-match-a-name-exactly-or-leave-it-empty) | Which company is meant? | Exact name or alias, else empty | Fuzzy matching |
| [3](#3-every-prompt-has-a-recorded-version) | Which wording produced this? | Store every prompt's text | Git history |
| [4](#4-small-labelled-sets-reported-as-counts) | How good is it? | Small labelled sets, shown as counts | One score |
| [5](#5-read-one-segment-at-a-time) | How to read a long article? | One subject at a time | The whole article at once |
| [6](#6-keep-every-extraction-show-the-newest) | What if a document is read again? | Keep both, show the newest | Overwrite |
| [7](#7-the-graph-lives-in-postgres-tables) | Where does the graph live? | In Postgres tables | A graph database |
| [8](#8-search-by-meaning-and-by-keywords) | How to find passages? | Vectors and keywords, merged by rank | Vectors alone; a search server |
| [9](#9-the-graph-finds-evidence-more-than-it-helps-search) | What is the graph for? | Finding evidence for a thesis | Relying on it in Ask |
| [10](#10-judge-chosen-candidates-one-pair-at-a-time) | What does the judge look at? | 80 candidates, one pair per call | Everything; everything at once |
| [11](#11-work-out-the-evidence-state-never-store-it) | Where is the conclusion? | Worked out on reading; no verdict | A status column; a score |
| [12](#12-many-short-requests-instead-of-a-worker) | How to run something long? | Short steps, progress in Postgres | A queue and a worker |
| [13](#13-threads-only-around-the-model-call) | How to make it faster? | Threads around the model call | Async everywhere |
| [14](#14-the-agent-only-nominates) | Where does an agent fit? | It suggests, the judge decides | An agent that does it all |
| [15](#15-one-small-interface-per-outside-service) | Which model? | Any, behind one interface; chosen by measuring | A framework; an SDK in the services |
| [16](#16-nextjs-in-front-of-fastapi) | Why two servers? | Next.js for pages, FastAPI for data | One of them doing both |

## Trusting the output

### 1. The model proposes, code decides

**Problem.** A model's answer looks the same whether it is right or made up.

**Choice.** The model fills in a form (a tool with a schema), and code checks what
it wrote: a quote must be in the source word for word, a node must exist, a
citation must name a passage it was given. What fails is dropped or refused.

**Turned down.** Trusting the schema, which only guarantees the shape. Asking a
model to check itself, which can be wrong in the same way twice.

**Cost.** A true fact is lost when the model changes one character of its quote; 5
of 1,365 signals were dropped by this check. And a real quote does not prove that
the summary follows from it. Nothing checks that.

**Change it when** documents arrive with untidy text, such as scans or PDFs: compare
after evening out spaces and line breaks.

### 2. Match a name exactly, or leave it empty

**Problem.** One company is written many ways: 美光, Micron, MU.

**Choice.** One lookup, used everywhere: the name, the English name, the ticker, or
an alias from a table where every entry says where it came from. No match leaves
the link empty and keeps the name as it was written. A wrong company reads as a
fact; an empty one is visibly missing.

**Turned down.** Fuzzy matching, and asking a model which company is meant.

**What happened without it.** Ask had its own looser matching until week 11. It
read Unimicron as Micron, and named a wrong company in 6 of 30 test questions.

**Cost.** 138 of 1,052 signals name a company that was not found in the graph. They
are shown, but the company pages and the company rule cannot find them.

**Change it when** the alias table gets too long to keep by hand.

### 3. Every prompt has a recorded version

**Problem.** After a prompt is edited, nobody can say which wording produced an old
result.

**Choice.** The exact text of each prompt is stored, and a run names the version it
used. If the text in the code is not recorded, the run refuses to start.

**Turned down.** Relying on git history, which says what the code was but not which
version a stored result came from. A prompt-tracking service, which is one more
thing to run.

**Cost.** Editing a prompt also needs a new label and one command. Splitting a
thesis into assumptions does not record its version, because the user reads and
confirms the result.

**Change it when** people who do not write code start editing prompts.

### 4. Small labelled sets, reported as counts

**Problem.** Without labels nothing can be claimed, and one person can only label so
much.

**Choice.** 37 labelled cases for extraction, 30 questions for search, 54 pairs for
the judge. Results are given as counts or ranges. For the larger measurements, the
rule for reading the result was written down before the run.

**Turned down.** One accuracy figure. A model grading a model as the only measure.

**What it showed.** The judge agrees with a person on 9 of 20 supports and 3 of 14
weakens. That is why the thesis page calls its answers leads to check.

**Cost.** Many differences are too small to tell apart, and one labeller's habits
are in every number.

**Change it when** there is a second labeller, or real users whose behaviour can be
measured.

## Keeping the data

### 5. Read one segment at a time

**Problem.** Given a long article in one go, the model misses facts. On one
17,000-character document of the earlier Chinese set, reading part by part found
three times as many different signals.

**Choice.** A model marks where each subject begins and names the company; facts
are then extracted from one segment at a time.

**Turned down.** One call per document. Splitting at headings by rule, which fitted
one layout and failed silently on the next. Splitting every so many characters,
which cuts a fact off from the company it is about.

**Cost.** One more call per document to find the segments, then one per segment. For
26 documents that was 557 extraction calls, at most $0.68. It also takes longer,
which is why several segments are read at once.

**Change it when** a model reads long text without missing facts. The same labelled
cases can show it.

### 6. Keep every extraction, show the newest

**Problem.** Reading a document again with a better prompt gives a different set of
signals, while earlier judgments point at the old set.

**Choice.** Each extraction is a run with its own signals. One function says which
runs are current, and every page asks it. Old signals and their judgments stay in
the database and stop counting.

**Turned down.** Overwriting, which erases what a judgment was based on. A
"current" mark on each signal, which is a second truth to keep in step.

**Cost.** Any new query has to apply the filter. And after a document is read again,
its judgments do not count until the new signals are judged.

**Change it when** the filter gets slow: store the current run's id on the
document.

### 7. The graph lives in Postgres tables

**Problem.** The system has to know which company works in which step of the supply
chain, and which step feeds which.

**Choice.** Ordinary tables next to everything else.

**Turned down.** A graph database such as Neo4j. There are 97 companies, 18 nodes
and 137 links, and every question asked of them is one step long, which is a join. A
second database would have to be kept in step with the first.

**Cost.** Following links over several steps would need recursive SQL.

**Change it when** the product needs long paths over a graph too large to hold in
memory.

## Finding things

### 8. Search by meaning and by keywords

**Problem.** Vectors find a passage that says the same thing in other words, and
miss an exact product name. Keywords do the opposite.

**Choice.** Search both ways and merge the two lists by position (reciprocal rank
fusion), because their scores are not on the same scale. The keyword index (BM25)
is kept in memory and rebuilt when the passages change.

**Turned down.** Vectors alone. A search server such as Elasticsearch, which is a
second store to run and fill. Postgres' own text search, which does not rank by
BM25.

**What it showed.** On 30 English questions, recall@5 went from 0.643 to 0.664 with
this and document titles added: 3 questions better, 2 worse, too close to call. On
30 questions over the earlier Chinese documents the same change went from 0.67 to
0.77.

**Cost.** Every API process builds its own index. It takes half a second for 205
passages and grows with them.

**Change it when** there are tens of thousands of passages: move BM25 into a
Postgres extension or a search server.

### 9. The graph finds evidence more than it helps search

**Problem.** The graph was meant to help everywhere. The one earlier test could not
tell, because Ask recognised a company in only 5 of its 34 questions.

**What it showed.** In Ask it makes no clear difference. On 30 questions recall@5 is
0.664 without it, 0.668 with 9 links between nodes and 0.702 with today's 41. On 33 more,
written about supply relations, it is 0.720, 0.674 and 0.737. There, 41 links did better
than no graph on 3 questions and worse on 1, so the result is unclear. For theses it does
make a difference: of 312 pairs that point one way or the other, 31 were found only by
going one step along the graph, and that was with the 9 links. More links did not find
more: on eight new assumptions, 41 links found 353 pairs and 9 links found 354.

**Choice.** Ask always searches the plain question by itself. For each company it
adds one search with the names of its nodes, which can add votes but not replace
the question. In the answer, the graph's use is to show how the company fits into
the chain. For theses, one step along the graph is one of the four rules.

**Turned down.** Adding the names of competitors to the search. It scored higher
with the names as they are stored, many of them in Chinese, and no better with the
same names in English, so the gain was noise.

**Cost.** One more search for each company in the question.

**Change it when** a larger set of questions shows a difference. If the graph hurts,
take it out of the search and keep it in the answer.

## Judging a thesis

### 10. Judge chosen candidates, one pair at a time

**Problem.** Three assumptions against 1,052 signals are 3,156 pairs, and only 312
of them point either way.

**Choice.** Four cheap rules choose up to 80 signals for each assumption, and each
pair gets its own call. Every stored judgment then has one assumption, one signal
and one reason. A bad answer spoils one pair, and a new signal needs only its own
calls.

**Turned down.** Judging every pair ($0.99 for these three, and growing with every
document). Showing the model all signals at once: it is cheap and found more, but
the same question gave 74, 81 and 136 of 147 in three tries, and an answer that
moves that much cannot be stored as evidence.

**Cost.** The rules miss more than half: they found 42 of 108, 49 of 147 and 28 of
57 of the pairs that point either way.

**Change it when** calls are cheap enough to judge everything.

### 11. Work out the evidence state, never store it

**Problem.** A stored conclusion goes stale as soon as a judgment is added or a
document is read again.

**Choice.** One function works the state out from the judgments each time a page is
opened. Nothing in the system stores or shows a verdict on the whole thesis: that
is the reader's to draw.

**Turned down.** A status column that every writer has to update. A score, which
looks more exact than the evidence is.

**Cost.** The label is coarse. One weakening judgment against forty supporting ones
is still "mixed", so the page shows the counts next to it.

**Change it when** working it out gets slow. Then cache it, with the judgments still
the only truth.

### 12. Many short requests instead of a worker

**Problem.** Judging 320 pairs takes minutes, and the web server stops waiting for
one request after 300 seconds.

**Choice.** The page asks for one step at a time. The plan and the progress are in
Postgres, so any later request can continue the run. Each judged pair is saved on
its own, so a crash loses only the calls that were on their way.

**Turned down.** A queue with a worker (Celery and Redis): two more things to run,
for one user. One long request, which loses everything when it breaks.

**Cost.** The run moves only while the page is open. And the lock that keeps one
step running at a time is in the memory of one API process.

**Change it when** there are several users, or runs have to finish by themselves. The
steps stay as they are, and a worker calls them instead of the page. The lock then
moves into the database, with a rule against storing a pair twice.

### 13. Threads only around the model call

**Problem.** A judge call takes about 3 seconds, nearly all of it waiting. One after
another, 320 pairs took about 20 minutes.

**Choice.** Eight calls wait at the same time, each on its own thread. Reading rows
and saving answers stay on the request's own thread, because a database session
must not be shared.

**Turned down.** Async code everywhere: the database driver, the model client and
every service in between would have to change for the same gain.

**What it showed.** 114.7 seconds of calls were done in 17.3 seconds.

**Cost.** Anything a thread touches has to be its own. The model client keeps the
token count of its last call, so each thread gets a copy.

**Change it when** hundreds of calls have to wait at once.

### 14. The agent only nominates

**Problem.** Fixed rules cannot try other words or follow a lead. An agent can, but
what it does cannot be predicted.

**Choice.** The agent is sent only where evidence is missing or one-sided. It reads,
and hands in signal numbers, which code checks. The same judge then decides,
without being told why a signal was chosen. The worst a confused agent can do is
waste a few cheap calls.

The loop is written here, about 430 lines, so that budgets, stop reasons and the
trace sit at every turn, and so that tests can play scripted turns without a
network.

**Turned down.** An agent that searches, judges and writes. A framework such as
LangGraph, which would hide the loop for a job with four tools.

**What it showed.** Nine runs cost $0.071 and added 2 pairs, both supporting, while
the agent was looking for the opposite. So it is off by default.

**Cost.** About 2,000 lines, counting its tools and its place in a run, for a part
that is off.

**Change it when** there are more documents. The limit of 80 candidates then leaves
more out, and there is more for an agent to find. The same reference answers can
measure it.

## The shape of the system

### 15. One small interface per outside service

**Problem.** Models and prices change every few months.

**Choice.** The services know one interface with two calls: fill in this form, and
take one agent turn. DeepInfra accepts Claude's request format, so both share one
implementation. A mock answers without a network. A guard keeps trial runs out of
the real database.

**Turned down.** A framework such as LangChain, for two calls. Using a vendor's SDK
from the services: a test now fails if anything outside `ai/providers/` imports it.

**What it showed.** Adding DeepSeek V4.1 Flash took one class of under 100 lines,
and choosing it over Claude Sonnet 5 is a setting. The choice was made by running
both on the same labelled cases: their recall and precision overlap, and Flash
costs about a seventh as much.

**Cost.** A feature that only one vendor has needs a change to the interface.

**Change it when** a needed model does not speak this format: add one class.

### 16. Next.js in front of FastAPI

**Problem.** The pages are easiest to build in React, and the model, data and
measuring code in Python.

**Choice.** Two servers. The browser talks only to Next.js, which calls the API from
the server side. Pages arrive filled in, the API needs no cross-origin rules, and
the header that allows a paid call is added on the server.

**Turned down.** One Next.js app that starts Python scripts. A React app that calls
the API from the browser.

**Cost.** Two servers to run, and the shape of every answer is written twice: in
Pydantic and in TypeScript, by hand.

**Change it when** the two shapes drift apart: generate the TypeScript from the
API's own description.
