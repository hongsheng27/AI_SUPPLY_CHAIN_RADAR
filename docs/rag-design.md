# How search works

Two parts of the product look for text. Ask looks for passages to answer from. A
mapping run looks for signals to judge. They share the vectors and the company
names, and little else, because they need different things:

| | Ask | A mapping run |
| --- | --- | --- |
| Looks through | 205 passages of the documents | 1,052 signals already extracted |
| By meaning | The question against each passage | The assumption against each signal's summary |
| By words | Keywords (BM25) | The companies it names, its node, and the nodes next to that |
| Keeps | The best 5 | Up to 80 for each assumption |
| Because | One prompt has to hold them, and one answer comes out | Each one gets its own judgment, so missing one costs more than one too many |

This page is about the first. The second is in
[architecture.md](architecture.md#choosing-candidates).

## Preparing a document

1. **Cut.** The text is cut into passages of 2,000 characters. Each one repeats the
   last 250 characters of the one before, so that a sentence on the border is whole in
   at least one of them. The cut counts characters and does not look for the end of a
   sentence.
2. **Add the title.** A paragraph from the middle of an article rarely says what the
   article is about. So each passage is stored twice: `content` is the exact text, and
   `indexed_text` is the title and then the text. Search reads `indexed_text`. Quotes
   and prompts use `content`, so nothing is quoted that the source does not say.
3. **Make a vector.** `indexed_text` becomes 1,024 numbers (Voyage, `voyage-4-lite`).
   Passages are sent as "document" and questions as "query", because the service
   treats the two differently. Sixteen passages go in one request, and nothing is
   stored unless every passage of the document got its vector.

Pressing **Index for search** again only fills in what is missing.

## One search

**By meaning.** Postgres orders the passages by how close their vector is to the
question's (cosine distance, with pgvector). There is an index for this (HNSW), but
with 205 passages Postgres reads them all, which is exact and takes about 2 ms. The
index starts to matter with a larger set.

**By keywords.** BM25 gives a passage points for each word of the question it holds,
more for a rare word than for a common one. It knows the exact names that vectors blur,
such as `GB300` or `EMIB-T`.

- English words are only made lower-case. "Substrate" does not find "substrates".
- No list of English stop words is needed: a word that is in nearly every passage is
  worth almost nothing.
- Chinese text is split into words by jieba, which is taught the company names first,
  so that it does not cut them in half.

**Together.** Each side hands in its best 20. A passage gets 1 / (60 + its position)
from each list it is on, and the five highest totals win (reciprocal rank fusion):

| Passage | By meaning | By keywords | Total |
| --- | --- | --- | --- |
| A | 3rd | 8th | 1/63 + 1/68 = 0.031 |
| B | 1st | not found | 1/61 = 0.016 |

A wins, because both sides found it. Only positions count, since the two scores cannot
be compared: one ends at 1, the other has no upper end.

If no word of the question is in any passage, the order by meaning stands alone.

## What Ask adds

Take the question "Is TSMC expanding advanced packaging?"

1. **Recognise the companies.** Every company it names, by name, English name, ticker
   or alias, as a whole word. Here: TSMC.
2. **Look around in the graph.** TSMC works in two nodes, Advanced Node and CoWoS /
   Advanced Packaging. Six nodes are linked to those: AI Chip Demand, HBM, ABF
   Substrate, packaging equipment, packaging and testing, and facility engineering.
3. **Search twice.** Once with the question as it is, and once with those eight names
   added. A question about two companies is searched up to three times: companies on
   the same nodes share one search, and a company on no node adds none.
4. **Merge all the lists** in one fusion, by the rule above. The plain question always
   keeps its own votes. The extra votes can still move a passage out of the first five,
   as they did in one of the 30 questions below with the graph of week 11.

The five passages are marked S1 to S5 and given to the model with the graph's facts.
Competitors are among those facts, but they are not searched for: that would look for
the competitors. The model and the page see the companies' English names, because the
graph holds some of them in Chinese.

All the texts of one question are sent to the embedding service in one request, so a
second search does not mean a second wait.

## How well it works

Recall@5: the share of the documents that should be found that are in the first five
passages. 30 questions, written before any search was run on them, over 26 English
documents.

| | Recall@5 | Questions with at least one right document |
| --- | --- | --- |
| Vectors only, without titles | 0.643 | 87% |
| With titles and keywords (the product) | 0.664 | 90% |
| The same, with the graph of week 11 (9 links between nodes) | 0.668 | 90% |
| The same, with today's graph (41) | 0.702 | 90% |

One question is worth 3.3 points, so none of these differences can be told from
chance. On 33 later questions, written about supply relations, recall@5 is 0.720
without the graph and 0.737 with 41 links (3 better, 1 worse), which is unclear too.
On 30 questions over the earlier Chinese documents, titles and keywords went
from 0.67 to 0.77. Every way of using the graph that was tried is listed in
[week-11.md](learning/week-11.md).

What the numbers do not say: they count documents, not whether the right paragraph of
the document was found, and not whether the answer was right.

## What it cannot do

- **Broad questions.** Five passages cannot compare ten companies.
- **Time.** An old article counts as much as a new one. There is no filter by date.
- **Saying "nothing found".** Five passages always come back, even if none fits. The
  model is asked to say what is missing.
- **Small differences in wording.** Keywords match exactly. The vectors have to catch
  the rest.

## Where it is in the code

| Step | Function |
| --- | --- |
| Cut and add the title | `chunk_text`, `build_indexed_text` in `rag/chunking.py` |
| Index a document | `index_source_document` in `services/documents/` |
| Search by meaning | `search_document_chunks_by_embedding` in `rag/retrieval.py` |
| Search by keywords | `BM25Index` in `rag/lexical.py`, kept in memory by `rag/lexical_index.py` |
| Merge | `reciprocal_rank_fusion`, called by `search_document_chunks_multi_query` in `rag/hybrid.py` |
| Companies and their nodes | `detect_companies_in_text`, `expand_graph_context` in `services/graph/` |
| Plan the searches | `plan_search` in `services/ask/` |
| Measure | `backend/scripts/run_retrieval_eval.py` |

The keyword index is built from the passages when it is first needed, in about half a
second, and again when they have changed. Passages, vectors and the text itself are
only in Postgres.
