"""The judge's manual sample (week-10.md §2.10): drawn blind from a finished
oracle snapshot, then scored from the filled sheet and its key.

Runs on an in-memory database; the snapshot, the sheet and the key go to a
temporary folder.
"""

import json
from collections import Counter
from collections.abc import Callable, Generator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base
from backend.app.models import ExtractedSignal, InvestmentThesis, ThesisAssumption
from backend.app.schemas.thesis import ThesisImpactMappingResult
from backend.app.services.theses.candidate_generation import load_signal_pool
from backend.app.services.theses.thesis_service import build_signal_context
from backend.scripts.build_oracle import (
    REGISTRATION,
    OracleSettings,
    SnapshotWriter,
    load_job,
    read_snapshot,
)
from backend.scripts.judge_sample import (
    LABELS,
    SEED,
    STRATA,
    SampleRefusedError,
    SampleRow,
    ScoredRow,
    draw_sample,
    judge_rules,
    main,
    only_snapshot,
    run_draw,
    run_score,
    sample_paths,
    score_lines,
    share,
    stratum_of,
    wilson_interval,
)
from backend.tests.test_candidate_generation import add_document, add_run, add_signal
from backend.tests.test_evidence_mapping_open import TABLES

PER_STRATUM = 3

# One verdict per pair, in the oracle's order (signal by signal, assumption by
# assumption): 2 weaken, 5 support, 4 neutral and 5 unclear over 16 pairs, so
# with 3 per group weaken is taken whole and the other two are drawn from.
VERDICTS = (
    *("weaken", "support", "support", "neutral", "unclear", "support"),
    *("neutral", "unclear", "support", "unclear", "weaken", "neutral"),
    *("support", "unclear", "neutral", "unclear"),
)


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


def seed(db: Session) -> OracleSettings:
    """Two assumptions over eight signals; returns the settings that match."""

    document = add_document(db)
    run = add_run(db, document_id=document)
    for number in range(8):
        signal = db.get(
            ExtractedSignal,
            add_signal(
                db, run_id=run, document_id=document, summary=f"Summary {number}"
            ),
        )
        signal.company = f"Company {number}"
        signal.evidence_text = f"Evidence {number}\nsecond line"

    thesis = InvestmentThesis(title="AI capex", status="confirmed")
    db.add(thesis)
    db.flush()
    hbm = ThesisAssumption(
        thesis_id=thesis.id, description="HBM stays short.", importance="high"
    )
    power = ThesisAssumption(
        thesis_id=thesis.id, description="Power is scarce.", importance="low"
    )
    db.add_all([hbm, power])
    db.commit()

    return OracleSettings(
        database=db.get_bind().url.database,
        thesis_id=thesis.id,
        assumption_ids=(power.id, hbm.id),
        model="test-judge",
        thinking_budget=0,
        prompt_version_id=7,
        signal_pool_fingerprint=load_signal_pool(db).fingerprint,
    )


def write_snapshot(
    db: Session,
    settings: OracleSettings,
    path: Path,
    *,
    leave_out: int = 0,
    failed: int = 0,
) -> dict[tuple[int, int], str]:
    """The oracle as build_oracle writes it, with the last `leave_out` pairs
    missing and the `failed` pairs before them written as failures. Returns
    the verdict of each judged pair."""

    job = load_job(db, settings.thesis_id, settings.assumption_ids)
    writer = SnapshotWriter(path)
    writer.write(
        {
            "kind": "header",
            "settings": settings.as_json(),
            "registration": REGISTRATION,
            "pairs": len(job.pairs()),
            "trace_file": "outputs/traces/test.jsonl",
            "created_at": "2026-12-14T00:00:00+00:00",
        }
    )

    pairs = job.pairs()
    judged = len(pairs) - leave_out - failed
    verdicts = {}
    for pair, impact in zip(pairs[:judged], VERDICTS, strict=False):
        writer.judgment(
            pair,
            ThesisImpactMappingResult(
                impact=impact,
                impact_weight="high",
                reason=f"REASON {pair[0]}-{pair[1]}",
                confidence_level="medium",
            ),
        )
        verdicts[pair] = impact
    for pair in pairs[judged : judged + failed]:
        writer.failure(pair, "the judge timed out")
    return verdicts


def draw(
    db: Session,
    settings: OracleSettings,
    snapshot: Path,
    **options: Any,
) -> list[SampleRow]:
    options.setdefault("per_stratum", PER_STRATUM)
    return run_draw(
        db=db,
        snapshot_path=snapshot,
        registered=options.pop("registered", settings),
        progress=lambda line: None,
        **options,
    )


@pytest.fixture
def snapshot(db: Session, tmp_path: Path) -> tuple[OracleSettings, Path]:
    settings = seed(db)
    path = tmp_path / "oracle-test.jsonl"
    write_snapshot(db, settings, path)
    return settings, path


def read_key(snapshot: Path) -> dict[str, Any]:
    return json.loads(sample_paths(snapshot)[1].read_text())


def fill(sheet: Path, label_for: Callable[[int], str]) -> None:
    """Write a label on every row's label line, as the user would."""

    lines = []
    row = None
    for line in sheet.read_text().splitlines():
        if line.startswith("## Row "):
            row = int(line.split()[2])
        if line == "label:":
            line = f"label: {label_for(row)}"
        lines.append(line)
    sheet.write_text("\n".join(lines) + "\n")


def blocks(sheet_text: str) -> list[str]:
    """Each row's part of the sheet, heading included."""

    return ["## Row " + part for part in sheet_text.split("\n## Row ")[1:]]


def synthetic(counts: dict[str, int]) -> dict[tuple[int, int], dict[str, str]]:
    """Judgments without a database: counts[impact] pairs of each verdict."""

    judgments = {}
    signal_id = 0
    for impact, count in counts.items():
        for _ in range(count):
            signal_id += 1
            judgments[(1, signal_id)] = {
                "impact": impact,
                "impact_weight": "high",
                "confidence_level": "high",
            }
    return judgments


REGISTERED_SIZES = {"weaken": 14, "support": 298, "neutral": 40, "unclear": 45}


# --- the draw -------------------------------------------------------------------


def test_each_group_gives_up_to_n_pairs_and_a_smaller_group_all(
    db: Session, snapshot: tuple[OracleSettings, Path]
) -> None:
    settings, path = snapshot

    rows = draw(db, settings, path)

    key = read_key(path)
    assert key["population"] == {"weaken": 2, "support": 5, "neutral_or_unclear": 9}
    assert key["drawn"] == {"weaken": 2, "support": 3, "neutral_or_unclear": 3}
    assert Counter(row.stratum for row in rows) == key["drawn"]
    assert [row.row for row in rows] == list(range(1, 9))
    assert len({(row.assumption_id, row.signal_id) for row in rows}) == 8


def test_the_registered_sizes_give_14_weaken_and_20_of_the_others() -> None:
    rows = draw_sample(synthetic(REGISTERED_SIZES))

    assert Counter(row.stratum for row in rows) == {
        "weaken": 14,
        "support": 20,
        "neutral_or_unclear": 20,
    }
    assert {row.impact for row in rows if row.stratum == "neutral_or_unclear"} == {
        "neutral",
        "unclear",
    }


def test_the_draw_depends_on_the_seed_and_not_on_the_file_order() -> None:
    judgments = synthetic(REGISTERED_SIZES)
    reordered = dict(reversed(list(judgments.items())))

    assert draw_sample(judgments, seed=1) == draw_sample(reordered, seed=1)
    assert draw_sample(judgments, seed=1) != draw_sample(judgments, seed=2)


def test_rows_of_one_group_do_not_sit_together() -> None:
    strata = [row.stratum for row in draw_sample(synthetic(REGISTERED_SIZES))]

    assert strata != sorted(strata, key=list(STRATA).index)
    assert set(strata[:14]) != {"weaken"}


def test_the_seed_is_the_constant_and_is_recorded(
    db: Session, snapshot: tuple[OracleSettings, Path]
) -> None:
    settings, path = snapshot

    rows = draw(db, settings, path)

    key = read_key(path)
    assert key["seed"] == SEED == 20261214
    assert key["sample_id"] == f"oracle-test seed {SEED}"
    assert rows == draw_sample(
        read_snapshot(path).judgments, seed=SEED, per_stratum=PER_STRATUM
    )


def test_an_unknown_verdict_is_refused() -> None:
    with pytest.raises(SampleRefusedError, match="'maybe'"):
        stratum_of("maybe")


# --- the sheet and the key ------------------------------------------------------


def test_the_sheet_shows_what_the_judge_saw_and_none_of_its_answer(
    db: Session, snapshot: tuple[OracleSettings, Path]
) -> None:
    settings, path = snapshot

    rows = draw(db, settings, path)

    sheet_path, key_path = sample_paths(path)
    sheet = sheet_path.read_text()
    assumptions = {
        assumption.id: assumption for assumption in db.query(ThesisAssumption)
    }
    for row, block in zip(rows, blocks(sheet), strict=True):
        assert block.startswith(
            f"## Row {row.row:02d} (assumption {row.assumption_id}, "
            f"signal {row.signal_id})\n"
        )
        assumption = assumptions[row.assumption_id]
        assert f"- description: {assumption.description}\n" in block
        assert f"- importance: {assumption.importance}\n" in block
        signal = db.get(ExtractedSignal, row.signal_id)
        for name in build_signal_context(signal):
            assert f"\n- {name}: " in block
        assert f"- summary: {signal.summary}\n" in block
        assert "- supply_chain_node: (none)\n" in block
        # On one line, so no corpus line can pass for a heading or a label.
        assert f"- evidence_text: {' '.join(signal.evidence_text.split())}\n" in block
        assert "\nlabel:\nnote:\n" in block
        # No verdict word, weight, reason or group anywhere in a row.
        assert not any(label in block for label in LABELS)

    assert "REASON" not in sheet
    assert "neutral_or_unclear" not in sheet
    assert "confidence_level: medium" not in sheet
    assert "REASON" not in key_path.read_text()
    assert "Thesis title, which the judge saw on every row: AI capex" in sheet


def test_the_sheet_quotes_the_judges_definitions(
    db: Session, snapshot: tuple[OracleSettings, Path]
) -> None:
    settings, path = snapshot

    draw(db, settings, path)

    sheet = sample_paths(path)[0].read_text()
    rules = judge_rules()
    assert len(rules) == 9
    for rule in rules:
        assert f"\n{rule}\n" in sheet


def test_a_judge_prompt_missing_a_definition_is_refused() -> None:
    with pytest.raises(ValueError, match="'- weaken:'"):
        judge_rules("  - support: yes\n  - neutral: no\n")


def test_the_key_holds_each_rows_verdict_and_group(db: Session, tmp_path: Path) -> None:
    settings = seed(db)
    path = tmp_path / "oracle-test.jsonl"
    verdicts = write_snapshot(db, settings, path)

    draw(db, settings, path)

    key = read_key(path)
    assert key["settings"] == settings.as_json()
    assert key["sheet"] == sample_paths(path)[0].name
    for row in key["rows"]:
        impact = verdicts[(row["assumption_id"], row["signal_id"])]
        assert row["impact"] == impact
        assert row["stratum"] == stratum_of(impact)
        assert (row["impact_weight"], row["confidence_level"]) == ("high", "medium")


# --- refusals before drawing -----------------------------------------------------


def test_a_drawn_sample_is_never_drawn_again(
    db: Session, snapshot: tuple[OracleSettings, Path]
) -> None:
    settings, path = snapshot
    draw(db, settings, path)
    sheet = sample_paths(path)[0]
    fill(sheet, lambda row: "support")
    labelled = sheet.read_text()

    with pytest.raises(SampleRefusedError, match="already exists"):
        draw(db, settings, path)
    assert sheet.read_text() == labelled

    sheet.unlink()
    with pytest.raises(SampleRefusedError, match="already exists"):
        draw(db, settings, path)
    assert not sheet.exists()


@pytest.mark.parametrize(
    ("leave_out", "failed"),
    [(1, 0), (0, 1)],
    ids=["a pair never judged", "a pair that failed"],
)
def test_an_unfinished_oracle_is_refused_and_nothing_is_written(
    db: Session, tmp_path: Path, leave_out: int, failed: int
) -> None:
    settings = seed(db)
    path = tmp_path / "oracle-test.jsonl"
    write_snapshot(db, settings, path, leave_out=leave_out, failed=failed)

    with pytest.raises(SampleRefusedError, match=f"unfinished: 1 of 16 .*{failed} of"):
        draw(db, settings, path)

    assert not any(item.exists() for item in sample_paths(path))


def test_a_snapshot_judged_under_other_settings_is_refused(
    db: Session, snapshot: tuple[OracleSettings, Path]
) -> None:
    settings, path = snapshot

    with pytest.raises(SampleRefusedError, match="not the registered oracle"):
        draw(db, settings, path, registered=replace(settings, prompt_version_id=8))


def test_an_oracle_of_another_database_is_refused(db: Session, tmp_path: Path) -> None:
    settings = replace(seed(db), database="ai_radar_en")
    path = tmp_path / "oracle-test.jsonl"
    write_snapshot(db, settings, path)

    with pytest.raises(SampleRefusedError, match="judged on 'ai_radar_en'"):
        draw(db, settings, path)


def test_a_signal_pool_changed_since_the_oracle_is_refused(
    db: Session, snapshot: tuple[OracleSettings, Path]
) -> None:
    settings, path = snapshot
    signal = db.scalars(select(ExtractedSignal)).first()
    add_signal(
        db, run_id=signal.extraction_run_id, document_id=signal.source_document_id
    )
    db.commit()

    with pytest.raises(SampleRefusedError, match="signal pool changed"):
        draw(db, settings, path)


def test_a_judgment_outside_the_oracle_is_refused(
    db: Session, snapshot: tuple[OracleSettings, Path]
) -> None:
    settings, path = snapshot
    SnapshotWriter(path).judgment(
        (settings.assumption_ids[0], 9999),
        ThesisImpactMappingResult(
            impact="support",
            impact_weight="high",
            reason="r",
            confidence_level="high",
        ),
    )

    with pytest.raises(SampleRefusedError, match="1 judgments are for pairs outside"):
        draw(db, settings, path)


def test_a_missing_or_empty_snapshot_is_refused(db: Session, tmp_path: Path) -> None:
    settings = seed(db)
    path = tmp_path / "oracle-test.jsonl"

    with pytest.raises(SampleRefusedError, match="does not exist"):
        draw(db, settings, path)

    path.write_text("")
    with pytest.raises(SampleRefusedError, match="no header"):
        draw(db, settings, path)


def test_the_default_snapshot_is_the_only_one(tmp_path: Path) -> None:
    with pytest.raises(SampleRefusedError, match="found none"):
        only_snapshot(tmp_path)

    first = tmp_path / "oracle-2026-12-14.jsonl"
    first.write_text("")
    (tmp_path / "judge-sample-oracle-2026-12-14.key.json").write_text("")
    assert only_snapshot(tmp_path) == first

    (tmp_path / "oracle-2026-12-15.jsonl").write_text("")
    with pytest.raises(SampleRefusedError, match="2026-12-14.jsonl, oracle-2026-12-15"):
        only_snapshot(tmp_path)


# --- scoring --------------------------------------------------------------------


def judge_of(path: Path) -> Callable[[int], str]:
    rows = {row["row"]: row["impact"] for row in read_key(path)["rows"]}
    return rows.__getitem__


def test_a_filled_sheet_is_scored_against_the_key(
    db: Session, snapshot: tuple[OracleSettings, Path]
) -> None:
    settings, path = snapshot
    draw(db, settings, path)
    judge = judge_of(path)
    first_support = min(
        row["row"] for row in read_key(path)["rows"] if row["impact"] == "support"
    )
    # The user agrees everywhere but on one support, written as people type.
    fill(
        sample_paths(path)[0],
        lambda row: "  Neutral " if row == first_support else judge(row),
    )
    printed: list[str] = []

    scored = run_score(key_path=sample_paths(path)[1], progress=printed.append)

    assert [row.row for row in scored] == list(range(1, 9))
    assert all(
        row.label == ("neutral" if row.row == first_support else judge(row.row))
        for row in scored
    )
    overall = section(printed, "All 2 evaluation assumptions")
    assert overall[0].startswith("  support precision: 2 of 3 (67%;")
    assert overall[1].startswith("  weaken precision: 2 of 2 (100%;")
    assert overall[2].startswith(
        "  neutral or unclear that you gave a direction: 0 of 3 (0%;"
    )
    assert printed[0] == f"Judge sample oracle-test seed {SEED}: 8 rows labelled."
    assert printed[1] == (
        "Drawn from the oracle: weaken 2 of 2, support 3 of 5, "
        "neutral_or_unclear 3 of 9."
    )


def section(lines: list[str], title: str) -> list[str]:
    start = lines.index(title) + 1
    end = lines.index("", start) if "" in lines[start:] else len(lines)
    return lines[start:end]


def table(lines: list[str]) -> dict[str, list[int]]:
    return {
        line.split()[0]: [int(count) for count in line.split()[1:]]
        for line in lines
        if line.split()[0] in LABELS and len(line.split()) == 6
    }


def scored(row: int, assumption_id: int, judge: str, label: str) -> ScoredRow:
    return ScoredRow(
        row=row, assumption_id=assumption_id, signal_id=row, judge=judge, label=label
    )


def test_precision_directions_and_the_table_overall_and_per_assumption() -> None:
    key = {
        "sample_id": "oracle-x seed 1",
        "settings": {"assumption_ids": [7, 8]},
        "drawn": {"weaken": 2, "support": 5, "neutral_or_unclear": 5},
        "population": {"weaken": 2, "support": 40, "neutral_or_unclear": 400},
    }
    rows = [
        scored(1, 7, "support", "support"),
        scored(2, 7, "support", "support"),
        scored(3, 7, "support", "neutral"),
        scored(4, 7, "weaken", "weaken"),
        scored(5, 8, "support", "support"),
        scored(6, 8, "weaken", "unclear"),
        scored(7, 7, "neutral", "support"),
        scored(8, 8, "unclear", "support"),
        scored(9, 8, "unclear", "unclear"),
        scored(10, 8, "neutral", "neutral"),
        # Neutral against unclear is a disagreement, but not a direction.
        scored(11, 7, "neutral", "unclear"),
        # The worst miss: the judge's direction turned around.
        scored(12, 8, "support", "weaken"),
    ]

    lines = score_lines(key, rows)

    overall = section(lines, "All 2 evaluation assumptions")
    assert overall[0].startswith("  support precision: 3 of 5 (60%;")
    assert overall[1].startswith("  weaken precision: 1 of 2 (50%;")
    assert overall[2].startswith(
        "  neutral or unclear that you gave a direction: 2 of 5 (40%;"
    )
    assert overall[2].endswith("(support 2, weaken 0)")
    assert table(overall) == {
        "support": [3, 1, 1, 0, 5],
        "weaken": [0, 1, 0, 1, 2],
        "neutral": [1, 0, 1, 1, 3],
        "unclear": [1, 0, 0, 1, 2],
    }

    seven = section(lines, "Assumption 7")
    assert seven[0].startswith("  support precision: 2 of 3 (67%;")
    assert seven[1].startswith("  weaken precision: 1 of 1 (100%;")
    assert seven[2] == (
        "  neutral or unclear that you gave a direction: "
        "1 of 2 (50%; 95% interval 9% to 91%) (support 1, weaken 0)"
    )

    eight = section(lines, "Assumption 8")
    assert eight[0].startswith("  support precision: 1 of 2 (50%;")
    assert eight[1].startswith("  weaken precision: 0 of 1 (0%;")
    assert eight[2].startswith(
        "  neutral or unclear that you gave a direction: 1 of 3 (33%;"
    )
    assert eight[2].endswith("(support 1, weaken 0)")
    assert table(eight)["support"] == [1, 1, 0, 0, 2]
    assert table(eight)["unclear"] == [1, 0, 0, 1, 2]


def test_the_interval_is_the_wilson_95_percent_interval() -> None:
    low, high = wilson_interval(17, 20)
    assert low == pytest.approx(0.6396, abs=1e-4)
    assert high == pytest.approx(0.9476, abs=1e-4)
    assert wilson_interval(0, 5)[0] == 0.0
    assert wilson_interval(5, 5)[1] == 1.0
    assert share(17, 20) == "17 of 20 (85%; 95% interval 64% to 95%)"
    assert share(0, 0) == "0 of 0"


def edit_rows(sheet: Path, edit: Callable[[list[str]], list[str]]) -> None:
    sheet.write_text("\n".join(edit(sheet.read_text().splitlines())) + "\n")


def label_index(lines: list[str], row: int) -> int:
    start = next(
        number
        for number, line in enumerate(lines)
        if line.startswith(f"## Row {row:02d} ")
    )
    return next(
        number
        for number, line in enumerate(lines[start:], start=start)
        if line.startswith("label:")
    )


def blank(row: int) -> Callable[[list[str]], list[str]]:
    def edit(lines: list[str]) -> list[str]:
        lines[label_index(lines, row)] = "label:   "
        return lines

    return edit


def relabel(row: int, label: str) -> Callable[[list[str]], list[str]]:
    def edit(lines: list[str]) -> list[str]:
        lines[label_index(lines, row)] = f"label: {label}"
        return lines

    return edit


def second_label(row: int) -> Callable[[list[str]], list[str]]:
    def edit(lines: list[str]) -> list[str]:
        index = label_index(lines, row)
        return [*lines[: index + 1], "label: weaken", *lines[index + 1 :]]

    return edit


def drop_heading(row: int) -> Callable[[list[str]], list[str]]:
    def edit(lines: list[str]) -> list[str]:
        return [line for line in lines if not line.startswith(f"## Row {row:02d} ")]

    return edit


def other_signal(row: int) -> Callable[[list[str]], list[str]]:
    def edit(lines: list[str]) -> list[str]:
        return [
            line.rsplit(" signal ", 1)[0] + " signal 9999)"
            if line.startswith(f"## Row {row:02d} ")
            else line
            for line in lines
        ]

    return edit


def extra_row(lines: list[str]) -> list[str]:
    return [*lines, "", "## Row 99 (assumption 1, signal 1)", "label: support"]


def repeat_row(row: int) -> Callable[[list[str]], list[str]]:
    def edit(lines: list[str]) -> list[str]:
        start = next(
            number
            for number, line in enumerate(lines)
            if line.startswith(f"## Row {row:02d} ")
        )
        return [*lines, "", *lines[start : label_index(lines, row) + 1]]

    return edit


@pytest.mark.parametrize(
    ("edits", "message"),
    [
        ([blank(2), blank(5)], "rows with no label: 2, 5$"),
        (
            [relabel(3, "suport")],
            "rows whose label is not support, weaken, neutral, unclear: 3$",
        ),
        ([second_label(4)], "rows with more than one label line: 4$"),
        (
            [drop_heading(6)],
            "rows missing from the sheet: 6; rows with more than one label line: 5$",
        ),
        ([other_signal(1)], "rows naming another pair than the key: 1$"),
        ([repeat_row(1)], "rows written more than once: 1$"),
        ([extra_row], "rows not in the key: 99$"),
        (
            [blank(2), relabel(7, "yes")],
            "rows with no label: 2; rows whose label is not .*: 7$",
        ),
    ],
    ids=[
        "blank labels",
        "a misspelt label",
        "two label lines",
        "a heading deleted",
        "a heading changed",
        "a row repeated",
        "a row the key does not have",
        "several problems at once",
    ],
)
def test_a_sheet_that_cannot_be_scored_is_refused_naming_the_rows(
    db: Session,
    snapshot: tuple[OracleSettings, Path],
    edits: list[Callable[[list[str]], list[str]]],
    message: str,
) -> None:
    settings, path = snapshot
    draw(db, settings, path)
    sheet, key = sample_paths(path)
    fill(sheet, judge_of(path))
    for edit in edits:
        edit_rows(sheet, edit)

    with pytest.raises(SampleRefusedError, match=f"cannot be scored; {message}"):
        run_score(key_path=key, progress=lambda line: None)


def test_a_sheet_of_another_sample_is_refused(
    db: Session, snapshot: tuple[OracleSettings, Path]
) -> None:
    settings, path = snapshot
    draw(db, settings, path)
    sheet, key = sample_paths(path)
    fill(sheet, judge_of(path))
    sheet.write_text(sheet.read_text().replace(f"seed {SEED}", "seed 1"))

    with pytest.raises(SampleRefusedError, match="is sample 'oracle-test seed 1'"):
        run_score(key_path=key, progress=lambda line: None)


def test_the_command_scores_a_moved_sheet_and_refuses_an_unready_one(
    db: Session,
    snapshot: tuple[OracleSettings, Path],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings, path = snapshot
    with pytest.raises(SystemExit, match="draw the sample first"):
        main(["score", "--snapshot", str(path)])
    draw(db, settings, path)
    sheet = sample_paths(path)[0]

    with pytest.raises(
        SystemExit, match="^Refused: .*no label: 1, 2, 3, 4, 5, 6, 7, 8$"
    ):
        main(["score", "--snapshot", str(path)])

    moved = tmp_path / "labelled.md"
    moved.write_text(sheet.read_text())
    fill(moved, judge_of(path))
    main(["score", "--snapshot", str(path), "--sheet", str(moved)])

    assert "  support precision: 3 of 3 (100%;" in capsys.readouterr().out
