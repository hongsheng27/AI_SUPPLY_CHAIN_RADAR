"""Lexical retrieval (BM25) and rank fusion (RRF).

Dense embeddings capture topic, not spelling: a query naming `1-gamma` or
`EMIB-T` retrieves chunks about the right subject that never contain the token.
Measured on the Week 9.6 set, dense-only document recall@5 was 0.750 and BM25
alone 0.917.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass

# Identifiers such as 1-gamma, EMIB-T and GB300 must stay in one piece.
LATIN_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-.]*")
CJK_CHAR_PATTERN = re.compile(r"[㐀-鿿]")

BM25_K1 = 1.5
BM25_B = 0.75
RRF_K = 60


def tokenize(text: str) -> list[str]:
    """Latin and numeric runs verbatim, CJK as overlapping character bigrams.

    Bigrams rather than a segmenter: jieba would be a new dependency and can
    mis-split product names it has not seen, and the Postgres CJK parsers are
    absent from the pgvector image. Single characters are skipped because they
    occur in nearly every chunk and flatten the idf distribution.
    """

    tokens = [match.group(0).lower() for match in LATIN_TOKEN_PATTERN.finditer(text)]

    characters = CJK_CHAR_PATTERN.findall(text)
    tokens.extend(
        characters[index] + characters[index + 1]
        for index in range(len(characters) - 1)
    )

    return tokens


@dataclass(frozen=True)
class BM25Index:
    term_frequencies: tuple[Counter, ...]
    lengths: tuple[int, ...]
    document_frequencies: Counter
    average_length: float

    @classmethod
    def build(cls, texts: list[str]) -> "BM25Index":
        tokenized = [tokenize(text) for text in texts]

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
        total = len(self)
        frequency = self.document_frequencies.get(term, 0)

        return math.log(1 + (total - frequency + 0.5) / (frequency + 0.5))

    def score(self, query: str) -> list[float]:
        # Deduplicated: term importance comes from the corpus, not from how many
        # times the query repeats it.
        query_terms = list(dict.fromkeys(tokenize(query)))
        idf = {term: self.inverse_document_frequency(term) for term in query_terms}

        scores: list[float] = []

        for counts, length in zip(self.term_frequencies, self.lengths):
            if length == 0:
                scores.append(0.0)
                continue

            length_penalty = BM25_K1 * (
                1 - BM25_B + BM25_B * length / (self.average_length or 1.0)
            )

            total = 0.0
            for term in query_terms:
                frequency = counts.get(term, 0)

                if frequency == 0:
                    continue

                total += (
                    idf[term]
                    * frequency
                    * (BM25_K1 + 1)
                    / (frequency + length_penalty)
                )

            scores.append(total)

        return scores

    def rank(self, query: str) -> list[int]:
        """Document positions best first, dropping anything that scored zero.

        Zero means no query term occurred, so those documents are in arbitrary
        order and would feed noise into a fusion.
        """

        scores = self.score(query)
        ordered = sorted(range(len(scores)), key=lambda index: -scores[index])

        return [index for index in ordered if scores[index] > 0]


def reciprocal_rank_fusion(
    rankings: list[list[int]],
    k: int = RRF_K,
) -> list[int]:
    """Merge ranked id lists into one, best first.

    RRF rather than a weighted score blend: cosine lives in [-1, 1] while BM25
    is unbounded and corpus-dependent, so a blend weight is a hidden parameter
    that invalidates comparisons when the corpus changes. RRF reads only
    positions, at the cost of discarding score margins.
    """

    fused: dict[int, float] = {}

    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            fused[item] = fused.get(item, 0.0) + 1.0 / (k + rank)

    return sorted(fused, key=lambda item: -fused[item])
