"""Which signals an assumption is judged against (week-10.md §2.5).

Judging every assumption against every signal pays for over a thousand model
calls to find a few dozen that point either way, and the cost grows with the
corpus. So each assumption is judged only against candidates, picked by named
rules whose results are recorded. Candidate generation wants recall, not
precision: the judge sorts relevant from irrelevant afterwards, and the one
mistake it cannot recover from is leaving a relevant signal out.

retrieval_v1 is built here from four channels: node, node_1hop and company
follow the graph and the company table, and semantic compares the embedding of
the assumption with that of every signal summary. The cap and its order apply
to whatever channels feed them, so other strategies reuse them. retrieval_v2
is retrieval_v1 with semantic moved to the front of that order.
"""

import hashlib
import math
from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.app.models import (
    ExtractedSignal,
    InvestmentThesis,
    SignalEmbedding,
    SupplyChainNodeRelation,
    ThesisAssumption,
)
from backend.app.rag.embeddings import EmbeddingProvider
from backend.app.services.graph.entity_resolution import (
    CompanyResolver,
    detect_companies_in_text,
)
from backend.app.services.signals.extraction_run_service import (
    current_extraction_run_ids,
)

NODE = "node"
NODE_ONE_HOP = "node_1hop"
COMPANY = "company"
SEMANTIC = "semantic"

# Past the cap, a candidate found by more channels goes first; between equal
# counts, by its best channel in this order, then by semantic score. Fixed in
# code: the ledger records only the strategy's name and its params (semantic
# top k, cap), so a change to this order needs a new strategy name to stay
# traceable.
CHANNEL_RANK = {COMPANY: 0, NODE: 1, NODE_ONE_HOP: 2, SEMANTIC: 3}

# retrieval_v2's order (收尾 2). Under CHANNEL_RANK the cap cut every signal
# that only semantic found (10.23), so the channel added nothing to recall.
# It returns at most semantic_top_k signals, so first place costs the rule
# channels at most that many of the cap's slots.
SEMANTIC_FIRST_RANK = {SEMANTIC: 0, COMPANY: 1, NODE: 2, NODE_ONE_HOP: 3}

CANDIDATE_CAP = 80

RETRIEVAL_V1 = "retrieval_v1"
RETRIEVAL_V2 = "retrieval_v2"
SEMANTIC_TOP_K = 30


@dataclass(frozen=True)
class PooledSignal:
    id: int
    node_id: int | None
    company_id: int | None
    summary: str


@dataclass(frozen=True)
class SignalPool:
    """The signals a batch draws candidates from, loaded once per batch."""

    signals: tuple[PooledSignal, ...]

    @property
    def fingerprint(self) -> tuple[int, int, int]:
        """Count, highest id and total summary length.

        Kept in the run's ledger to say which pool the run planned against
        (week-10.md §2.5). It does not see every change: filling in a signal's
        company, as R9's resolve_signal_companies does, changes what the
        company channel finds but none of these three numbers.
        """

        return (
            len(self.signals),
            max((signal.id for signal in self.signals), default=0),
            sum(len(signal.summary) for signal in self.signals),
        )


def load_signal_pool(db: Session) -> SignalPool:
    """The current generation only, as every other read path shows it.

    Signals from a run that a later extraction of the same document replaced are
    not candidates: their judgments would not count anyway (week-10.md §2.1).
    """

    rows = db.execute(
        select(
            ExtractedSignal.id,
            ExtractedSignal.node_id,
            ExtractedSignal.company_id,
            ExtractedSignal.summary,
        )
        .where(ExtractedSignal.extraction_run_id.in_(current_extraction_run_ids()))
        .order_by(ExtractedSignal.id)
    ).all()

    return SignalPool(
        signals=tuple(
            PooledSignal(
                id=row.id,
                node_id=row.node_id,
                company_id=row.company_id,
                summary=row.summary,
            )
            for row in rows
        )
    )


@dataclass(frozen=True)
class Candidate:
    signal_id: int
    channels: frozenset[str]
    semantic_score: float | None = None


@dataclass(frozen=True)
class CandidateSet:
    strategy: str
    params: dict[str, object]
    # In rank order, after the cap.
    candidates: list[Candidate]
    # Cut by the cap, in rank order. Without them, recall lost to retrieval and
    # recall lost to the cap could not be told apart.
    dropped: list[int]
    # Signals each channel found, before the cap. A channel that ran and found
    # nothing is here with 0; one that did not run is absent.
    channel_counts: dict[str, int]


class CandidateStrategy(Protocol):
    """What every way of picking candidates provides, so they can be compared
    on one measure, the agent included (week-10.md §2.5)."""

    name: str

    def generate(
        self,
        *,
        db: Session,
        thesis: InvestmentThesis,
        assumption: ThesisAssumption,
        pool: SignalPool,
    ) -> CandidateSet: ...


def one_hop_node_ids(db: Session, node_id: int) -> set[int]:
    """Nodes one relation away, in either direction.

    The same rule calculate_graph_distance applies to a pair, asked for every
    neighbour at once.
    """

    rows = db.execute(
        select(
            SupplyChainNodeRelation.from_node_id,
            SupplyChainNodeRelation.to_node_id,
        ).where(
            or_(
                SupplyChainNodeRelation.from_node_id == node_id,
                SupplyChainNodeRelation.to_node_id == node_id,
            )
        )
    ).all()

    neighbours = {
        row.to_node_id if row.from_node_id == node_id else row.from_node_id
        for row in rows
    }
    neighbours.discard(node_id)

    return neighbours


def rule_channel_hits(
    *,
    db: Session,
    assumption: ThesisAssumption,
    pool: SignalPool,
    resolver: CompanyResolver,
) -> dict[str, set[int]]:
    """The signal ids each of the node, node_1hop and company channels finds.

    An assumption without a node gets nothing from the first two; one that
    names no company gets nothing from the third. All three are reported
    either way, so an empty channel reads as "ran, found nothing".
    """

    node_id = assumption.related_node_id
    neighbour_ids = one_hop_node_ids(db, node_id) if node_id is not None else set()
    company_ids = {
        company.id
        for company in detect_companies_in_text(resolver, assumption.description)
    }

    return {
        NODE: {
            signal.id
            for signal in pool.signals
            if node_id is not None and signal.node_id == node_id
        },
        NODE_ONE_HOP: {
            signal.id for signal in pool.signals if signal.node_id in neighbour_ids
        },
        COMPANY: {
            signal.id for signal in pool.signals if signal.company_id in company_ids
        },
    }


def rank_key(
    candidate: Candidate,
    channel_rank: Mapping[str, int] = CHANNEL_RANK,
) -> tuple[int, tuple[int, ...], float, int]:
    """Earlier is kept first. The signal id only makes the order repeatable."""

    ranks = tuple(sorted(channel_rank[channel] for channel in candidate.channels))
    score = candidate.semantic_score

    return (
        -len(ranks),
        ranks,
        -score if score is not None else math.inf,
        candidate.signal_id,
    )


def build_candidate_set(
    *,
    strategy: str,
    params: Mapping[str, object],
    hits: Mapping[str, AbstractSet[int]],
    semantic_scores: Mapping[int, float] | None = None,
    cap: int = CANDIDATE_CAP,
    channel_rank: Mapping[str, int] = CHANNEL_RANK,
) -> CandidateSet:
    """Merge the channels' hits, rank them and cut at the cap."""

    if cap < 1:
        raise ValueError("The cap must be at least 1.")

    unknown = set(hits) - set(channel_rank)
    if unknown:
        raise ValueError(f"Not a retrieval channel: {sorted(unknown)}")

    channels_by_signal: dict[int, set[str]] = {}

    for channel, signal_ids in hits.items():
        for signal_id in signal_ids:
            channels_by_signal.setdefault(signal_id, set()).add(channel)

    scores = semantic_scores or {}
    ranked = sorted(
        (
            Candidate(
                signal_id=signal_id,
                channels=frozenset(channels),
                semantic_score=scores.get(signal_id),
            )
            for signal_id, channels in channels_by_signal.items()
        ),
        key=lambda candidate: rank_key(candidate, channel_rank),
    )

    return CandidateSet(
        strategy=strategy,
        params={**params, "cap": cap},
        candidates=ranked[:cap],
        dropped=[candidate.signal_id for candidate in ranked[cap:]],
        channel_counts={channel: len(ids) for channel, ids in hits.items()},
    )


# --- the semantic channel -------------------------------------------------------


def summary_hash(summary: str) -> str:
    return hashlib.sha256(summary.encode("utf-8")).hexdigest()


class SignalEmbeddingCache:
    """Signal summary vectors for one batch, backed by signal_embeddings.

    A batch keeps here every vector it used, for every assumption it maps. The
    key holds a hash of the summary as well as the id, so a summary that
    changed is embedded again instead of being scored with its old vector.

    With a session, a summary the batch has not seen yet is first looked up in
    signal_embeddings. Only one with no stored vector for this model, or whose
    summary changed since, goes to the provider, and the new vectors are added
    to the session for the caller to commit. Opening run 1 spent 505 s
    embedding 1,052 summaries (week-10.md §2.5); once they are stored, only new
    or edited summaries are sent. Without a session the vectors live in memory
    for one batch only.

    One cache serves one provider, since vectors from two models do not
    compare; stored rows are filed per model for the same reason.
    """

    def __init__(
        self,
        provider: EmbeddingProvider,
        db: Session | None = None,
    ) -> None:
        self.provider = provider
        self.db = db
        # The name stored rows are filed under: the provider's model
        # (voyage-4-lite), or the class name of one without a model, such as
        # a test double.
        self.model = getattr(provider, "model", None) or type(provider).__name__
        # Summaries sent to the provider so far: what the cache saved shows
        # here, and so does the embedding cost of a run.
        self.texts_embedded = 0
        self._vectors: dict[tuple[int, str], list[float]] = {}

    def vectors_for(self, signals: tuple[PooledSignal, ...]) -> list[list[float]]:
        """One vector per signal, in the order given. Only misses are sent."""

        keys = [(signal.id, summary_hash(signal.summary)) for signal in signals]
        misses = {
            key: signal.summary
            for key, signal in zip(keys, signals, strict=True)
            if key not in self._vectors
        }
        stored = self._stored_rows(misses) if misses else {}

        # A stored vector counts only if it was made from this summary.
        for key in list(misses):
            signal_id, digest = key
            row = stored.get(signal_id)
            if row is not None and row.summary_sha256 == digest:
                self._vectors[key] = list(row.embedding)
                del misses[key]

        if misses:
            vectors = self.provider.embed_texts(
                list(misses.values()), input_type="document"
            )
            # A short reply would pair later summaries with the wrong vectors.
            if len(vectors) != len(misses):
                raise RuntimeError(
                    f"Asked for {len(misses)} embeddings and got {len(vectors)}."
                )
            fresh = dict(zip(misses, vectors, strict=True))
            self._vectors.update(fresh)
            self.texts_embedded += len(misses)
            self._store(fresh, stored)

        return [self._vectors[key] for key in keys]

    def _stored_rows(
        self, misses: Mapping[tuple[int, str], str]
    ) -> dict[int, SignalEmbedding]:
        """This model's stored rows for these signals, whatever summary made
        them: a row from an older summary is overwritten, not added to."""

        if self.db is None:
            return {}

        rows = self.db.scalars(
            select(SignalEmbedding).where(
                SignalEmbedding.model == self.model,
                SignalEmbedding.signal_id.in_([signal_id for signal_id, _ in misses]),
            )
        )

        return {row.signal_id: row for row in rows}

    def _store(
        self,
        fresh: Mapping[tuple[int, str], list[float]],
        stored: Mapping[int, SignalEmbedding],
    ) -> None:
        if self.db is None:
            return

        for (signal_id, digest), vector in fresh.items():
            row = stored.get(signal_id)
            if row is None:
                self.db.add(
                    SignalEmbedding(
                        signal_id=signal_id,
                        model=self.model,
                        summary_sha256=digest,
                        embedding=vector,
                    )
                )
            else:
                row.summary_sha256 = digest
                row.embedding = vector

        # Flushed now, so a problem with a row shows here rather than at the
        # caller's commit.
        self.db.flush()


def cosine_similarity(first: list[float], second: list[float]) -> float:
    """Between -1 and 1; 0.0 when either vector is all zeros."""

    if len(first) != len(second):
        raise ValueError(
            f"Vectors of different lengths ({len(first)} and {len(second)}) "
            "come from different models and do not compare."
        )

    dot = sum(a * b for a, b in zip(first, second, strict=True))
    norms = math.sqrt(sum(a * a for a in first)) * math.sqrt(sum(b * b for b in second))

    return dot / norms if norms else 0.0


def semantic_scores(
    *,
    cache: SignalEmbeddingCache,
    query: str,
    pool: SignalPool,
) -> dict[int, float]:
    """How close each pooled signal's summary is to the query.

    Every signal is scored, not only the top k: past the cap, the score also
    orders candidates that other channels found (CHANNEL_RANK's note).
    """

    if not pool.signals:
        return {}

    query_vector = cache.provider.embed_text(query, input_type="query")
    vectors = cache.vectors_for(pool.signals)

    return {
        signal.id: cosine_similarity(query_vector, vector)
        for signal, vector in zip(pool.signals, vectors, strict=True)
    }


def top_k_signal_ids(scores: Mapping[int, float], k: int) -> set[int]:
    """The k highest scores. The lower id wins a tie, so the cut repeats."""

    if k < 1:
        raise ValueError("semantic_top_k must be at least 1.")

    ranked = sorted(scores, key=lambda signal_id: (-scores[signal_id], signal_id))

    return set(ranked[:k])


# --- retrieval_v1 ---------------------------------------------------------------


class RetrievalV1Strategy:
    """node ∪ node_1hop ∪ company ∪ semantic top-k, capped (week-10.md §2.5).

    Built once per batch: the company resolver and the embedding cache are
    loaded once and shared by every assumption the batch maps.
    """

    name = RETRIEVAL_V1
    channel_rank: Mapping[str, int] = CHANNEL_RANK

    def __init__(
        self,
        *,
        resolver: CompanyResolver,
        embeddings: SignalEmbeddingCache,
        semantic_top_k: int = SEMANTIC_TOP_K,
        cap: int = CANDIDATE_CAP,
    ) -> None:
        # Checked here as well as where they are used, so a bad setting fails
        # before the batch starts rather than at its first assumption.
        if semantic_top_k < 1:
            raise ValueError("semantic_top_k must be at least 1.")
        if cap < 1:
            raise ValueError("The cap must be at least 1.")

        self.resolver = resolver
        self.embeddings = embeddings
        self.semantic_top_k = semantic_top_k
        self.cap = cap

    def generate(
        self,
        *,
        db: Session,
        thesis: InvestmentThesis,
        assumption: ThesisAssumption,
        pool: SignalPool,
    ) -> CandidateSet:
        # thesis is part of the interface; retrieval_v1 reads only the
        # assumption, while an agent strategy may also read the narrative.
        hits = rule_channel_hits(
            db=db,
            assumption=assumption,
            pool=pool,
            resolver=self.resolver,
        )
        scores = semantic_scores(
            cache=self.embeddings,
            query=assumption.description,
            pool=pool,
        )
        hits[SEMANTIC] = top_k_signal_ids(scores, self.semantic_top_k)

        return build_candidate_set(
            strategy=self.name,
            params={"semantic_top_k": self.semantic_top_k},
            hits=hits,
            semantic_scores=scores,
            cap=self.cap,
            channel_rank=self.channel_rank,
        )


class RetrievalV2Strategy(RetrievalV1Strategy):
    """retrieval_v1 with semantic first in the cap's order (SEMANTIC_FIRST_RANK).

    The channels, semantic top k and cap are v1's. It has a name of its own so
    the ledgers and reports that say retrieval_v1, run 1's and 10.23's among
    them, keep meaning the order they were made with.
    """

    name = RETRIEVAL_V2
    channel_rank = SEMANTIC_FIRST_RANK
