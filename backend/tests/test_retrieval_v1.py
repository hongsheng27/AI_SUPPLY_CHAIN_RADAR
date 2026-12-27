"""Candidate generation, part two: the semantic channel, the embedding cache and
the retrieval_v1 strategy that joins all four channels (week-10.md §2.5).

Nothing here calls an embedding service. KeywordEmbeddings gives vectors whose
closeness can be read off the text, so the tests can say which signal should
win; MockEmbeddingProvider is the project's own stand-in, used once to show the
strategy runs on the real interface.
"""

from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.core.database import Base
from backend.app.models import InvestmentThesis, ThesisAssumption
from backend.app.rag.embeddings import (
    EmbeddingInputType,
    EmbeddingProvider,
    MockEmbeddingProvider,
)
from backend.app.services.graph.entity_resolution import CompanyResolver
from backend.app.services.theses.candidate_generation import (
    CANDIDATE_CAP,
    COMPANY,
    NODE,
    NODE_ONE_HOP,
    RETRIEVAL_V1,
    SEMANTIC,
    SEMANTIC_TOP_K,
    PooledSignal,
    RetrievalV1Strategy,
    SignalEmbeddingCache,
    SignalPool,
    cosine_similarity,
    load_signal_pool,
    semantic_scores,
    top_k_signal_ids,
)
from backend.tests.test_candidate_generation import (
    TABLES,
    add_company,
    add_document,
    add_node,
    add_run,
    add_signal,
    relate,
)

VOCABULARY = ("hbm", "power", "pcb")


class KeywordEmbeddings(EmbeddingProvider):
    """One dimension per vocabulary word, holding how often the text uses it.

    Texts that share words point the same way, so "HBM HBM" is closer to an HBM
    question than "HBM power" is. Every call is recorded with its input type.
    """

    def __init__(self) -> None:
        self.calls: list[tuple[EmbeddingInputType | None, list[str]]] = []

    def embed_text(
        self,
        text: str,
        *,
        input_type: EmbeddingInputType | None = None,
    ) -> list[float]:
        return self.embed_texts([text], input_type=input_type)[0]

    def embed_texts(
        self,
        texts: list[str],
        *,
        input_type: EmbeddingInputType | None = None,
    ) -> list[list[float]]:
        self.calls.append((input_type, list(texts)))
        return [
            [float(text.casefold().count(word)) for word in VOCABULARY]
            for text in texts
        ]


class ShortReply(KeywordEmbeddings):
    """Answers one text fewer than it was asked for."""

    def embed_texts(
        self,
        texts: list[str],
        *,
        input_type: EmbeddingInputType | None = None,
    ) -> list[list[float]]:
        return super().embed_texts(texts, input_type=input_type)[:-1]


@pytest.fixture
def db() -> Generator[Session, None, None]:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(bind=engine, tables=TABLES)

    with Session(engine) as session:
        yield session

    engine.dispose()


def pool_of(*summaries: str) -> SignalPool:
    return SignalPool(
        signals=tuple(
            PooledSignal(id=index, node_id=None, company_id=None, summary=summary)
            for index, summary in enumerate(summaries, start=1)
        )
    )


def documents_sent(provider: KeywordEmbeddings) -> list[str]:
    return [
        text
        for input_type, texts in provider.calls
        if input_type == "document"
        for text in texts
    ]


# --- similarity and the top k ---------------------------------------------------


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ([1.0, 2.0], [2.0, 4.0], 1.0),
        ([1.0, 0.0], [0.0, 3.0], 0.0),
        ([1.0, 1.0], [-1.0, -1.0], -1.0),
        ([0.0, 0.0], [1.0, 1.0], 0.0),
    ],
)
def test_cosine_similarity_measures_direction_not_length(
    first: list[float], second: list[float], expected: float
) -> None:
    assert cosine_similarity(first, second) == pytest.approx(expected)


def test_vectors_of_different_lengths_are_refused() -> None:
    with pytest.raises(ValueError, match="different lengths"):
        cosine_similarity([1.0, 0.0], [1.0, 0.0, 0.0])


def test_the_top_k_takes_the_highest_scores_and_breaks_ties_by_id() -> None:
    scores = {5: 0.9, 3: 0.4, 4: 0.4, 1: 0.1, 2: 0.95}

    assert top_k_signal_ids(scores, 2) == {2, 5}
    assert top_k_signal_ids(scores, 3) == {2, 5, 3}
    assert top_k_signal_ids(scores, 10) == {1, 2, 3, 4, 5}
    assert top_k_signal_ids({}, 3) == set()


def test_a_top_k_below_one_is_refused() -> None:
    with pytest.raises(ValueError, match="semantic_top_k"):
        top_k_signal_ids({1: 0.5}, 0)


# --- the embedding cache --------------------------------------------------------


def test_each_summary_is_embedded_once_as_a_document() -> None:
    provider = KeywordEmbeddings()
    cache = SignalEmbeddingCache(provider)
    pool = pool_of("HBM", "power", "PCB")

    first = cache.vectors_for(pool.signals)
    second = cache.vectors_for(pool.signals)

    assert first == second == [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    assert provider.calls == [("document", ["HBM", "power", "PCB"])]
    assert cache.texts_embedded == 3


def test_only_new_or_changed_summaries_are_sent() -> None:
    provider = KeywordEmbeddings()
    cache = SignalEmbeddingCache(provider)
    cache.vectors_for(pool_of("HBM", "power").signals)

    grown = SignalPool(
        signals=(
            PooledSignal(id=1, node_id=None, company_id=None, summary="HBM"),
            PooledSignal(id=2, node_id=None, company_id=None, summary="PCB now"),
            PooledSignal(id=3, node_id=None, company_id=None, summary="power"),
        )
    )
    vectors = cache.vectors_for(grown.signals)

    assert documents_sent(provider) == ["HBM", "power", "PCB now", "power"]
    assert vectors == [[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]]
    assert cache.texts_embedded == 4


def test_a_short_reply_from_the_provider_is_an_error() -> None:
    cache = SignalEmbeddingCache(ShortReply())

    with pytest.raises(RuntimeError, match="Asked for 2 embeddings and got 1"):
        cache.vectors_for(pool_of("HBM", "power").signals)

    assert cache.texts_embedded == 0


# --- semantic scores ------------------------------------------------------------


def test_every_signal_is_scored_against_the_query() -> None:
    provider = KeywordEmbeddings()
    scores = semantic_scores(
        cache=SignalEmbeddingCache(provider),
        query="HBM supply",
        pool=pool_of("HBM HBM", "HBM power", "power", "no keyword"),
    )

    assert scores == pytest.approx({1: 1.0, 2: 2**-0.5, 3: 0.0, 4: 0.0})
    assert provider.calls[0] == ("query", ["HBM supply"])


def test_an_empty_pool_embeds_nothing() -> None:
    provider = KeywordEmbeddings()

    scores = semantic_scores(
        cache=SignalEmbeddingCache(provider),
        query="HBM supply",
        pool=SignalPool(signals=()),
    )

    assert scores == {}
    assert provider.calls == []


# --- retrieval_v1 ---------------------------------------------------------------


def make_strategy(
    db: Session,
    provider: EmbeddingProvider,
    **settings: int,
) -> RetrievalV1Strategy:
    return RetrievalV1Strategy(
        resolver=CompanyResolver(db),
        embeddings=SignalEmbeddingCache(provider),
        **settings,
    )


def test_retrieval_v1_joins_the_four_channels(db: Session) -> None:
    hbm = add_node(db, "HBM")
    dram = add_node(db, "DRAM")
    power = add_node(db, "Power")
    relate(db, hbm, dram)
    micron = add_company(db, "Micron")

    document = add_document(db)
    run = add_run(db, document_id=document)
    on_node = add_signal(db, run_id=run, node_id=hbm, summary="HBM orders")
    one_hop = add_signal(db, run_id=run, node_id=dram, summary="DRAM prices")
    by_company = add_signal(
        db, run_id=run, node_id=power, company_id=micron.id, summary="power"
    )
    by_meaning = add_signal(db, run_id=run, node_id=power, summary="HBM HBM")
    add_signal(db, run_id=run, node_id=power, summary="PCB lead times")

    assumption = ThesisAssumption(
        description="Micron cannot ship enough HBM.", related_node_id=hbm
    )
    result = make_strategy(db, KeywordEmbeddings(), semantic_top_k=2).generate(
        db=db,
        thesis=InvestmentThesis(title="t"),
        assumption=assumption,
        pool=load_signal_pool(db),
    )

    channels = {
        candidate.signal_id: candidate.channels for candidate in result.candidates
    }
    assert channels == {
        on_node: {NODE, SEMANTIC},
        by_meaning: {SEMANTIC},
        one_hop: {NODE_ONE_HOP},
        by_company: {COMPANY},
    }
    assert [candidate.signal_id for candidate in result.candidates] == [
        on_node,
        by_company,
        one_hop,
        by_meaning,
    ]
    assert result.strategy == RETRIEVAL_V1
    assert result.params == {"semantic_top_k": 2, "cap": CANDIDATE_CAP}
    assert result.channel_counts == {NODE: 1, NODE_ONE_HOP: 1, COMPANY: 1, SEMANTIC: 2}
    assert result.dropped == []
    assert all(candidate.semantic_score is not None for candidate in result.candidates)


def test_the_cap_cuts_within_a_channel_by_semantic_score(db: Session) -> None:
    hbm = add_node(db, "HBM")
    document = add_document(db)
    run = add_run(db, document_id=document)
    far = add_signal(db, run_id=run, node_id=hbm, summary="power")
    near = add_signal(db, run_id=run, node_id=hbm, summary="HBM")
    middle = add_signal(db, run_id=run, node_id=hbm, summary="HBM power")

    result = make_strategy(db, KeywordEmbeddings(), semantic_top_k=1, cap=2).generate(
        db=db,
        thesis=InvestmentThesis(title="t"),
        assumption=ThesisAssumption(
            description="HBM stays scarce.", related_node_id=hbm
        ),
        pool=load_signal_pool(db),
    )

    assert [candidate.signal_id for candidate in result.candidates] == [near, middle]
    assert result.dropped == [far]
    assert result.channel_counts[NODE] == 3


def test_one_strategy_embeds_the_pool_once_for_every_assumption(db: Session) -> None:
    document = add_document(db)
    run = add_run(db, document_id=document)
    for summary in ("HBM", "power", "PCB"):
        add_signal(db, run_id=run, summary=summary)

    provider = KeywordEmbeddings()
    strategy = make_strategy(db, provider)
    pool = load_signal_pool(db)
    thesis = InvestmentThesis(title="t")

    for description in ("HBM stays scarce.", "Power limits data centres."):
        strategy.generate(
            db=db,
            thesis=thesis,
            assumption=ThesisAssumption(description=description),
            pool=pool,
        )

    assert strategy.embeddings.texts_embedded == 3
    assert [input_type for input_type, _texts in provider.calls] == [
        "query",
        "document",
        "query",
    ]


def test_retrieval_v1_runs_on_the_mock_provider(db: Session) -> None:
    document = add_document(db)
    run = add_run(db, document_id=document)
    for index in range(40):
        add_signal(db, run_id=run, summary=f"signal {index}")

    def generate() -> list[tuple[int, float | None]]:
        result = make_strategy(db, MockEmbeddingProvider(dimensions=16)).generate(
            db=db,
            thesis=InvestmentThesis(title="t"),
            assumption=ThesisAssumption(description="HBM stays scarce."),
            pool=load_signal_pool(db),
        )
        assert result.channel_counts[SEMANTIC] == SEMANTIC_TOP_K
        return [
            (candidate.signal_id, candidate.semantic_score)
            for candidate in result.candidates
        ]

    first = generate()

    assert len(first) == SEMANTIC_TOP_K
    assert all(-1.0 <= (score or 0.0) <= 1.0 for _id, score in first)
    assert generate() == first


@pytest.mark.parametrize(
    ("settings", "message"),
    [
        ({"semantic_top_k": 0}, "semantic_top_k"),
        ({"cap": 0}, "cap"),
    ],
)
def test_bad_settings_fail_when_the_strategy_is_built(
    db: Session, settings: dict[str, int], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        make_strategy(db, KeywordEmbeddings(), **settings)
