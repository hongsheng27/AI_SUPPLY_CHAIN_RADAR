"""Lexical retrieval (BM25) and rank fusion (RRF).

Dense embeddings capture topic, not spelling: a query naming `1-gamma` or
`EMIB-T` retrieves chunks about the right subject that never contain the token.

How the corpus text is turned into terms is a choice with three candidates here,
because the obvious one fails on a specific and measurable input. See TOKENIZERS.
"""

import math
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

# Identifiers such as 1-gamma, EMIB-T and GB300 must stay in one piece, so they
# are lifted out before any CJK handling touches the text.
LATIN_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-.]*")
CJK_CHAR_PATTERN = re.compile(r"[㐀-鿿]")
CJK_RUN_PATTERN = re.compile(r"[㐀-鿿]+")

STOPWORD_PATH = Path(__file__).parent / "data" / "stopwords_zh_tw.txt"

BM25_K1 = 1.5
BM25_B = 0.75
RRF_K = 60

TOKENIZERS = ("bigram", "bigram_filtered", "jieba", "jieba_recovered")
DEFAULT_TOKENIZER = "bigram"
"""The ways this module can turn text into terms.

bigram
    Overlapping CJK character bigrams. No dependency, and it never splits a
    company name because it never decides where words end. Its failure is that
    it also emits bigrams straddling a word boundary -- 台達電這兩家 yields 電這
    -- and those are terms the corpus can match on by coincidence.

bigram_filtered
    The same, minus terms in the generated stopword list. Present as the control
    for whether segmentation is worth a dependency: it removes the function
    words without adding one.

jieba
    Word segmentation, then the same stopword filter, discarding whatever the
    segmenter left as a single character. Removes the straddling terms that no
    filter can catch, at the cost of a runtime dependency.

jieba_recovered
    The same, except a term the segmenter failed on is recovered rather than
    dropped. jieba's dictionary is simplified Chinese, so on traditional text it
    strands characters it does not recognise: 先進製程 comes back as 先/進/製/程
    and 矽光子 as 矽/光子. Discarding single characters then deletes the domain
    term outright -- the corpus can hold 先進製程 and contribute no term for it.

    Two characters or more in a row means the segmenter recognised nothing there,
    so bigrams stand in; one stranded character is kept as itself. Neither needs
    a rule about which characters matter, and ubiquitous ones cost nothing
    because idf already discounts a term appearing in every chunk to about 0.003.

Why any of this matters: a query written the way people speak is mostly function
words, and in a corpus of formal reports those are rare enough that idf treats
them as informative. Such a query scores highest on whichever chunk also happens
to be conversational, regardless of what it is about.
"""


@lru_cache(maxsize=1)
def load_stopwords() -> frozenset[str]:
    """Terms carrying no retrieval signal, read from the generated list.

    Generated rather than written here so that no word in it can have been
    chosen after seeing which queries retrieved the wrong document; see
    backend/scripts/build_stopwords.py.
    """

    lines = STOPWORD_PATH.read_text(encoding="utf-8").splitlines()

    return frozenset(
        line.strip()
        for line in lines
        if line.strip() and not line.startswith("#")
    )


@lru_cache(maxsize=1)
def _segmenter():
    """Load jieba on first use.

    Imported here rather than at module scope because its dictionary costs about
    80MB of resident memory, which the two bigram tokenizers should not pay for.
    """

    import jieba

    jieba.setLogLevel(60)

    return jieba


def register_domain_words(words: Iterable[str]) -> int:
    """Teach the segmenter names it would otherwise split.

    Callers pass curated names -- the company table, not model output -- because
    a segmentation dictionary built from what the model produced would let an
    extraction error decide what is findable.

    Only affects the jieba tokenizer; the bigram ones need no dictionary.
    """

    jieba = _segmenter()
    registered = 0

    for word in words:
        if word and CJK_CHAR_PATTERN.search(word):
            # A frequency this high outranks any competing segmentation.
            jieba.add_word(word, freq=100_000)
            registered += 1

    return registered


def _bigrams(text: str) -> list[str]:
    characters = CJK_CHAR_PATTERN.findall(text)

    return [
        characters[index] + characters[index + 1]
        for index in range(len(characters) - 1)
    ]


def _recover(characters: list[str]) -> list[str]:
    """Stand in for a term the segmenter did not recognise."""

    if len(characters) < 2:
        return list(characters)

    stranded = "".join(characters)

    return [stranded[index : index + 2] for index in range(len(stranded) - 1)]


def _segmented(text: str, recover: bool) -> list[str]:
    jieba = _segmenter()
    tokens: list[str] = []

    # Per CJK run, so a segment can never span punctuation.
    for run in CJK_RUN_PATTERN.findall(text):
        stranded: list[str] = []

        for word in jieba.cut(run):
            if len(word) == 1:
                stranded.append(word)
                continue

            if recover:
                tokens.extend(_recover(stranded))
            stranded = []
            tokens.append(word)

        if recover:
            tokens.extend(_recover(stranded))

    return tokens


def tokenize(text: str, mode: str = DEFAULT_TOKENIZER) -> list[str]:
    """Latin and numeric runs verbatim; CJK per the chosen tokenizer."""

    if mode not in TOKENIZERS:
        raise ValueError(f"Unknown tokenizer {mode!r}; expected one of {TOKENIZERS}.")

    tokens = [match.group(0).lower() for match in LATIN_TOKEN_PATTERN.finditer(text)]

    if mode.startswith("jieba"):
        tokens.extend(_segmented(text, recover=mode == "jieba_recovered"))
    else:
        tokens.extend(_bigrams(text))

    if mode == "bigram":
        return tokens

    stopwords = load_stopwords()

    return [token for token in tokens if token not in stopwords]


@dataclass(frozen=True)
class BM25Index:
    term_frequencies: tuple[Counter, ...]
    lengths: tuple[int, ...]
    document_frequencies: Counter
    average_length: float
    # Carried on the index so a query cannot be tokenized one way against a
    # corpus tokenized another, which would silently score every term at zero.
    mode: str = DEFAULT_TOKENIZER

    @classmethod
    def build(cls, texts: list[str], mode: str = DEFAULT_TOKENIZER) -> "BM25Index":
        tokenized = [tokenize(text, mode) for text in texts]

        document_frequencies: Counter = Counter()
        for tokens in tokenized:
            document_frequencies.update(set(tokens))

        lengths = tuple(len(tokens) for tokens in tokenized)

        return cls(
            term_frequencies=tuple(Counter(tokens) for tokens in tokenized),
            lengths=lengths,
            document_frequencies=document_frequencies,
            average_length=sum(lengths) / len(lengths) if lengths else 0.0,
            mode=mode,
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
        query_terms = list(dict.fromkeys(tokenize(query, self.mode)))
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

    Two lists of twenty produce few distinct values of 1/(k+rank), so ties are
    common -- a few hundred pairs per evaluation split. Breaking them by item
    rather than by which ranking was passed first costs nothing and stops the
    argument order from moving a measured number: passing the lexical ranking
    first rather than second moved one configuration by 1.5 points.
    """

    votes: dict[int, list[float]] = {}

    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            votes.setdefault(item, []).append(1.0 / (k + rank))

    # fsum rounds once, at the end. Adding three or more votes one by one rounds
    # differently in each order, and that would break a tie instead of the item.
    fused = {item: math.fsum(item_votes) for item, item_votes in votes.items()}

    return sorted(fused, key=lambda item: (-fused[item], item))
