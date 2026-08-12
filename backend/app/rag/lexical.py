"""Lexical retrieval (BM25) and rank fusion (RRF).

Why lexical retrieval at all, when the system already has dense vectors: dense
embeddings capture topic, not spelling. A query naming `1-gamma`, `EMIB-T`, or
`SCA`/`RPO` gets chunks about the right subject that never contain the token,
which is useless when the identifier *is* the question. Measured on the Week 9.6
set, dense-only document recall@5 was 0.750 while BM25 alone reached 0.917.
See docs/learning/week-09-takeaways.md §3.

The two methods fail in opposite directions, which is what makes fusing them
sensible rather than redundant.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass

# Latin letters, digits, and the punctuation that glues identifiers together
# (1-gamma, EMIB-T, GB300, voyage-4-lite) stay in one piece. Splitting these is
# precisely the mistake that would remove BM25's whole contribution.
LATIN_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-.]*")
CJK_CHAR_PATTERN = re.compile(r"[㐀-鿿]")

# k1 controls how fast term frequency saturates. At 1.5 a term appearing five
# times counts roughly twice as much as appearing once, not five times -- a
# chunk repeating "載板" does not become five times more relevant.
BM25_K1 = 1.5
# b controls how much document length is penalised. At 0.75 a long chunk needs
# proportionally more occurrences to score the same as a short one, which stops
# long chunks from winning simply by containing more words.
BM25_B = 0.75
# RRF's rank offset. Larger k flattens the curve, so the gap between rank 1 and
# rank 2 matters less. 60 is the value from the original RRF paper and needs no
# per-corpus tuning, which is the reason for choosing RRF in the first place.
RRF_K = 60


def tokenize(text: str) -> list[str]:
    """Latin and numeric runs verbatim, CJK as overlapping character bigrams.

    Chinese has no whitespace between words, so there is nothing to split on.
    The alternatives were a segmenter (jieba, a new dependency) or a Postgres
    full-text parser extension (zhparser or pg_jieba, absent from the pgvector
    image). At 156 chunks neither earns its cost: bigrams already give distinct
    terms with usable document frequencies, and unlike a segmenter they cannot
    mis-split a term they have never seen -- which matters for a corpus full of
    new product names.
    """

    tokens = [match.group(0).lower() for match in LATIN_TOKEN_PATTERN.finditer(text)]

    characters = CJK_CHAR_PATTERN.findall(text)
    # Bigrams only. A lone Chinese character is too ambiguous to be a useful
    # term, and indexing single characters would flatten the idf distribution:
    # common characters would appear in nearly every chunk and carry no signal.
    tokens.extend(
        characters[index] + characters[index + 1]
        for index in range(len(characters) - 1)
    )

    return tokens


@dataclass(frozen=True)
class BM25Index:
    """A BM25 index over a small in-memory corpus.

    Sized for this project: 156 chunks, rebuilt from scratch per run in well
    under a second. Precomputing per-document term counts and lengths is enough;
    an inverted index would be the right structure at a scale this corpus does
    not have.
    """

    term_frequencies: tuple[Counter, ...]
    lengths: tuple[int, ...]
    document_frequencies: Counter
    average_length: float

    @classmethod
    def build(cls, texts: list[str]) -> "BM25Index":
        tokenized = [tokenize(text) for text in texts]

        # Document frequency counts *documents*, not occurrences, so a term
        # repeated within one chunk still contributes 1. Hence set().
        document_frequencies: Counter = Counter()
        for tokens in tokenized:
            document_frequencies.update(set(tokens))

        lengths = tuple(len(tokens) for tokens in tokenized)

        return cls(
            term_frequencies=tuple(Counter(tokens) for tokens in tokenized),
            lengths=lengths,
            document_frequencies=document_frequencies,
            average_length=sum(lengths) / len(lengths) if lengths else 0.0,
        )

    def __len__(self) -> int:
        return len(self.lengths)

    def inverse_document_frequency(self, term: str) -> float:
        """How much seeing this term should surprise us.

        A term in every document says nothing; a term in one document says a
        lot. The +1 outside the log keeps the value non-negative even for a term
        occurring in more than half the corpus, which the unsmoothed
        Robertson/Sparck Jones form does not.
        """

        total = len(self)
        frequency = self.document_frequencies.get(term, 0)

        return math.log(1 + (total - frequency + 0.5) / (frequency + 0.5))

    def score(self, query: str) -> list[float]:
        """BM25 score per document, in corpus order."""

        # Deduplicated: a query repeating a term should not multiply that term's
        # weight, since the term's importance comes from the corpus, not from
        # how many times the user typed it.
        query_terms = list(dict.fromkeys(tokenize(query)))
        idf = {term: self.inverse_document_frequency(term) for term in query_terms}

        scores: list[float] = []

        for counts, length in zip(self.term_frequencies, self.lengths):
            if length == 0:
                scores.append(0.0)
                continue

            # The length penalty, computed once per document rather than per
            # term. A document at exactly average length gets k1 here.
            length_penalty = BM25_K1 * (
                1 - BM25_B + BM25_B * length / (self.average_length or 1.0)
            )

            total = 0.0
            for term in query_terms:
                frequency = counts.get(term, 0)

                if frequency == 0:
                    continue

                # frequency / (frequency + length_penalty) rises towards 1 as
                # frequency grows: that is the saturation. Multiplying by
                # (k1 + 1) only rescales it so a single occurrence in an
                # average-length document scores close to idf.
                total += (
                    idf[term]
                    * frequency
                    * (BM25_K1 + 1)
                    / (frequency + length_penalty)
                )

            scores.append(total)

        return scores

    def rank(self, query: str) -> list[int]:
        """Document positions, best first, dropping anything that scored zero.

        A zero score means no query term occurred at all. Those documents are in
        arbitrary order, so passing them into a fusion would inject noise
        dressed up as a ranking.
        """

        scores = self.score(query)
        ordered = sorted(range(len(scores)), key=lambda index: -scores[index])

        return [index for index in ordered if scores[index] > 0]


def reciprocal_rank_fusion(
    rankings: list[list[int]],
    k: int = RRF_K,
) -> list[int]:
    """Merge ranked id lists into one, best first.

    Chosen over a weighted score blend because cosine similarity lives in
    [-1, 1] while BM25 is unbounded and corpus-dependent: adding them requires a
    weight tuned per corpus, and any such weight is a hidden parameter that
    invalidates comparisons when the corpus changes. RRF reads only positions,
    so it has nothing to tune.

    The trade-off is that RRF discards score margins -- a document winning by a
    landslide and one winning narrowly both just occupy rank 1.
    """

    fused: dict[int, float] = {}

    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            fused[item] = fused.get(item, 0.0) + 1.0 / (k + rank)

    return sorted(fused, key=lambda item: -fused[item])
