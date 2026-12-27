# The model calls

The product calls a language model in six places. For each one, this page says what
goes in, what must come back, what code checks before the answer is used, and what
happens when it fails. [architecture.md](architecture.md) shows where the calls sit
in the whole system.

| # | Call | How often | Tool the model must call | Prompt version |
| --- | --- | --- | --- | --- |
| [1](#1-cut-a-document-into-segments) | Cut a document into segments | Once a document, before its first extraction | `record_document_segments` | `v2-en` |
| [2](#2-extract-signals) | Extract signals | Once a segment | `extract_signals` | `v1.9-en` |
| [3](#3-answer-a-question) | Answer a question | Once a question | `answer_with_citations` | Not recorded, because no answer is stored |
| [4](#4-split-a-thesis-into-assumptions) | Split a thesis into assumptions | Once a story, and again on request while it is a draft | `decompose_thesis` | `v1` |
| [5](#5-judge-one-signal-against-one-assumption) | Judge one signal against one assumption | Once a pair | `map_thesis_impact` | `v1-en` |
| [6](#6-take-one-agent-turn) | Take one agent turn | Up to 8 turns an assumption, only with `THESIS_AGENT=on` | Its own choice of four | `v1` |

The prompts are in `backend/app/ai/prompts/`, one file for each call. A seventh file,
`select_candidates.py`, is used only for a measurement: it shows the model every
signal at once, to compare with the way call 5's pairs are chosen.

## Rules every call follows

**The model answers by filling in a form.** Each request offers one tool whose input
is described by a schema, and requires the model to call it. Claude is told the
tool's name. DeepInfra answers that with a 400, so it is told "any tool", which is
the same thing when only one is offered. Only the agent chooses for itself.

**An answer that was cut off is a failure.** A reply that reaches the token limit
(16,384) can hold half a list of signals and still look valid. So only
`stop_reason == "tool_use"` counts.

**Code checks the answer.** A Pydantic model checks its shape, and then each call has
checks of its own, listed below. The schema sent with the request guides the model;
the check in code is what the rest of the system relies on.

**One known fault is repaired, and nothing else.** Sometimes a list comes back as a
string of JSON. `repair_tool_input` turns it back into a list. Anything else that is
wrong is refused, not guessed at.

**"The service is down" and "this answer is unusable" are two errors.** The first is
`ProviderUnavailableError`. The next call would meet it too, so the work stops and
the page shows the reason. The second concerns one segment or one pair.

**What does not change goes first.** The rules at the head of a prompt, and the tool,
are marked for caching. In the first large mapping run, 83% of the input tokens were
read from the cache.

**Reasoning is a setting.** `DEEPINFRA_THINKING_BUDGET` is how many tokens the model
may spend thinking before it fills in the form. It was 2,048 for the results in
[evaluation.md](evaluation.md), and an extraction or mapping run records it.

**A trial cannot touch the real results.** `run_guard.py` stops a call before it is
made: trial runs may write only to the trial database, and official runs may use
only the two models that were measured. Asking a question writes nothing, so it is
not guarded.

## 1. Cut a document into segments

| | |
| --- | --- |
| **In** | The title and the whole text |
| **Out** | For each part: the words it begins with, and the company it is about |
| **Checked** | Those words are in the text, one after another; the parts are in order; and the first one is at the very start |
| **When it fails** | The model is asked once more. If that answer fails too, nothing is stored and the document is not extracted |
| **Code** | `segment_document.py`, `resolve_segments` |

The model points and code cuts, so a segment's text is always the document's own. Only
the words are compared. A line break written as a space, or a different quotation
mark, does not change where a part begins.

A partly usable answer is refused as a whole, because the missing part would never be
read and nobody would notice.

The first version split at headings with a text rule. It fitted one layout and failed
silently on the others.

The parts carry a label of their own, `segmentation_version`, which is not the
prompt's version. A new way of cutting is stored beside the old one, because the
labelled cases point at the old one. The mock makes one segment of the whole document
and labels it `mock`, so a real model never reuses that split.

## 2. Extract signals

| | |
| --- | --- |
| **In** | One segment, the company it is about, and the document's title, source and dates |
| **Out** | A list of signals: company, node, one of 19 types, sentiment, summary, the exact quote, and labels for how good the evidence is |
| **Checked** | In this order: the shape; the quote is in the segment, letter for letter; duplicates in the same document; the names against the graph |
| **When it fails** | A segment is tried twice. If it fails twice, the run is marked failed, none of its signals are stored, and the page keeps showing the previous run |
| **Code** | `extract_signal.py`, `run_source_extraction` |

- **Eight segments at once.** The answers are put back in the document's order before
  they are merged, so the result is the same as reading one after another. After a
  failure no new segment is sent. The calls already on their way are waited for, and
  their tokens are counted.
- **Quote.** No exact quote, no signal. 5 of 1,365 signals were dropped here. A pasted
  article is stored with plain line breaks: a browser sends each one as two
  characters, and a quote across two lines would never match.
- **Missing labels.** A label the model left out becomes "unknown" instead of failing
  the whole document. The type and the summary are required.
- **Duplicates.** Signals with the same company, node and type are one signal. The one
  marked more important is kept, then the one with the better source.
- **Names.** A company or node that the graph does not have is kept as text, with an
  empty link.
- **Nodes.** The prompt lists 17 of the graph's 18 nodes. The missing one,
  facility engineering, never appears in a signal. The list is part of the prompt's
  text, so changing it needs a new version.

The company a segment is about comes from call 1. A paragraph often describes a
company without repeating its name. In an early check on one such paragraph, 0 of 6
signals got the right company, and all of them did once the model could see the
heading above it.

## 3. Answer a question

| | |
| --- | --- |
| **In** | The question, what the graph knows about the companies in it, and five passages marked S1 to S5 |
| **Out** | An answer, its citations, a confidence, and what is missing |
| **Checked** | Each citation names one of the five passages |
| **When it fails** | The page shows the reason. Nothing is stored either way |
| **Code** | `answer_with_citations.py`, `answer_question` |

The form lists the ids that may be cited in this request. Models still answer with
`S3-1` or `S3-die-size` when they quote one passage twice, so code reads those as S3
and drops any other id, with a line in the log.

Two things are **not** checked: whether the passage backs the sentence, and whether
the excerpt is word for word. Of 199 excerpts, 118 were.

## 4. Split a thesis into assumptions

| | |
| --- | --- |
| **In** | The story in the user's own words |
| **Out** | A title, and one to six assumptions, each with an importance and a node or none |
| **Checked** | The shape, with no field for a verdict and no extra fields allowed; node names, exactly |
| **When it fails** | The draft stays as it was |
| **Code** | `decompose_thesis.py`, `decompose_thesis` in `services/theses/` |

The prompt asks for assumptions that a passage could support **and** that a passage
could weaken. "The outlook is bright" has no such passage, so it would stay
unresolved forever.

The thesis must be a draft without judgments. That is checked before the call, so
that a call which would be refused is never paid for, and again after it with the row
locked, because the user may have confirmed the thesis in the meantime.

A node name that matches nothing is saved as empty, and the page tells the user.
Then the user reads the assumptions and confirms them. Nothing is judged before that.

## 5. Judge one signal against one assumption

| | |
| --- | --- |
| **In** | The thesis title, one assumption with its importance, and one signal with its quote |
| **Out** | Support, weaken, neutral or unclear; a weight; a confidence; a reason |
| **Checked** | The shape only |
| **When it fails** | A bad answer: this pair is counted as failed, and the next run tries it again. The service is down: the step stops, and the pair is still to be judged |
| **Code** | `map_thesis_impact.py`, `judge_next_pairs` |

The direction is the model's opinion, and no code can check it. Against a person it
agreed on 9 of 20 supports and 3 of 14 weakens, so the thesis page calls its answers
leads to check.

The judge is not told how the signal was found, or what other signals say. What code
already knows is not asked: which pair it is, and how far apart the two are on the
graph.

Eight pairs are judged at the same time. The rules and the assumption are the same for
up to 80 signals, so they come first and are cached, and the signal comes last.

## 6. Take one agent turn

| | |
| --- | --- |
| **In** | The rules, one assumption, the evidence found so far, and the conversation up to now |
| **Out** | A call to `search_passages`, `find_signals`, `graph_neighbors` or `submit_candidates` |
| **Checked** | Each tool's input; and each signal handed in: it exists, is current, is not judged yet, and was shown to the agent |
| **When it fails** | The first round's result stands. The run records why the agent stopped |
| **Code** | `thesis_agent.py`, `agent_runtime.py`, `agent_tools.py`, `agent_stage.py` |

A wrong tool input is answered with an error that the agent can read and correct, up
to three times. That is why nothing is repaired here, unlike in the other calls.

**Limits for one assumption:** 8 turns, 16 tool calls, 80,000 input tokens, 120
seconds and 15 signals handed in. Just before one of them runs out, the agent gets a
last turn in which it can only hand in what it has.

**It cannot write evidence.** What it hands in goes to call 5, which is not told the
agent's reasons.

It is off by default: in 9 runs it added 2 pairs, neither of the kind it was looking
for.

## Changing a prompt

1. Edit the text, and give it a new label. The label is the constant above the text.
   Then add the text's digest to `LABELLED_TEXTS` in `test_prompt_labels.py`, which
   fails until it is there and shows the digest it expects. Older lines never change,
   because finished runs name the label to say which text they used.
2. Record it: `.venv/bin/python -m backend.scripts.register_prompt_version --all`.
   A run looks up its prompt by the exact text and refuses to start without a match.
3. For extraction, run the 37 labelled cases before extracting the documents again.
   The new signals replace the old ones on every page, and the judgments on the old
   ones stop counting.

## Which model, and what it costs

DeepSeek V4.1 Flash with reasoning, through DeepInfra. On the same 37 labelled cases,
three times each:

| | Recall | Precision | Cost of one pass | Middle time for one segment |
| --- | --- | --- | --- | --- |
| DeepSeek V4.1 Flash | 0.68–0.84 | 0.39–0.46 | $0.03 | 5.9 s |
| Claude Sonnet 5 | 0.62–0.73 | 0.40–0.46 | $0.22 | 4.3 s |

The ranges overlap, so the set is too small to call one better. Flash costs about a
seventh as much, and is slower.

What the calls have cost so far:

| Work | Calls | Cost |
| --- | --- | --- |
| Extracting 26 documents | 557 | At most $0.68 |
| Judging 320 pairs | 320 | $0.096 |
| Judging every pair of three assumptions, for a measurement | 3,156 | About $0.99 |
| Nine agent runs, for a measurement; judging what they found is not included | | $0.071 |

`ai/pricing.py` holds the prices, and `backend/scripts/summarize_trace.py` works out
the cost of a run from its trace.
