"""Which signals an assumption is judged against (week-10.md §2.5).

Judging every assumption against every signal pays for over a thousand model
calls to find a few dozen that point either way, and the cost grows with the
corpus. So each assumption is judged only against candidates, picked by named
rules whose results are recorded. Candidate generation wants recall, not
precision: the judge sorts relevant from irrelevant afterwards, and the one
mistake it cannot recover from is leaving a relevant signal out.

This version has three of retrieval_v1's four channels, the ones that follow
the graph and the company table: node, node_1hop and company. The semantic
channel needs embeddings and comes next (10.10), with the strategy that joins
all four. The cap and its order are here already, since they apply to whatever
channels feed them.
"""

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
    SupplyChainNodeRelation,
    ThesisAssumption,
)
from backend.app.services.entity_resolution import (
    CompanyResolver,
    detect_companies_in_text,
)
from backend.app.services.extraction_run_service import current_extraction_run_ids

NODE = "node"
NODE_ONE_HOP = "node_1hop"
COMPANY = "company"
SEMANTIC = "semantic"

# Past the cap, a candidate found by more channels goes first; between equal
# counts, by its best channel in this order, then by semantic score. Fixed, and
# recorded with each run, so a dropped signal can be traced to the rule.
CHANNEL_RANK = {COMPANY: 0, NODE: 1, NODE_ONE_HOP: 2, SEMANTIC: 3}

CANDIDATE_CAP = 80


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

        Kept in the run's ledger: when it has not changed since an assumption
        was last mapped, nothing new can turn up for it (week-10.md §2.5).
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


def rank_key(candidate: Candidate) -> tuple[int, tuple[int, ...], float, int]:
    """Earlier is kept first. The signal id only makes the order repeatable."""

    ranks = tuple(sorted(CHANNEL_RANK[channel] for channel in candidate.channels))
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
) -> CandidateSet:
    """Merge the channels' hits, rank them and cut at the cap."""

    if cap < 1:
        raise ValueError("The cap must be at least 1.")

    unknown = set(hits) - set(CHANNEL_RANK)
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
        key=rank_key,
    )

    return CandidateSet(
        strategy=strategy,
        params={**params, "cap": cap},
        candidates=ranked[:cap],
        dropped=[candidate.signal_id for candidate in ranked[cap:]],
        channel_counts={channel: len(ids) for channel, ids in hits.items()},
    )
