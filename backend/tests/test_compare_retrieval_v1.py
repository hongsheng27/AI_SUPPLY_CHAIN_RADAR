"""retrieval_v1 against the oracle (10.23): recall, truncation loss, the
ceiling and each channel's share, in raw counts.

The seed is small enough to work out by hand. Assumption A ("Micron cannot
ship enough HBM.", node HBM) over six signals:

    s1  node HBM, "HBM orders"        node + semantic     oracle: support
    s2  node DRAM (one hop from HBM)   node_1hop           oracle: neutral
    s3  company Micron, "power"        company             oracle: neutral
    s4  no node, "HBM HBM supply"      semantic            oracle: support
    s5  no node, "PCB lead times"      nothing             oracle: weaken
    s6  no node, "power grid"          nothing for A       oracle: neutral

With semantic top 2 and a cap of 3, the order is s1 (two channels), s3
(company), s2 (node_1hop), s4 (semantic): s4 is cut by the cap and s5 is
found by no channel. Assumption B ("Power limits data centres.") has no
node and names no company, so only semantic finds anything: s3 and s6; the
oracle calls s6 weaken.
"""

import json
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base
from backend.app.models import InvestmentThesis, ThesisAssumption
from backend.app.services.graph.entity_resolution import CompanyResolver
from backend.app.services.theses.candidate_generation import (
    RetrievalV1Strategy,
    SignalEmbeddingCache,
    load_signal_pool,
)
from backend.scripts import compare_retrieval_v1
from backend.scripts.build_oracle import OracleSettings
from backend.scripts.compare_retrieval_v1 import (
    ChannelHits,
    ComparisonRefusedError,
    candidates_from,
    compare_assumption,
    find_channel_hits,
    find_oracle,
    run_comparison,
)
from backend.tests.test_candidate_generation import (
    add_company,
    add_document,
    add_node,
    add_run,
    add_signal,
    relate,
)
from backend.tests.test_evidence_mapping_open import TABLES
from backend.tests.test_retrieval_v1 import KeywordEmbeddings

TOP_K = 2
CAP = 3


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


class Seeded:
    def __init__(self, db: Session) -> None:
        hbm = add_node(db, "HBM")
        dram = add_node(db, "DRAM")
        relate(db, hbm, dram)
        micron = add_company(db, "Micron")

        document = add_document(db)
        run = add_run(db, document_id=document)

        def signal(summary: str, **where: Any) -> int:
            return add_signal(
                db, run_id=run, document_id=document, summary=summary, **where
            )

        self.s = {
            1: signal("HBM orders", node_id=hbm),
            2: signal("DRAM prices", node_id=dram),
            3: signal("power", company_id=micron.id),
            4: signal("HBM HBM supply"),
            5: signal("PCB lead times"),
            6: signal("power grid"),
        }

        thesis = InvestmentThesis(title="AI capex", status="confirmed")
        db.add(thesis)
        db.flush()
        self.a = ThesisAssumption(
            thesis_id=thesis.id,
            description="Micron cannot ship enough HBM.",
            related_node_id=hbm,
        )
        self.b = ThesisAssumption(
            thesis_id=thesis.id, description="Power limits data centres."
        )
        db.add_all([self.a, self.b])
        db.commit()
        self.thesis_id = thesis.id

    def oracle_verdicts(self) -> dict[tuple[int, int], tuple[str, str]]:
        """Every pair's (impact, weight); anything not listed is neutral."""

        directed = {
            (self.a.id, self.s[1]): ("support", "high"),
            (self.a.id, self.s[4]): ("support", "medium"),
            (self.a.id, self.s[5]): ("weaken", "low"),
            (self.b.id, self.s[6]): ("weaken", "medium"),
        }
        return {
            (assumption, signal): directed.get((assumption, signal), ("neutral", "low"))
            for assumption in (self.a.id, self.b.id)
            for signal in self.s.values()
        }


@pytest.fixture
def seeded(db: Session) -> Seeded:
    return Seeded(db)


def write_oracle(
    path: Path,
    db: Session,
    seeded: Seeded,
    *,
    drop_last: bool = False,
    **settings_change: Any,
) -> Path:
    settings = OracleSettings(
        database=db.get_bind().url.database,
        thesis_id=seeded.thesis_id,
        assumption_ids=(seeded.a.id, seeded.b.id),
        model="m",
        thinking_budget=0,
        prompt_version_id=None,
        signal_pool_fingerprint=load_signal_pool(db).fingerprint,
    ).as_json()
    settings.update(settings_change)
    verdicts = seeded.oracle_verdicts()

    lines = [{"kind": "header", "settings": settings, "pairs": len(verdicts)}]
    lines += [
        {
            "kind": "judgment",
            "assumption_id": assumption,
            "signal_id": signal,
            "impact": impact,
            "impact_weight": weight,
            "reason": "A reason that may quote the corpus.",
            "confidence_level": "medium",
        }
        for (assumption, signal), (impact, weight) in verdicts.items()
    ]
    if drop_last:
        lines.pop()

    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    return path


def compare(
    db: Session,
    oracle: Path,
    out: Path,
    embeddings: KeywordEmbeddings | None = None,
    *,
    execute: bool = True,
) -> dict[str, Any] | None:
    provider = embeddings or KeywordEmbeddings()
    return run_comparison(
        db=db,
        embedding_factory=lambda: provider,
        oracle_path=oracle,
        out=out,
        execute=execute,
        semantic_top_k=TOP_K,
        cap=CAP,
        progress=lambda line: None,
    )


# --- the same candidates as the product ------------------------------------------


def test_the_candidates_are_the_ones_retrieval_v1_generates(
    db: Session, seeded: Seeded
) -> None:
    pool = load_signal_pool(db)
    resolver = CompanyResolver(db)
    embeddings = SignalEmbeddingCache(KeywordEmbeddings())
    strategy = RetrievalV1Strategy(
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
            semantic_top_k=TOP_K,
            cap=CAP,
        )

        assert ours == product


# --- the counts -------------------------------------------------------------------


def test_recall_ceiling_and_truncation_loss_in_raw_counts(
    db: Session, seeded: Seeded, tmp_path: Path
) -> None:
    oracle = write_oracle(tmp_path / "oracle-x.jsonl", db, seeded)

    report = compare(db, oracle, tmp_path / "report.json")

    assert report is not None
    a = report["assumptions"][str(seeded.a.id)]
    s = seeded.s
    assert a["candidate_ids"] == [s[1], s[3], s[2]]
    assert a["dropped"] == [s[4]]
    assert {key: a[key] for key in COUNT_KEYS} == {
        "d": 3,
        "d_support": 2,
        "d_weaken": 1,
        "candidates": 3,
        "found_before_cap": 4,
        "held": 1,
        "held_support": 1,
        "held_weaken": 0,
        "ceiling": 3,
        "held_before_cap": 2,
        "truncation_loss": 1,
        "found_by_no_channel": 1,
    }
    assert a["missed"] == [
        {
            "signal_id": s[4],
            "impact": "support",
            "impact_weight": "medium",
            "cut_by_cap": True,
        },
        {
            "signal_id": s[5],
            "impact": "weaken",
            "impact_weight": "low",
            "cut_by_cap": False,
        },
    ]
    assert a["candidate_channels"][str(s[1])] == ["node", "semantic"]

    b = report["assumptions"][str(seeded.b.id)]
    assert b["candidate_ids"] == [s[3], s[6]]
    assert (b["d"], b["held"], b["held_weaken"], b["ceiling"]) == (1, 1, 1, 1)


COUNT_KEYS = (
    "d",
    "d_support",
    "d_weaken",
    "candidates",
    "found_before_cap",
    "held",
    "held_support",
    "held_weaken",
    "ceiling",
    "held_before_cap",
    "truncation_loss",
    "found_by_no_channel",
)


def test_each_channels_share_including_one_that_crowds_out_better_signals(
    db: Session, seeded: Seeded, tmp_path: Path
) -> None:
    oracle = write_oracle(tmp_path / "oracle-x.jsonl", db, seeded)

    report = compare(db, oracle, tmp_path / "report.json")

    assert report is not None
    channels = report["assumptions"][str(seeded.a.id)]["channels"]
    assert list(channels) == ["company", "node", "node_1hop", "semantic"]
    assert channels == {
        # Left out, company frees a place under the cap for s4: more is held.
        "company": {
            "found": 1,
            "found_in_d": 0,
            "only_this_channel_in_d": 0,
            "held_without_it": 2,
        },
        # s1 is still found by semantic, but now ranks last of one-channel
        # hits; it stays within the cap.
        "node": {
            "found": 1,
            "found_in_d": 1,
            "only_this_channel_in_d": 0,
            "held_without_it": 1,
        },
        "node_1hop": {
            "found": 1,
            "found_in_d": 0,
            "only_this_channel_in_d": 0,
            "held_without_it": 2,
        },
        "semantic": {
            "found": 2,
            "found_in_d": 2,
            "only_this_channel_in_d": 1,
            "held_without_it": 1,
        },
    }


def test_the_report_holds_ids_and_counts_but_no_text(
    db: Session, seeded: Seeded, tmp_path: Path
) -> None:
    oracle = write_oracle(tmp_path / "oracle-x.jsonl", db, seeded)
    out = tmp_path / "report.json"
    embeddings = KeywordEmbeddings()

    compare(db, oracle, out, embeddings)

    text = out.read_text()
    report = json.loads(text)
    assert report["params"] == {"semantic_top_k": TOP_K, "cap": CAP}
    assert report["strategy"] == "retrieval_v1"
    assert report["embeddings"]["texts_embedded"] == 6
    assert "reason" not in text
    assert "HBM orders" not in text
    assert "Micron cannot" not in text
    # The pool is embedded once for both assumptions.
    documents = [texts for kind, texts in embeddings.calls if kind == "document"]
    assert sum(len(texts) for texts in documents) == 6


def test_a_check_embeds_nothing_and_writes_nothing(
    db: Session, seeded: Seeded, tmp_path: Path
) -> None:
    oracle = write_oracle(tmp_path / "oracle-x.jsonl", db, seeded)
    out = tmp_path / "report.json"
    embeddings = KeywordEmbeddings()

    report = compare(db, oracle, out, embeddings, execute=False)

    assert report is None
    assert embeddings.calls == []
    assert not out.exists()


# --- refusals -----------------------------------------------------------------


def test_an_unfinished_oracle_is_refused(
    db: Session, seeded: Seeded, tmp_path: Path
) -> None:
    oracle = write_oracle(tmp_path / "oracle-x.jsonl", db, seeded, drop_last=True)
    embeddings = KeywordEmbeddings()

    with pytest.raises(ComparisonRefusedError, match="11 of 12"):
        compare(db, oracle, tmp_path / "report.json", embeddings)

    assert embeddings.calls == []


def test_an_oracle_from_another_database_is_refused(
    db: Session, seeded: Seeded, tmp_path: Path
) -> None:
    oracle = write_oracle(
        tmp_path / "oracle-x.jsonl", db, seeded, database="ai_radar_en"
    )

    with pytest.raises(ComparisonRefusedError, match="ai_radar_en"):
        compare(db, oracle, tmp_path / "report.json")


def test_a_pool_that_changed_since_the_oracle_is_refused(
    db: Session, seeded: Seeded, tmp_path: Path
) -> None:
    oracle = write_oracle(tmp_path / "oracle-x.jsonl", db, seeded)
    document = add_document(db)
    add_signal(db, run_id=add_run(db, document_id=document), document_id=document)
    db.commit()
    embeddings = KeywordEmbeddings()

    with pytest.raises(ComparisonRefusedError, match="pool changed"):
        compare(db, oracle, tmp_path / "report.json", embeddings)

    assert embeddings.calls == []


def test_an_assumption_no_longer_in_the_thesis_is_refused(
    db: Session, seeded: Seeded, tmp_path: Path
) -> None:
    oracle = write_oracle(tmp_path / "oracle-x.jsonl", db, seeded)
    other = InvestmentThesis(title="Other", status="confirmed")
    db.add(other)
    db.flush()
    seeded.b.thesis_id = other.id
    db.commit()

    with pytest.raises(ComparisonRefusedError, match=f"Assumption {seeded.b.id}"):
        compare(db, oracle, tmp_path / "report.json")


def test_a_broken_snapshot_is_refused_not_crashed(
    db: Session, seeded: Seeded, tmp_path: Path
) -> None:
    oracle = write_oracle(tmp_path / "oracle-x.jsonl", db, seeded)
    header, *rest = oracle.read_text().splitlines()
    oracle.write_text("\n".join([header, "not json", *rest]) + "\n")

    with pytest.raises(ComparisonRefusedError, match="line 2"):
        compare(db, oracle, tmp_path / "report.json")


def test_the_oracle_must_be_the_only_one_or_named(tmp_path: Path) -> None:
    with pytest.raises(ComparisonRefusedError, match="none"):
        find_oracle(tmp_path)

    first = tmp_path / "oracle-2026-12-14.jsonl"
    first.write_text("")
    assert find_oracle(tmp_path) == first

    (tmp_path / "oracle-2026-12-15.jsonl").write_text("")
    with pytest.raises(ComparisonRefusedError, match="--oracle"):
        find_oracle(tmp_path)


def test_the_report_lines_show_raw_counts(
    db: Session, seeded: Seeded, tmp_path: Path
) -> None:
    oracle = write_oracle(tmp_path / "oracle-x.jsonl", db, seeded)
    printed: list[str] = []

    run_comparison(
        db=db,
        embedding_factory=KeywordEmbeddings,
        oracle_path=oracle,
        out=tmp_path / "report.json",
        execute=True,
        semantic_top_k=TOP_K,
        cap=CAP,
        progress=printed.append,
    )

    text = "\n".join(printed)
    assert "held 1/3 (33%); support 1/2 (50%); weaken 0/1 (0%)" in text
    assert "truncation loss 1; found by no channel 1" in text
    assert compare_retrieval_v1.share(0, 0) == "0/0"


# --- small cases the seed does not reach -------------------------------------------


def test_left_out_a_channel_still_lets_the_semantic_score_order_the_rest() -> None:
    found = ChannelHits(
        hits={"node": {1}, "semantic": {2, 3}},
        scores={1: 0.1, 2: 0.2, 3: 0.9},
    )

    kept = candidates_from(found, without="node", cap=1).candidates

    assert [candidate.signal_id for candidate in kept] == [3]


def test_the_ceiling_is_the_cap_when_d_is_larger() -> None:
    found = ChannelHits(
        hits={"semantic": {1, 2, 3}},
        scores={1: 0.9, 2: 0.8, 3: 0.7},
    )
    directed = {
        signal_id: {"impact": "support", "impact_weight": "medium"}
        for signal_id in (1, 2, 3)
    }

    result = compare_assumption(directed, found, cap=2)

    assert (result["d"], result["held"], result["ceiling"]) == (3, 2, 2)
    assert result["truncation_loss"] == 1
