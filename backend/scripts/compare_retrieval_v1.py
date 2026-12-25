"""Compare retrieval_v1's candidates with the oracle (week-10.md §2.10, 10.23).

The oracle (10.22) holds the judge's verdict on every pair of the three
evaluation assumptions. D is the pairs it calls support or weaken. This script
works out what retrieval_v1 would hand the judge for the same assumptions and
reports, in raw counts:

- recall: how much of D the candidates hold, by direction;
- truncation loss: pairs of D a channel found but the cap cut;
- the ceiling: when D is larger than the cap, even a perfect order cannot
  hold all of it, so recall is read against min(|D|, cap) as well;
- each channel's share: what it finds of D, what only it finds, and how many
  pairs of D the candidates still hold when it is left out.

It calls no judge, and writes to the database only the summary vectors it had
to make (signal_embeddings), so a later run reads them instead. The candidates
are built with the functions RetrievalV1Strategy.generate uses (a test keeps
the two equal), because generate does not return each channel's hits, and
leaving a channel out needs them. Left out, a channel stops adding signals,
but the semantic score still orders what the others found: the ranking rule
is part of retrieval_v1, not of one channel.

--strategy retrieval_v2 ranks the same hits in retrieval_v2's order (收尾 2).
Its report goes to a file named after it, so retrieval_v1's stays as it was.

The semantic channel needs every signal summary embedded once (about 8
minutes on Voyage's free tier), so without --execute the script only checks
the snapshot and prints the size of D.

    python -m backend.scripts.compare_retrieval_v1             # check only
    python -m backend.scripts.compare_retrieval_v1 --execute
    python -m backend.scripts.compare_retrieval_v1 --strategy retrieval_v2 --execute
"""

import argparse
import json
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.app.core.database import SessionLocal
from backend.app.models import ThesisAssumption
from backend.app.rag.embeddings import EmbeddingProvider, build_embedding_provider
from backend.app.services.graph.entity_resolution import CompanyResolver
from backend.app.services.theses.candidate_generation import (
    CANDIDATE_CAP,
    CHANNEL_RANK,
    RETRIEVAL_V1,
    SEMANTIC,
    SEMANTIC_TOP_K,
    CandidateSet,
    RetrievalV1Strategy,
    RetrievalV2Strategy,
    SignalEmbeddingCache,
    SignalPool,
    build_candidate_set,
    load_signal_pool,
    rule_channel_hits,
    semantic_scores,
    top_k_signal_ids,
)
from backend.app.services.theses.evidence_mapping_service import repo_path
from backend.scripts.build_oracle import (
    EVAL_DIR,
    OracleRefusedError,
    OracleSettings,
    read_snapshot,
    utc_now,
)

DIRECTIONS = ("support", "weaken")

# The fixed strategies this script can rebuild, by name: each one's cap order.
STRATEGIES: dict[str, Mapping[str, int]] = {
    strategy.name: strategy.channel_rank
    for strategy in (RetrievalV1Strategy, RetrievalV2Strategy)
}


class ComparisonRefusedError(Exception):
    """The comparison cannot be made as asked; nothing was called."""


@dataclass(frozen=True)
class Oracle:
    path: Path
    settings: OracleSettings
    # Assumption id -> signal id -> its judgment, support or weaken only.
    directed: dict[int, dict[int, dict[str, Any]]]


def find_oracle(directory: Path) -> Path:
    found = sorted(directory.glob("oracle-*.jsonl"))
    if len(found) != 1:
        names = ", ".join(path.name for path in found) or "none"
        raise ComparisonRefusedError(
            f"Expected one oracle snapshot in {repo_path(directory)}, found "
            f"{names}; name one with --oracle."
        )
    return found[0]


def load_oracle(path: Path) -> Oracle:
    """A finished oracle only: a pair it has not judged would count as a pair
    no strategy needed to find."""

    try:
        snapshot = read_snapshot(path)
    except OracleRefusedError as error:
        raise ComparisonRefusedError(str(error)) from None

    if snapshot.header is None:
        raise ComparisonRefusedError(f"{repo_path(path)} has no header.")

    settings = OracleSettings.from_json(snapshot.header["settings"])
    expected = snapshot.header["pairs"]
    if len(snapshot.judgments) != expected:
        raise ComparisonRefusedError(
            f"{repo_path(path)} has {len(snapshot.judgments)} of {expected} pairs "
            "judged; finish it with build_oracle --execute first."
        )

    directed: dict[int, dict[int, dict[str, Any]]] = {
        assumption_id: {} for assumption_id in settings.assumption_ids
    }
    for (assumption_id, signal_id), record in snapshot.judgments.items():
        if record["impact"] in DIRECTIONS:
            directed[assumption_id][signal_id] = record

    return Oracle(path=path, settings=settings, directed=directed)


@dataclass(frozen=True)
class ChannelHits:
    """What each channel found for one assumption, before merging and the cap,
    and every signal's semantic score."""

    hits: dict[str, set[int]]
    scores: dict[int, float]


def find_channel_hits(
    *,
    db: Session,
    assumption: ThesisAssumption,
    pool: SignalPool,
    resolver: CompanyResolver,
    embeddings: SignalEmbeddingCache,
    semantic_top_k: int = SEMANTIC_TOP_K,
) -> ChannelHits:
    """The first half of RetrievalV1Strategy.generate."""

    hits = rule_channel_hits(db=db, assumption=assumption, pool=pool, resolver=resolver)
    scores = semantic_scores(cache=embeddings, query=assumption.description, pool=pool)
    hits[SEMANTIC] = top_k_signal_ids(scores, semantic_top_k)

    return ChannelHits(hits=hits, scores=scores)


def candidates_from(
    found: ChannelHits,
    *,
    strategy: str = RETRIEVAL_V1,
    without: str | None = None,
    semantic_top_k: int = SEMANTIC_TOP_K,
    cap: int = CANDIDATE_CAP,
) -> CandidateSet:
    """The second half of generate, optionally with one channel left out."""

    return build_candidate_set(
        strategy=strategy,
        params={"semantic_top_k": semantic_top_k},
        hits={
            channel: ids for channel, ids in found.hits.items() if channel != without
        },
        semantic_scores=found.scores,
        cap=cap,
        channel_rank=STRATEGIES[strategy],
    )


def kept_ids(candidate_set: CandidateSet) -> set[int]:
    return {candidate.signal_id for candidate in candidate_set.candidates}


def compare_assumption(
    directed: Mapping[int, Mapping[str, Any]],
    found: ChannelHits,
    *,
    strategy: str = RETRIEVAL_V1,
    semantic_top_k: int = SEMANTIC_TOP_K,
    cap: int = CANDIDATE_CAP,
) -> dict[str, Any]:
    """Raw counts for one assumption; ids only, no text."""

    d = set(directed)
    weaken = {signal_id for signal_id in d if directed[signal_id]["impact"] == "weaken"}
    support = d - weaken

    full = candidates_from(
        found, strategy=strategy, semantic_top_k=semantic_top_k, cap=cap
    )
    kept = kept_ids(full)
    found_any = kept | set(full.dropped)

    channels: dict[str, dict[str, int]] = {}
    for channel in sorted(found.hits, key=CHANNEL_RANK.__getitem__):
        others = set().union(
            *(ids for name, ids in found.hits.items() if name != channel)
        )
        without = kept_ids(
            candidates_from(
                found,
                strategy=strategy,
                without=channel,
                semantic_top_k=semantic_top_k,
                cap=cap,
            )
        )
        channels[channel] = {
            "found": len(found.hits[channel]),
            "found_in_d": len(found.hits[channel] & d),
            "only_this_channel_in_d": len((found.hits[channel] - others) & d),
            "held_without_it": len(without & d),
        }

    return {
        "d": len(d),
        "d_support": len(support),
        "d_weaken": len(weaken),
        "candidates": len(kept),
        "found_before_cap": len(found_any),
        "held": len(kept & d),
        "held_support": len(kept & support),
        "held_weaken": len(kept & weaken),
        "ceiling": min(len(d), cap),
        "held_before_cap": len(found_any & d),
        "truncation_loss": len((found_any - kept) & d),
        "found_by_no_channel": len(d - found_any),
        "channels": channels,
        "missed": [
            {
                "signal_id": signal_id,
                "impact": directed[signal_id]["impact"],
                "impact_weight": directed[signal_id]["impact_weight"],
                "cut_by_cap": signal_id in found_any,
            }
            for signal_id in sorted(d - kept)
        ],
        "candidate_ids": [candidate.signal_id for candidate in full.candidates],
        "candidate_channels": {
            str(candidate.signal_id): sorted(candidate.channels)
            for candidate in full.candidates
        },
        "dropped": full.dropped,
    }


def share(part: int, whole: int) -> str:
    return f"{part}/{whole}" + (f" ({part / whole:.0%})" if whole else "")


def report_lines(results: Mapping[int, Mapping[str, Any]]) -> list[str]:
    lines = []
    for assumption_id, result in results.items():
        lines += [
            "",
            (
                f"Assumption {assumption_id}: D {result['d']} "
                f"(support {result['d_support']}, weaken {result['d_weaken']}); "
                f"{result['candidates']} candidates of "
                f"{result['found_before_cap']} found"
            ),
            (
                f"  held {share(result['held'], result['d'])}; support "
                f"{share(result['held_support'], result['d_support'])}; weaken "
                f"{share(result['held_weaken'], result['d_weaken'])}"
            ),
            (
                f"  ceiling {result['ceiling']}; before the cap "
                f"{share(result['held_before_cap'], result['d'])}; truncation loss "
                f"{result['truncation_loss']}; found by no channel "
                f"{result['found_by_no_channel']}"
            ),
            "  channel     found  in D  only it  held without it",
        ]
        for channel, counts in result["channels"].items():
            lines.append(
                f"  {channel:<10} {counts['found']:>6} {counts['found_in_d']:>5} "
                f"{counts['only_this_channel_in_d']:>8} "
                f"{counts['held_without_it']:>16}"
            )
    return lines


def run_comparison(
    *,
    db: Session,
    embedding_factory: Callable[[], EmbeddingProvider],
    oracle_path: Path,
    out: Path,
    execute: bool,
    strategy: str = RETRIEVAL_V1,
    semantic_top_k: int = SEMANTIC_TOP_K,
    cap: int = CANDIDATE_CAP,
    progress: Callable[[str], None] = print,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Any] | None:
    """Check the snapshot against the database, then compare when execute is
    set. Returns the report, or None for a check without calls."""

    if strategy not in STRATEGIES:
        raise ComparisonRefusedError(
            f"Not a fixed strategy: {strategy!r}; one of {sorted(STRATEGIES)}."
        )

    oracle = load_oracle(oracle_path)
    settings = oracle.settings

    database = db.get_bind().url.database
    if database != settings.database:
        raise ComparisonRefusedError(
            f"The oracle was judged on {settings.database!r}; this is {database!r}."
        )

    pool = load_signal_pool(db)
    if pool.fingerprint != settings.signal_pool_fingerprint:
        raise ComparisonRefusedError(
            f"The signal pool changed since the oracle (fingerprint "
            f"{settings.signal_pool_fingerprint}, now {pool.fingerprint}); "
            "rebuild the oracle first."
        )

    assumptions = []
    for assumption_id in settings.assumption_ids:
        assumption = db.get(ThesisAssumption, assumption_id)
        if assumption is None or assumption.thesis_id != settings.thesis_id:
            raise ComparisonRefusedError(
                f"Assumption {assumption_id} is no longer in thesis "
                f"{settings.thesis_id}."
            )
        assumptions.append(assumption)

    progress(f"Oracle: {repo_path(oracle_path)}")
    for assumption in assumptions:
        directed = oracle.directed[assumption.id].values()
        weaken = sum(record["impact"] == "weaken" for record in directed)
        progress(
            f"Assumption {assumption.id}: D {len(directed)} "
            f"(support {len(directed) - weaken}, weaken {weaken})"
        )

    if not execute:
        progress(
            "Check only, nothing embedded. --execute embeds the summaries not "
            f"yet stored ({len(pool.signals)} in the pool) and compares."
        )
        return None

    provider = embedding_factory()
    embeddings = SignalEmbeddingCache(provider, db=db)
    resolver = CompanyResolver(db)
    started = clock()

    results = {
        assumption.id: compare_assumption(
            oracle.directed[assumption.id],
            find_channel_hits(
                db=db,
                assumption=assumption,
                pool=pool,
                resolver=resolver,
                embeddings=embeddings,
                semantic_top_k=semantic_top_k,
            ),
            strategy=strategy,
            semantic_top_k=semantic_top_k,
            cap=cap,
        )
        for assumption in assumptions
    }

    report = {
        "oracle": repo_path(oracle_path),
        "settings": settings.as_json(),
        "strategy": strategy,
        "params": {"semantic_top_k": semantic_top_k, "cap": cap},
        "embeddings": {
            "model": getattr(provider, "model", None) or type(provider).__name__,
            "texts_embedded": embeddings.texts_embedded,
            "seconds": round(clock() - started, 1),
        },
        "created_at": utc_now(),
        "assumptions": {str(key): value for key, value in results.items()},
    }

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    for line in report_lines(results):
        progress(line)
    progress("")
    progress(f"Report: {repo_path(out)}")

    return report


def report_path(oracle_path: Path, strategy: str) -> Path:
    """Beside the oracle, named after it and the strategy."""

    return oracle_path.with_name(f"{oracle_path.stem}-{strategy}.json")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Compare a fixed strategy's candidates with the oracle."
    )
    parser.add_argument("--oracle", type=Path, help="Oracle snapshot to compare.")
    parser.add_argument("--out", type=Path, help="Report file to write.")
    parser.add_argument(
        "--strategy",
        choices=sorted(STRATEGIES),
        default=RETRIEVAL_V1,
        help="Whose cap order ranks the hits (default retrieval_v1).",
    )
    parser.add_argument(
        "--execute", action="store_true", help="Embed the signal summaries."
    )
    args = parser.parse_args(argv)

    try:
        oracle_path = args.oracle or find_oracle(EVAL_DIR)
        out = args.out or report_path(oracle_path, args.strategy)
        with SessionLocal() as db:
            run_comparison(
                db=db,
                embedding_factory=build_embedding_provider,
                oracle_path=oracle_path,
                out=out,
                execute=args.execute,
                strategy=args.strategy,
            )
            db.commit()
    except ComparisonRefusedError as error:
        raise SystemExit(f"Refused: {error}") from None


if __name__ == "__main__":
    main()
