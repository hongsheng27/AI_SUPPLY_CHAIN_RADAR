"""Draw the judge's manual sample from the oracle, and score the labels
(week-10.md §2.10 "judge 人工抽樣", docs/learning/week-10-registration.md §4).

The oracle is the judge's own verdicts, so recall against it says what
candidate generation misses relative to the judge, not relative to the truth.
This sample checks the judge itself: the user labels pairs without seeing the
verdict, and the labels are then compared with it.

draw: from a finished oracle snapshot, pick at random up to 20 pairs the judge
called weaken, 20 it called support and 20 it called neutral or unclear (one
pooled group), all of a group that has fewer, as 10.21 registered. It writes
two files next to the snapshot, git-ignored like it, since the sheet quotes
corpus text:

    judge-sample-<snapshot>.md         the labelling sheet: what the judge saw,
                                       rows shuffled, no verdict
    judge-sample-<snapshot>.key.json   the verdict and group of each row

The seed is a constant rather than an option, and a sheet already written is
never replaced: a sample that can be drawn again is a sample that can be
picked. Reads the database (the signals' text); writes nothing to it.

score: read the filled sheet with the key and print raw counts, overall and
per evaluation assumption: the precision of support and of weaken verdicts,
how many neutral or unclear rows the user gave a direction, and the confusion
table. Reads no database.

    python -m backend.scripts.judge_sample draw
    python -m backend.scripts.judge_sample score
"""

import argparse
import json
import math
import random
import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.app.ai.prompts.map_thesis_impact import THESIS_IMPACT_PROMPT_TEMPLATE
from backend.app.core.database import SessionLocal
from backend.app.models import ExtractedSignal, ThesisAssumption
from backend.app.schemas.thesis import ThesisImpactType
from backend.app.services.theses.evidence_mapping_service import repo_path
from backend.app.services.theses.thesis_service import (
    build_assumption_context,
    build_signal_context,
)
from backend.scripts.build_oracle import (
    EVAL_DIR,
    REGISTERED,
    REGISTRATION,
    OracleRefusedError,
    OracleSettings,
    Pair,
    differences,
    load_job,
    owed_pairs,
    read_snapshot,
    utc_now,
)

# The registration's date, fixed before any draw.
SEED = 20261214
PER_STRATUM = 20

SUPPORT = ThesisImpactType.SUPPORT.value
WEAKEN = ThesisImpactType.WEAKEN.value
DIRECTED = (SUPPORT, WEAKEN)
# The labels the user may write: the judge's own four.
LABELS = tuple(impact.value for impact in ThesisImpactType)

# Drawn in this order, so one seed always gives the same sample.
STRATA: dict[str, frozenset[str]] = {
    "weaken": frozenset({WEAKEN}),
    "support": frozenset({SUPPORT}),
    "neutral_or_unclear": frozenset(
        {ThesisImpactType.NEUTRAL.value, ThesisImpactType.UNCLEAR.value}
    ),
}

# The lines of the judge prompt the sheet quotes, so the user labels on the
# judge's scale: the four definitions and the rules that decide a direction.
JUDGE_RULE_PREFIXES = (
    "- support:",
    "- weaken:",
    "- neutral:",
    "- unclear:",
    "- Use only the thesis title",
    "- Do not use outside knowledge",
    '- Do not classify "no evidence"',
    "- If the signal is only relevant background",
    "- If the relationship between the signal and the assumption",
)

ROW_HEADING = re.compile(r"^## Row (\d+) \(assumption (\d+), signal (\d+)\)\s*$")
LABEL_LINE = re.compile(r"^label:(.*)$")
SAMPLE_LINE = "sample: "


class SampleRefusedError(Exception):
    """The sample cannot be drawn or scored as asked; nothing was written."""


@dataclass(frozen=True)
class SampleRow:
    """One drawn pair: its place on the sheet and what the judge said."""

    row: int
    assumption_id: int
    signal_id: int
    stratum: str
    impact: str
    impact_weight: str
    confidence_level: str


# --- draw -----------------------------------------------------------------------


def stratum_of(impact: str) -> str:
    for name, impacts in STRATA.items():
        if impact in impacts:
            return name
    raise SampleRefusedError(f"A judgment has impact {impact!r}, which no group takes.")


def draw_sample(
    judgments: Mapping[Pair, Mapping[str, Any]],
    *,
    seed: int = SEED,
    per_stratum: int = PER_STRATUM,
) -> list[SampleRow]:
    """Up to per_stratum pairs of each group at random, all of a smaller one,
    shuffled together and numbered from 1.

    Pairs are sorted before the draw, so the sample depends on the seed and
    the verdicts only, not on the order the oracle happened to write them.
    The shuffle hides the groups: rows of one group do not sit together.
    """

    rng = random.Random(seed)
    groups: dict[str, list[Pair]] = {name: [] for name in STRATA}
    for pair in sorted(judgments):
        groups[stratum_of(judgments[pair]["impact"])].append(pair)

    drawn: list[Pair] = []
    for pairs in groups.values():
        drawn.extend(rng.sample(pairs, min(per_stratum, len(pairs))))
    rng.shuffle(drawn)

    rows = []
    for number, pair in enumerate(drawn, start=1):
        record = judgments[pair]
        rows.append(
            SampleRow(
                row=number,
                assumption_id=pair[0],
                signal_id=pair[1],
                stratum=stratum_of(record["impact"]),
                impact=record["impact"],
                impact_weight=record["impact_weight"],
                confidence_level=record["confidence_level"],
            )
        )
    return rows


def judge_rules(template: str = THESIS_IMPACT_PROMPT_TEMPLATE) -> list[str]:
    """The quoted lines of the judge prompt. Each must be there exactly once,
    so a changed prompt fails here instead of leaving a rule out."""

    lines = [line.strip() for line in template.splitlines()]
    rules = []
    for prefix in JUDGE_RULE_PREFIXES:
        found = [line for line in lines if line.startswith(prefix)]
        if len(found) != 1:
            raise ValueError(
                f"The judge prompt has {len(found)} lines starting {prefix!r}."
            )
        rules.append(found[0])
    return rules


def one_line(value: object) -> str:
    """A field on one line. Line breaks become spaces, so no corpus text can
    start a line that the scorer reads as a row heading or a label."""

    text = " ".join(str(value).split()) if value is not None else ""
    return text or "(none)"


def render_sheet(
    *,
    sample_id: str,
    thesis_title: str,
    rows: Sequence[SampleRow],
    assumptions: Mapping[int, ThesisAssumption],
    signals: Mapping[int, ExtractedSignal],
) -> str:
    """The labelling sheet: per row, the fields the judge's prompt carries
    (the same builders fill both), and nothing the judge answered."""

    lines = [
        "# Judge sample: labelling sheet",
        "",
        f"{SAMPLE_LINE}{sample_id}",
        f"rows: {len(rows)}",
        "",
        "For each row, decide what this one signal does to this one assumption",
        "and write support, weaken, neutral or unclear after `label:`.",
        "`note:` is optional. Leave the `## Row` lines as they are.",
        "",
        "The judge's definitions and rules, quoted from its prompt:",
        "",
        *judge_rules(),
        "",
        f"Thesis title, which the judge saw on every row: {one_line(thesis_title)}",
    ]

    for row in rows:
        assumption = build_assumption_context(assumptions[row.assumption_id])
        signal = build_signal_context(signals[row.signal_id])
        heading = (
            f"## Row {row.row:02d} (assumption {row.assumption_id}, "
            f"signal {row.signal_id})"
        )
        lines += [
            "",
            "---",
            "",
            heading,
            "",
            "assumption",
            *(f"- {name}: {one_line(value)}" for name, value in assumption.items()),
            "",
            "signal",
            *(f"- {name}: {one_line(value)}" for name, value in signal.items()),
            "",
            "label:",
            "note:",
        ]

    return "\n".join(lines) + "\n"


def sample_paths(snapshot_path: Path) -> tuple[Path, Path]:
    """The sheet and the key drawn from a snapshot, next to it."""

    stem = f"judge-sample-{snapshot_path.stem}"
    return (
        snapshot_path.with_name(f"{stem}.md"),
        snapshot_path.with_name(f"{stem}.key.json"),
    )


def only_snapshot(directory: Path) -> Path:
    found = sorted(directory.glob("oracle-*.jsonl"))
    if len(found) != 1:
        names = ", ".join(path.name for path in found) or "none"
        raise SampleRefusedError(
            f"Expected one oracle snapshot in {repo_path(directory)}, found "
            f"{names}; name one with --snapshot."
        )
    return found[0]


def run_draw(
    *,
    db: Session,
    snapshot_path: Path,
    registered: OracleSettings,
    seed: int = SEED,
    per_stratum: int = PER_STRATUM,
    progress: Callable[[str], None] = print,
) -> list[SampleRow]:
    """Check the snapshot is the registered oracle and finished, draw, and
    write the sheet and the key. Refuses before writing anything."""

    sheet_path, key_path = sample_paths(snapshot_path)
    for path in (sheet_path, key_path):
        if path.exists():
            raise SampleRefusedError(
                f"{path} already exists. A drawn sample is labelled, not drawn "
                "again; move it away first only if it was never labelled."
            )

    if not snapshot_path.exists():
        raise SampleRefusedError(f"{snapshot_path} does not exist.")
    snapshot = read_snapshot(snapshot_path)
    if snapshot.header is None:
        raise SampleRefusedError(f"{snapshot_path} has no header line.")

    settings = OracleSettings.from_json(snapshot.header["settings"])
    changed = differences(registered, settings)
    if changed:
        raise SampleRefusedError(
            f"{snapshot_path} is not the registered oracle ({REGISTRATION}): "
            + "; ".join(changed)
        )

    # The sheet shows signals as this database holds them; they are what the
    # judge saw only if it is the same database and the same signal pool.
    database = db.get_bind().url.database
    if database != settings.database:
        raise SampleRefusedError(
            f"The oracle was judged on {settings.database!r}; this session "
            f"reads {database!r}."
        )
    job = load_job(db, settings.thesis_id, settings.assumption_ids)
    if job.signal_pool_fingerprint != settings.signal_pool_fingerprint:
        raise SampleRefusedError(
            "The signal pool changed since the oracle: "
            f"{settings.signal_pool_fingerprint} then, "
            f"{job.signal_pool_fingerprint} now."
        )

    owed = owed_pairs(job, snapshot)
    if owed:
        raise SampleRefusedError(
            f"The oracle is unfinished: {len(owed)} of {len(job.pairs())} pairs "
            f"have no judgment ({len(snapshot.failures)} of them failed). "
            "Resume build_oracle first."
        )
    outside = set(snapshot.judgments) - set(job.pairs())
    if outside:
        raise SampleRefusedError(
            f"{len(outside)} judgments are for pairs outside the oracle's "
            "assumptions and signals."
        )

    rows = draw_sample(snapshot.judgments, seed=seed, per_stratum=per_stratum)
    sample_id = f"{snapshot_path.stem} seed {seed}"
    population = Counter(
        stratum_of(record["impact"]) for record in snapshot.judgments.values()
    )
    drawn = Counter(row.stratum for row in rows)

    sheet = render_sheet(
        sample_id=sample_id,
        thesis_title=job.thesis.title,
        rows=rows,
        assumptions={assumption.id: assumption for assumption in job.assumptions},
        signals={signal.id: signal for signal in job.signals},
    )
    key = {
        "kind": "judge_sample_key",
        "sample_id": sample_id,
        "snapshot": repo_path(snapshot_path),
        "sheet": sheet_path.name,
        "registration": REGISTRATION,
        "settings": settings.as_json(),
        "seed": seed,
        "per_stratum": per_stratum,
        "population": {name: population[name] for name in STRATA},
        "drawn": {name: drawn[name] for name in STRATA},
        "created_at": utc_now(),
        "rows": [asdict(row) for row in rows],
    }

    # "x": never replace a file that turned up since the check above.
    with sheet_path.open("x", encoding="utf-8") as file:
        file.write(sheet)
    with key_path.open("x", encoding="utf-8") as file:
        file.write(json.dumps(key, indent=2) + "\n")

    progress(f"Sheet: {repo_path(sheet_path)} ({len(rows)} rows, no verdicts)")
    progress(f"Key: {repo_path(key_path)} (the verdicts: open it after labelling)")
    for name in STRATA:
        progress(f"  {name}: {drawn[name]} drawn of {population[name]}")
    return rows


# --- score ----------------------------------------------------------------------


@dataclass(frozen=True)
class SheetRow:
    row: int
    assumption_id: int
    signal_id: int
    # Every label line under the row, as written.
    labels: tuple[str, ...]


@dataclass(frozen=True)
class ScoredRow:
    row: int
    assumption_id: int
    signal_id: int
    judge: str
    label: str


def read_sheet(path: Path) -> tuple[str | None, list[SheetRow]]:
    """The sample id and the rows, in the order written. Text before the
    first row heading is the instructions and is skipped."""

    sample_id = None
    rows: list[SheetRow] = []
    heading: tuple[int, int, int] | None = None
    labels: list[str] = []

    def close() -> None:
        if heading is not None:
            rows.append(SheetRow(*heading, labels=tuple(labels)))

    for line in path.read_text(encoding="utf-8").splitlines():
        if found := ROW_HEADING.match(line):
            close()
            heading = (int(found[1]), int(found[2]), int(found[3]))
            labels = []
        elif heading is None:
            if sample_id is None and line.startswith(SAMPLE_LINE):
                sample_id = line.removeprefix(SAMPLE_LINE).strip()
        elif found := LABEL_LINE.match(line):
            labels.append(found[1])
    close()

    return sample_id, rows


def joined(numbers: Sequence[int]) -> str:
    return ", ".join(str(number) for number in sorted(numbers))


def match_labels(
    key_rows: Sequence[Mapping[str, Any]],
    sheet_rows: Sequence[SheetRow],
) -> list[ScoredRow]:
    """Each key row with its label. Refuses with every problem at once,
    naming the rows, so one pass over the sheet fixes them all."""

    expected = {row["row"]: row for row in key_rows}
    seen = Counter(row.row for row in sheet_rows)
    sheet = {row.row: row for row in sheet_rows}

    problems = []
    twice = [number for number, count in seen.items() if count > 1]
    if twice:
        problems.append(f"rows written more than once: {joined(twice)}")
    missing_rows = expected.keys() - sheet.keys()
    if missing_rows:
        problems.append(f"rows missing from the sheet: {joined(missing_rows)}")
    unknown_rows = sheet.keys() - expected.keys()
    if unknown_rows:
        problems.append(f"rows not in the key: {joined(unknown_rows)}")

    other_pair, no_label, several, invalid = [], [], [], []
    scored = []
    for number in sorted(expected.keys() & sheet.keys()):
        key_row, sheet_row = expected[number], sheet[number]
        if (sheet_row.assumption_id, sheet_row.signal_id) != (
            key_row["assumption_id"],
            key_row["signal_id"],
        ):
            other_pair.append(number)
            continue
        if len(sheet_row.labels) > 1:
            several.append(number)
            continue
        label = sheet_row.labels[0].strip().lower() if sheet_row.labels else ""
        if not label:
            no_label.append(number)
        elif label not in LABELS:
            invalid.append(number)
        else:
            scored.append(
                ScoredRow(
                    row=number,
                    assumption_id=key_row["assumption_id"],
                    signal_id=key_row["signal_id"],
                    judge=key_row["impact"],
                    label=label,
                )
            )

    if other_pair:
        problems.append(f"rows naming another pair than the key: {joined(other_pair)}")
    if no_label:
        problems.append(f"rows with no label: {joined(no_label)}")
    if several:
        problems.append(f"rows with more than one label line: {joined(several)}")
    if invalid:
        problems.append(
            f"rows whose label is not {', '.join(LABELS)}: {joined(invalid)}"
        )
    if problems:
        raise SampleRefusedError("The sheet cannot be scored; " + "; ".join(problems))

    return scored


def wilson_interval(hits: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """The 95% Wilson score interval of hits / total, which stays inside 0..1
    and stays honest at small totals and at 0 or total hits."""

    p = hits / total
    spread = z * z / total
    centre = (p + spread / 2) / (1 + spread)
    margin = z * math.sqrt(p * (1 - p) / total + spread / (4 * total)) / (1 + spread)
    return max(0.0, centre - margin), min(1.0, centre + margin)


def share(hits: int, total: int) -> str:
    if total == 0:
        return "0 of 0"
    low, high = wilson_interval(hits, total)
    return (
        f"{hits} of {total} ({hits / total:.0%}; 95% interval {low:.0%} to {high:.0%})"
    )


def scope_lines(rows: Sequence[ScoredRow]) -> list[str]:
    """Precision of each direction, directed labels on undirected verdicts,
    and the confusion table, for one set of rows."""

    lines = []
    for impact in DIRECTED:
        judged = [row for row in rows if row.judge == impact]
        agreed = sum(row.label == impact for row in judged)
        lines.append(f"  {impact} precision: {share(agreed, len(judged))}")

    undirected = [row for row in rows if row.judge not in DIRECTED]
    directed = Counter(row.label for row in undirected if row.label in DIRECTED)
    lines.append(
        "  neutral or unclear that you gave a direction: "
        f"{share(sum(directed.values()), len(undirected))} "
        f"(support {directed[SUPPORT]}, weaken {directed[WEAKEN]})"
    )

    confusion = Counter((row.judge, row.label) for row in rows)
    lines.append("  rows: the judge; columns: your label")
    lines.append(
        "    " + " " * 8 + "".join(f"{label:>9}" for label in LABELS) + f"{'total':>9}"
    )
    for judge in LABELS:
        counts = [confusion[(judge, label)] for label in LABELS]
        lines.append(
            f"    {judge:>8}"
            + "".join(f"{count:>9}" for count in counts)
            + f"{sum(counts):>9}"
        )
    return lines


def score_lines(key: Mapping[str, Any], rows: Sequence[ScoredRow]) -> list[str]:
    drawn = ", ".join(
        f"{name} {key['drawn'][name]} of {key['population'][name]}" for name in STRATA
    )
    lines = [
        f"Judge sample {key['sample_id']}: {len(rows)} rows labelled.",
        f"Drawn from the oracle: {drawn}.",
        "Precision: of the rows the judge gave a direction, how many you gave",
        "the same one. Each judge row of the table is its own random sample,",
        "drawn at its own rate, so read the rows apart; do not add them up.",
        "The oracle was judged by this same judge, so recall against it rests",
        "on these counts (week-10.md §2.10).",
        "",
        f"All {len(key['settings']['assumption_ids'])} evaluation assumptions",
        *scope_lines(rows),
    ]
    for assumption_id in key["settings"]["assumption_ids"]:
        lines += [
            "",
            f"Assumption {assumption_id}",
            *scope_lines([row for row in rows if row.assumption_id == assumption_id]),
        ]
    return lines


def run_score(
    *,
    key_path: Path,
    sheet_path: Path | None = None,
    progress: Callable[[str], None] = print,
) -> list[ScoredRow]:
    if not key_path.exists():
        raise SampleRefusedError(f"{key_path} does not exist; draw the sample first.")
    key = json.loads(key_path.read_text(encoding="utf-8"))

    sheet_path = sheet_path or key_path.with_name(key["sheet"])
    sample_id, sheet_rows = read_sheet(sheet_path)
    if sample_id != key["sample_id"]:
        raise SampleRefusedError(
            f"{sheet_path} is sample {sample_id!r}; the key is for "
            f"{key['sample_id']!r}."
        )

    rows = match_labels(key["rows"], sheet_rows)
    for line in score_lines(key, rows):
        progress(line)
    return rows


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Draw the judge's manual sample from the oracle, or score it."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    draw = commands.add_parser("draw", help="Write the labelling sheet and its key.")
    score = commands.add_parser("score", help="Score the filled sheet.")
    for command in (draw, score):
        command.add_argument(
            "--snapshot",
            type=Path,
            help="The oracle snapshot; by default the one in outputs/eval.",
        )
    score.add_argument(
        "--sheet", type=Path, help="The filled sheet, if it was moved or copied."
    )
    args = parser.parse_args(argv)

    try:
        snapshot = args.snapshot or only_snapshot(EVAL_DIR)
        if args.command == "draw":
            with SessionLocal() as db:
                run_draw(db=db, snapshot_path=snapshot, registered=REGISTERED)
        else:
            run_score(key_path=sample_paths(snapshot)[1], sheet_path=args.sheet)
    except (SampleRefusedError, OracleRefusedError) as error:
        raise SystemExit(f"Refused: {error}") from None


if __name__ == "__main__":
    main()
