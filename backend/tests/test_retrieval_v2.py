"""retrieval_v2 (收尾 2): retrieval_v1 with semantic first in the cap's order.

The database tests use test_compare_retrieval_v1's seed (semantic top 2, cap
3). Assumption A's hits are s1 (node + semantic), s2 (node_1hop), s3 (company)
and s4 (semantic only). retrieval_v1 keeps s1, s3, s2 and cuts s4;
retrieval_v2 keeps s1, s4, s3 and cuts s2. The oracle calls s1 and s4
support, so v2 holds both.
"""

from collections.abc import Generator
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base
from backend.app.models import InvestmentThesis
from backend.app.services.graph.entity_resolution import CompanyResolver
from backend.app.services.theses.candidate_generation import (
    CHANNEL_RANK,
    COMPANY,
    NODE,
    NODE_ONE_HOP,
    RETRIEVAL_V1,
    RETRIEVAL_V2,
    SEMANTIC,
    SEMANTIC_FIRST_RANK,
    RetrievalV1Strategy,
    RetrievalV2Strategy,
    SignalEmbeddingCache,
    build_candidate_set,
    load_signal_pool,
)
from backend.scripts import compare_retrieval_v1
from backend.scripts.compare_retrieval_v1 import (
    ComparisonRefusedError,
    candidates_from,
    find_channel_hits,
    report_path,
    run_comparison,
)
from backend.tests.test_compare_retrieval_v1 import CAP, TOP_K, Seeded, write_oracle
from backend.tests.test_evidence_mapping_open import TABLES
from backend.tests.test_retrieval_v1 import KeywordEmbeddings


@pytest.fixture
def engine() -> Generator[Engine, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine, tables=TABLES)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


@pytest.fixture
def seeded(db: Session) -> Seeded:
    return Seeded(db)


# --- the order ----------------------------------------------------------------------


def test_v2_keeps_the_signal_only_semantic_found_where_v1_cuts_it() -> None:
    hits = {
        COMPANY: {1, 6},
        NODE: {2, 6},
        NODE_ONE_HOP: {3},
        SEMANTIC: {1, 4},
    }
    scores = {1: 0.9, 4: 0.2}

    v1 = build_candidate_set(
        strategy=RETRIEVAL_V1, params={}, hits=hits, semantic_scores=scores, cap=4
    )
    v2 = build_candidate_set(
        strategy=RETRIEVAL_V2,
        params={},
        hits=hits,
        semantic_scores=scores,
        cap=4,
        channel_rank=SEMANTIC_FIRST_RANK,
    )

    assert [candidate.signal_id for candidate in v1.candidates] == [6, 1, 2, 3]
    assert v1.dropped == [4]
    # More channels still come first: 6 (company + node) stays ahead of 4.
    assert [candidate.signal_id for candidate in v2.candidates] == [1, 6, 4, 2]
    assert v2.dropped == [3]


def test_v1_keeps_its_order_and_v2_reorders_the_same_channels() -> None:
    assert RetrievalV1Strategy.channel_rank is CHANNEL_RANK
    assert RetrievalV2Strategy.channel_rank is SEMANTIC_FIRST_RANK
    assert set(SEMANTIC_FIRST_RANK) == set(CHANNEL_RANK)
    assert min(SEMANTIC_FIRST_RANK, key=SEMANTIC_FIRST_RANK.__getitem__) == SEMANTIC


# --- the strategy -------------------------------------------------------------------


def test_v2_generates_under_its_own_name_with_v1s_params(
    db: Session, seeded: Seeded
) -> None:
    strategy = RetrievalV2Strategy(
        resolver=CompanyResolver(db),
        embeddings=SignalEmbeddingCache(KeywordEmbeddings()),
        semantic_top_k=TOP_K,
        cap=CAP,
    )

    result = strategy.generate(
        db=db,
        thesis=db.get(InvestmentThesis, seeded.thesis_id),
        assumption=seeded.a,
        pool=load_signal_pool(db),
    )

    s = seeded.s
    assert result.strategy == RETRIEVAL_V2
    assert result.params == {"semantic_top_k": TOP_K, "cap": CAP}
    assert [candidate.signal_id for candidate in result.candidates] == [
        s[1],
        s[4],
        s[3],
    ]
    assert result.dropped == [s[2]]


# --- the comparison script ------------------------------------------------------------


def test_the_script_builds_the_candidates_retrieval_v2_generates(
    db: Session, seeded: Seeded
) -> None:
    pool = load_signal_pool(db)
    resolver = CompanyResolver(db)
    embeddings = SignalEmbeddingCache(KeywordEmbeddings())
    strategy = RetrievalV2Strategy(
        resolver=resolver, embeddings=embeddings, semantic_top_k=TOP_K, cap=CAP
    )
    thesis = db.get(InvestmentThesis, seeded.thesis_id)

    for assumption in (seeded.a, seeded.b):
        product = strategy.generate(
            db=db, thesis=thesis, assumption=assumption, pool=pool
        )
        ours = candidates_from(
            find_channel_hits(
                db=db,
                assumption=assumption,
                pool=pool,
                resolver=resolver,
                embeddings=embeddings,
                semantic_top_k=TOP_K,
            ),
            strategy=RETRIEVAL_V2,
            semantic_top_k=TOP_K,
            cap=CAP,
        )

        assert ours == product


def test_the_report_counts_v2s_candidates_under_its_name(
    db: Session, seeded: Seeded, tmp_path: Path
) -> None:
    oracle = write_oracle(tmp_path / "oracle-x.jsonl", db, seeded)

    report = run_comparison(
        db=db,
        embedding_factory=KeywordEmbeddings,
        oracle_path=oracle,
        out=tmp_path / "report.json",
        execute=True,
        strategy=RETRIEVAL_V2,
        semantic_top_k=TOP_K,
        cap=CAP,
        progress=lambda line: None,
    )

    assert report is not None
    assert report["strategy"] == RETRIEVAL_V2
    a = report["assumptions"][str(seeded.a.id)]
    s = seeded.s
    assert a["candidate_ids"] == [s[1], s[4], s[3]]
    assert a["dropped"] == [s[2]]
    # v1 holds 1 and loses s4 to the cap; v2 holds s1 and s4.
    assert (a["held"], a["held_before_cap"], a["truncation_loss"]) == (2, 2, 0)
    # Under v2, leaving semantic out costs a pair: the channel now counts.
    assert a["channels"][SEMANTIC]["held_without_it"] == 1
    # Left out, a channel's share is ranked in v2's order too: without node,
    # s1 and s4 still come first (v1's order would keep s3 and s2 ahead).
    assert a["channels"][NODE]["held_without_it"] == 2


def test_each_strategy_reports_to_a_file_of_its_own() -> None:
    oracle = Path("outputs/eval/oracle-2026-12-14.jsonl")

    assert report_path(oracle, RETRIEVAL_V1).name == (
        "oracle-2026-12-14-retrieval_v1.json"
    )
    assert report_path(oracle, RETRIEVAL_V2).name == (
        "oracle-2026-12-14-retrieval_v2.json"
    )


def test_an_unknown_strategy_is_refused_before_anything_is_read(
    db: Session, tmp_path: Path
) -> None:
    def no_provider() -> KeywordEmbeddings:
        raise AssertionError("Nothing should be embedded.")

    with pytest.raises(ComparisonRefusedError, match="Not a fixed strategy"):
        run_comparison(
            db=db,
            embedding_factory=no_provider,
            oracle_path=tmp_path / "missing.jsonl",
            out=tmp_path / "report.json",
            execute=True,
            strategy="retrieval_v9",
        )

    assert not (tmp_path / "report.json").exists()


def test_the_command_line_offers_only_the_fixed_strategies() -> None:
    with pytest.raises(SystemExit):
        compare_retrieval_v1.main(["--strategy", "retrieval_v9"])
