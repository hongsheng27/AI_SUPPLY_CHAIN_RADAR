# Scripts

Run a script from the repository root:

```bash
.venv/bin/python -m backend.scripts.<name>
```

They use the database and the keys in `.env`, as the API does. Most explain themselves
with `--help`; `seed_sample_thesis`, `map_thesis_impacts` and `report_thesis_evidence`
take no options and start at once.

**Calls** says what the script pays for: `model` is a language model, `vectors` is the
embedding service. **Changes** says what it changes in the database.

## Setting up a database

Safe to run again: each one adds only what is missing.

| Script | What it does | Calls | Changes |
| --- | --- | --- | --- |
| `register_prompt_version --all` | Records every prompt under its version. Extraction and mapping refuse to start without it | – | Prompt versions |
| `seed_supply_chain_graph` | Companies, nodes and the links between them | – | The graph |
| `seed_company_aliases` | Other names for the companies, each with its source | – | Aliases |
| `seed_sample_thesis` | One example thesis with its assumptions | – | One thesis |
| `insert_one_source_document` | Adds one document from a text file | – | One document |

## Working on many documents

The pages do the same for one document at a time.

| Script | What it does | Calls | Changes |
| --- | --- | --- | --- |
| `extract_source_documents` | Extracts signals from every document that has none yet, and cuts it into segments first if needed. Can be stopped and started again | model | Segments, runs and signals |
| `segment_source_documents` | Only cuts documents into segments, to look at them before extracting or to do one again with `--replace`. `--status` calls no model | model | Segments |

## After the graph has changed

| Script | What it does | Calls | Changes |
| --- | --- | --- | --- |
| `report_unmapped_graph_entities` | Lists the company names in the signals that the graph does not know, into `outputs/graph/` | – | Nothing |
| `resolve_signal_companies` | Links stored signals to companies that can be found now. Only shows them without `--apply` | – | Signals without a company |

## Trying one thing

| Script | What it does | Calls | Changes |
| --- | --- | --- | --- |
| `ask_question` | Asks one question, as the Ask page does | model, vectors | Nothing |
| `map_thesis_impacts` | Judges one pair of the example thesis | model | One judgment |
| `report_thesis_evidence` | Prints the evidence for the example thesis | – | Nothing |
| `summarize_trace` | Time, tokens, cache use and estimated cost of a run, from its trace | – | Nothing |

## Measuring

Results go to `outputs/`, which is not in git. What they showed is in
[evaluation.md](../../docs/evaluation.md).

**Extraction**, against labelled cases:

| Script | What it does | Calls | Changes |
| --- | --- | --- | --- |
| `seed_golden_cases`, `seed_holdout_cases` | Store the labels: 20 cases in the first set, and 17 that were kept aside | – | Labelled cases |
| `select_holdout_segments` | Draws the segments to label, by a rule and not by eye | – | Nothing |
| `extract_labelled_segments` | Runs the 30 labelled segments through a model and saves the answers | model | Nothing |
| `score_golden_cases`, `score_holdout` | Score answers that are already there | – | Nothing |
| `run_evaluation` | Runs and scores all cases for the Evaluation page | model | Evaluation runs |

**Search**, against questions with known documents:

| Script | What it does | Calls | Changes |
| --- | --- | --- | --- |
| `retrieval_eval_set`, `retrieval_eval_set_en` | The questions themselves; not run | – | Nothing |
| `run_retrieval_eval` | Recall of one way of searching | vectors | Nothing |
| `ask_links_eval_set` | The questions of `compare_ask_links`; not run | – | Nothing |
| `compare_ask_links` | Whether the graph's links help Ask find the right documents, on 33 questions about supply relations. Needs a copy of the database, and runs once | vectors | Nothing |
| `build_baseline_variant`, `build_chunk_variant` | Store other ways of cutting the documents, to compare with | vectors | Variants only |
| `build_stopwords` | Makes the list of Chinese stop words | – | A file in `rag/data/` |

**Theses**, against every pair judged once (the "oracle"):

| Script | What it does | Calls | Changes |
| --- | --- | --- | --- |
| `build_oracle` | Judges three assumptions against every signal. Without `--execute` it only checks the settings | model | Nothing |
| `compare_retrieval_v1` | How many of the pairs that matter the candidate rules find | vectors | Stored vectors only |
| `long_context_baseline` | The same, for a model that is shown all signals at once | model | Nothing |
| `compare_agent_v1` | What the search agent adds | model, vectors | Nothing |
| `compare_graph_links` | Whether week 12's links find more evidence for eight new assumptions. Needs a copy of the database without those links, and stops at a cost limit | model, vectors | Nothing |
| `judge_sample` | Draws pairs for a person to label without seeing the judge's answer, and scores them | – | Nothing |

## Kept as a record

These did their work once. They are here because the results depend on them.

| Script | What it did |
| --- | --- |
| `import_corpus_documents`, `import_translated_corpus` | Moved the project from Chinese documents to English ones |
| `align_labelled_segments`, `translate_segment_subjects` | Kept the labels and segments in step with that move |
| `backfill_indexed_text` | Added titles to passages that were stored without one |
| `probe_llm_segmentation`, `probe_block_extraction` | Showed that a model can cut a document, and that reading it in parts finds more |
| `probe_deepinfra`, `probe_ask_end_turn` | Found out how the two model services behave |
