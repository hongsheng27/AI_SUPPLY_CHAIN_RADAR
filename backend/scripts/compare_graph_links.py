"""Do the links added in week 12 find more evidence?
(docs/learning/week-12-registration.md)

Eight assumptions, written after the links were chosen, each get 80 signals three
ways: the closest in meaning, retrieval_v2 on the graph as it was (9 links between
nodes), and retrieval_v2 on the graph as it is now (41). The product's judge reads
every chosen pair once, and each way is scored by how many of its pairs the judge
calls support or weaken. The registration fixes the assumptions, the links and the
rule; this script refuses to run when the links or the judge's settings differ.

    plan          choose the pairs, print how many and what they may cost, and
                  write them to the snapshot's header
    judge         judge what is owed, until done or the cost limit is reached
    score         the counts and the registered rule
    sheet         draw the rows a person labels without seeing the verdict or
                  which way found them, and write the key to a file of its own
    score-sheet   read the labels: does a lead survive them?

It wants a copy of the database that still has the 9 links, and refuses the real
ones. The new links are seeded inside a transaction that is rolled back, so even
the copy does not change. Judgments go to files under outputs/eval (git-ignored:
they can quote the documents).
"""

import argparse
import hashlib
import json
import random
import threading
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.ai.providers.base import LLMProvider
from backend.app.ai.providers.factory import build_llm_provider
from backend.app.core.database import SessionLocal
from backend.app.models import (
    ExtractedSignal,
    InvestmentThesis,
    SupplyChainNode,
    SupplyChainNodeRelation,
    ThesisAssumption,
)
from backend.app.rag.embeddings import EmbeddingProvider, build_embedding_provider
from backend.app.schemas.thesis import ThesisImpactType
from backend.app.services.common.run_trace import trace_folder
from backend.app.services.graph.entity_resolution import (
    CompanyResolver,
    detect_companies_in_text,
)
from backend.app.services.theses.candidate_generation import (
    CANDIDATE_CAP,
    RetrievalV2Strategy,
    SignalEmbeddingCache,
    load_signal_pool,
    semantic_scores,
)
from backend.app.services.theses.evidence_mapping_service import (
    judge_prompt_version_id,
    repo_path,
    stored_path,
)
from backend.app.services.theses.judge import build_signal_context
from backend.scripts.build_oracle import (
    DEFAULT_MAX_FAILURES,
    DEFAULT_WORKERS,
    EVAL_DIR,
    REGISTERED,
    OracleJob,
    Pair,
    SharedTrace,
    SnapshotWriter,
    cut_unfinished_line,
    judge_owed_pairs,
    read_snapshot,
    utc_now,
)
from backend.scripts.judge_sample import (
    LABELS,
    SAMPLE_LINE,
    judge_rules,
    match_labels,
    one_line,
    read_sheet,
)
from backend.scripts.seed_supply_chain_graph import RELATIONS, seed_supply_chain_graph

REGISTRATION = "docs/learning/week-12-registration.md"
SNAPSHOT = EVAL_DIR / "graph-links-test.jsonl"
SHEET = EVAL_DIR / "graph-links-test-sheet.md"
KEY = EVAL_DIR / "graph-links-test-sheet.key.json"
REAL_DATABASES = frozenset({"ai_radar", "ai_radar_en", "ai_radar_dev"})

OLD_LINK_COUNT = 9
# sha256 of the registered list of links, from links_hash().
LINKS_SHA256 = "45b47171be2eafaa3ca52c9cb7217896a749b0f5121b314840243486d6372a44"

# The exhaustive run's price: $0.99 for 3,156 pairs, same model and prompt.
COST_PER_PAIR_USD = 0.99 / 3156
COST_LIMIT_USD = 0.45

MEANING = "meaning"
OLD_LINKS = "links_9"
NEW_LINKS = "links_41"
METHODS = (MEANING, OLD_LINKS, NEW_LINKS)

DIRECTED = frozenset({ThesisImpactType.SUPPORT.value, ThesisImpactType.WEAKEN.value})

SEED = 20261228
# Group on the sheet, and how many rows it gives.
ONLY_NEW = "only_links_41"
ONLY_MEANING = "only_meaning"
NO_DIRECTION = "no_direction"
SHEET_GROUPS = {ONLY_NEW: 15, ONLY_MEANING: 15, NO_DIRECTION: 10}

TITLES = {
    1: "Cloud spending reaches the server makers",
    2: "Leading-edge wafers and HBM set the pace",
}


@dataclass(frozen=True)
class Registered:
    """An assumption, the thesis it belongs to and the node it is about."""

    id: int
    thesis_id: int
    node: str
    description: str
    chinese: str


ASSUMPTIONS = (
    Registered(
        1,
        1,
        "CSP Capex",
        "The largest cloud providers raise AI capital spending again in 2027.",
        "最大的幾家雲端公司，2027 年會再增加 AI 資本支出。",
    ),
    Registered(
        2,
        1,
        "AI Server ODM",
        "Taiwanese makers' AI server rack shipments keep growing through 2027.",
        "台灣廠商的 AI 伺服器機櫃出貨量，到 2027 年會持續成長。",
    ),
    Registered(
        3,
        1,
        "AI Server ODM",
        "Part shortages, not weak orders, limit AI server shipments in 2026.",
        "2026 年限制 AI 伺服器出貨的是缺零件，不是訂單變弱。",
    ),
    Registered(
        4,
        1,
        "Data Center Optical Interconnect",
        "Data-center orders for optical parts exceed supply through 2027.",
        "資料中心對光通訊零件的訂單，到 2027 年都會超過供給。",
    ),
    Registered(
        5,
        2,
        "Advanced Node",
        "Leading-edge wafer capacity stays short of AI chip demand through 2027.",
        "先進製程的產能，到 2027 年都不夠 AI 晶片用。",
    ),
    Registered(
        6,
        2,
        "HBM",
        "Each new AI accelerator generation uses more HBM than the last.",
        "每一代新的 AI 加速器，用的 HBM 都比上一代多。",
    ),
    Registered(
        7,
        2,
        "AI Chip Demand",
        "Cloud providers' own chips take a larger share of AI chip shipments in "
        "2026 and 2027.",
        "2026 和 2027 年，雲端公司自研晶片占 AI 晶片出貨的比例會上升。",
    ),
    Registered(
        8,
        2,
        "Semiconductor & Advanced Packaging Equipment",
        "Orders for chip-making and packaging tools keep rising through 2027.",
        "晶片製造和封裝設備的訂單，到 2027 年會持續增加。",
    ),
)

# assumption id -> method -> the signals it hands the judge
Plan = dict[int, dict[str, list[int]]]


class TestRefusedError(Exception):
    """The test cannot go on as asked; nothing was called."""

    __test__ = False


def links_hash(relations: Iterable[tuple[str, str, str]] = RELATIONS) -> str:
    text = json.dumps(sorted(relations), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- plan -----------------------------------------------------------------------


class QueriesOnce(EmbeddingProvider):
    """Embeds the assumptions in one request, then answers from memory: the
    three ways ask for the same vectors, and the free tier counts requests."""

    def __init__(self, provider: EmbeddingProvider, queries: list[str]) -> None:
        # What stored signal vectors are filed under.
        self.model = getattr(provider, "model", None) or type(provider).__name__
        self.vectors = dict(
            zip(
                queries,
                provider.embed_texts(queries, input_type="query"),
                strict=True,
            )
        )

    def embed_text(self, text: str, *, input_type: Any = None) -> list[float]:
        return self.vectors[text]


def closest(scores: Mapping[int, float], count: int) -> list[int]:
    """The best scores first; the lower id wins a tie, so the order repeats."""

    return sorted(scores, key=lambda signal_id: (-scores[signal_id], signal_id))[:count]


def filled(chosen: Sequence[int], scores: Mapping[int, float], count: int) -> list[int]:
    """The chosen signals, and the closest others until there are `count`, so
    every way hands the judge the same number of pairs."""

    taken = set(chosen)
    extra = [
        signal_id
        for signal_id in closest(scores, len(scores))
        if signal_id not in taken
    ]
    return [*chosen, *extra[: count - len(chosen)]]


def theses_and_assumptions(
    db: Session,
) -> tuple[dict[int, InvestmentThesis], list[ThesisAssumption]]:
    """The registered rows, in memory only: they are never added to a session."""

    node_ids = dict(db.execute(select(SupplyChainNode.name, SupplyChainNode.id)).all())
    theses = {
        thesis_id: InvestmentThesis(id=thesis_id, title=title)
        for thesis_id, title in TITLES.items()
    }
    assumptions = [
        ThesisAssumption(
            id=item.id,
            thesis_id=item.thesis_id,
            description=item.description,
            related_node_id=node_ids[item.node],
            importance="high",
        )
        for item in ASSUMPTIONS
    ]
    return theses, assumptions


def choose_pairs(db: Session, provider: EmbeddingProvider) -> Plan:
    """What each way hands the judge. Seeds the new links and rolls them back."""

    theses, assumptions = theses_and_assumptions(db)
    pool = load_signal_pool(db)
    cache = SignalEmbeddingCache(
        QueriesOnce(provider, [item.description for item in assumptions]), db=db
    )

    def with_graph() -> dict[int, list[int]]:
        resolver = CompanyResolver(db)
        named = [
            item.id
            for item in assumptions
            if detect_companies_in_text(resolver, item.description)
        ]
        if named:
            raise TestRefusedError(f"Assumptions {named} name a company.")
        strategy = RetrievalV2Strategy(resolver=resolver, embeddings=cache)
        return {
            item.id: [
                candidate.signal_id
                for candidate in strategy.generate(
                    db=db, thesis=theses[item.thesis_id], assumption=item, pool=pool
                ).candidates
            ]
            for item in assumptions
        }

    def link_count() -> int:
        return db.scalar(select(func.count(SupplyChainNodeRelation.id))) or 0

    try:
        if link_count() != OLD_LINK_COUNT:
            raise TestRefusedError(
                f"The copy has {link_count()} links between nodes, not the "
                f"{OLD_LINK_COUNT} of before week 12."
            )
        before = with_graph()
        seed_supply_chain_graph(db)
        if link_count() != len(RELATIONS):
            raise TestRefusedError("The seed did not leave the registered links.")
        after = with_graph()
    finally:
        db.rollback()

    plan: Plan = {}
    for item in assumptions:
        scores = semantic_scores(cache=cache, query=item.description, pool=pool)
        plan[item.id] = {
            MEANING: closest(scores, CANDIDATE_CAP),
            OLD_LINKS: filled(before[item.id], scores, CANDIDATE_CAP),
            NEW_LINKS: filled(after[item.id], scores, CANDIDATE_CAP),
        }
    return plan


def planned_pairs(plan: Plan) -> list[Pair]:
    """Every pair some way chose, once, the assumptions taking turns."""

    columns = [
        [
            (assumption_id, signal_id)
            for signal_id in sorted(set().union(*ways.values()))
        ]
        for assumption_id, ways in plan.items()
    ]
    longest = max(map(len, columns), default=0)
    return [column[i] for i in range(longest) for column in columns if i < len(column)]


def judge_settings(db: Session, provider: LLMProvider) -> dict[str, Any]:
    return {
        "database": db.get_bind().url.database,
        "model": getattr(provider, "model", None) or type(provider).__name__,
        "thinking_budget": getattr(provider, "thinking_budget", None),
        "prompt_version_id": judge_prompt_version_id(db),
        "signal_pool_fingerprint": list(load_signal_pool(db).fingerprint),
        "links_sha256": links_hash(),
    }


def check_settings(settings: Mapping[str, Any]) -> None:
    """The judge, the signals and the links are the registered ones."""

    if settings["database"] in REAL_DATABASES:
        raise TestRefusedError(
            f"{settings['database']} is a real database. Use a copy with another name."
        )
    expected = {
        "model": REGISTERED.model,
        "thinking_budget": REGISTERED.thinking_budget,
        "prompt_version_id": REGISTERED.prompt_version_id,
        "signal_pool_fingerprint": list(REGISTERED.signal_pool_fingerprint),
        "links_sha256": LINKS_SHA256,
    }
    changed = [
        f"{name}: {value!r} registered, {settings[name]!r} now"
        for name, value in expected.items()
        if settings[name] != value
    ]
    if changed:
        raise TestRefusedError(
            f"Not as registered ({REGISTRATION}): " + "; ".join(changed)
        )


def run_plan(db: Session, snapshot: Path) -> None:
    if snapshot.exists():
        raise TestRefusedError(f"{snapshot} exists. A plan is made once.")

    settings = judge_settings(db, build_llm_provider())
    check_settings(settings)
    plan = choose_pairs(db, build_embedding_provider())
    pairs = planned_pairs(plan)
    estimate = len(pairs) * COST_PER_PAIR_USD

    for item in ASSUMPTIONS:
        ways = {name: set(ids) for name, ids in plan[item.id].items()}
        print(
            f"assumption {item.id}: {len(set().union(*ways.values()))} pairs; "
            f"not in meaning: links_9 {len(ways[OLD_LINKS] - ways[MEANING])}, "
            f"links_41 {len(ways[NEW_LINKS] - ways[MEANING])}; "
            f"links_41 not in links_9 {len(ways[NEW_LINKS] - ways[OLD_LINKS])}"
        )
    print(f"{len(pairs)} pairs, about ${estimate:.2f}; the limit is ${COST_LIMIT_USD}")
    if estimate > COST_LIMIT_USD:
        raise TestRefusedError("The estimate is over the limit; nothing is written.")

    trace = trace_folder(settings["database"]) / f"{snapshot.stem}.jsonl"
    SnapshotWriter(snapshot).write(
        {
            "kind": "header",
            "settings": settings,
            "registration": REGISTRATION,
            "pairs": len(pairs),
            "plan": plan,
            "trace_file": repo_path(trace),
            "created_at": utc_now(),
        }
    )


# --- judge ----------------------------------------------------------------------


class PricedTrace(SharedTrace):
    """Adds up what the calls cost. A call without a price stops the run too:
    a limit that cannot see a cost is no limit."""

    def __init__(self, path: Path, **kwargs: Any) -> None:
        super().__init__(path, **kwargs)
        self.spent = 0.0
        self.unpriced = 0
        self._sum_lock = threading.Lock()
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                self.add(json.loads(line))

    def add(self, fields: Mapping[str, Any]) -> None:
        cost = fields.get("est_cost_usd")
        with self._sum_lock:
            self.spent += cost or 0.0
            self.unpriced += cost is None and fields.get("ok") is True

    def record(self, event: str, **fields: Any) -> str:
        self.add(fields)
        return super().record(event, **fields)


def within_limit(
    pairs: Iterable[Pair], trace: PricedTrace, limit: float = COST_LIMIT_USD
) -> Iterator[Pair]:
    for pair in pairs:
        if trace.unpriced or trace.spent >= limit:
            return
        yield pair


def read_plan(snapshot: Path) -> tuple[dict[str, Any], Plan]:
    header = read_snapshot(snapshot).header
    if header is None:
        raise TestRefusedError(f"{snapshot} has no plan yet.")
    return header, {int(key): ways for key, ways in header["plan"].items()}


def owed(snapshot: Path) -> list[Pair]:
    _, plan = read_plan(snapshot)
    judged = read_snapshot(snapshot).judgments
    return [pair for pair in planned_pairs(plan) if pair not in judged]


def run_judge(
    db: Session,
    snapshot: Path,
    provider_factory: Callable[[], LLMProvider] = build_llm_provider,
) -> None:
    header, _ = read_plan(snapshot)
    settings = judge_settings(db, provider_factory())
    check_settings(settings)
    if settings != header["settings"]:
        raise TestRefusedError("The plan was made under other settings.")

    theses, assumptions = theses_and_assumptions(db)
    pool = load_signal_pool(db)
    signals = tuple(
        db.scalars(
            select(ExtractedSignal).where(
                ExtractedSignal.id.in_([signal.id for signal in pool.signals])
            )
        )
    )
    for signal in signals:
        db.expunge(signal)

    cut_unfinished_line(snapshot)
    trace = PricedTrace(stored_path(header["trace_file"]), trace_id=snapshot.stem)
    left = owed(snapshot)
    for thesis_id, thesis in theses.items():
        mine = tuple(item for item in assumptions if item.thesis_id == thesis_id)
        ids = {item.id for item in mine}
        tally = judge_owed_pairs(
            job=OracleJob(thesis, mine, signals, pool.fingerprint),
            pairs=within_limit((pair for pair in left if pair[0] in ids), trace),
            provider_factory=provider_factory,
            workers=DEFAULT_WORKERS,
            max_failures=DEFAULT_MAX_FAILURES,
            writer=SnapshotWriter(snapshot),
            trace=trace,
            prompt_version_id=settings["prompt_version_id"],
        )
        print(f"thesis {thesis_id}: {tally.judged} judged, {tally.failed} failed")
        if tally.stopped:
            print(tally.stopped)
            break
    print(f"${trace.spent:.3f} so far; {len(owed(snapshot))} pairs owed")


# --- score ----------------------------------------------------------------------


def rule(ours: Sequence[int], theirs: Sequence[int]) -> str:
    """The registered rule, on the pairs each way holds that point either way."""

    total, other = sum(ours), sum(theirs)
    if total <= other:
        return "lost"

    leads = [mine - yours for mine, yours in zip(ours, theirs, strict=True)]
    best = leads.index(max(leads))
    passed = (
        # At least 10% more, in whole numbers so that rounding cannot decide it.
        total * 10 >= other * 11
        and sum(lead > 0 for lead in leads) >= 5
        and total - ours[best] > other - theirs[best]
    )
    return "passed" if passed else "unclear"


def impacts(snapshot: Path) -> dict[Pair, str]:
    left = owed(snapshot)
    if left:
        raise TestRefusedError(f"{len(left)} pairs have no judgment yet.")
    judgments = read_snapshot(snapshot).judgments
    return {pair: record["impact"] for pair, record in judgments.items()}


def directed_counts(plan: Plan, verdicts: Mapping[Pair, str]) -> dict[str, list[int]]:
    return {
        method: [
            sum(verdicts[assumption_id, signal] in DIRECTED for signal in ways[method])
            for assumption_id, ways in plan.items()
        ]
        for method in METHODS
    }


def run_score(snapshot: Path) -> None:
    _, plan = read_plan(snapshot)
    verdicts = impacts(snapshot)
    counts = directed_counts(plan, verdicts)

    print("Pairs called support or weaken, of 80 for each assumption")
    print("assumption" + "".join(f"{method:>10}" for method in METHODS))
    for index, assumption_id in enumerate(plan):
        row = "".join(f"{counts[method][index]:>10}" for method in METHODS)
        print(f"{assumption_id:>10}{row}")
    print("     total" + "".join(f"{sum(counts[method]):>10}" for method in METHODS))
    for method in METHODS:
        weaken = sum(
            verdicts[assumption_id, signal] == ThesisImpactType.WEAKEN.value
            for assumption_id, ways in plan.items()
            for signal in ways[method]
        )
        print(f"weaken in {method}: {weaken}")
    print(f"links_41 against meaning: {rule(counts[NEW_LINKS], counts[MEANING])}")
    print(f"links_41 against links_9: {rule(counts[NEW_LINKS], counts[OLD_LINKS])}")


# --- sheet ----------------------------------------------------------------------


def sheet_groups(plan: Plan, verdicts: Mapping[Pair, str]) -> dict[str, list[Pair]]:
    """Every pair the sheet can draw, by why it is there."""

    groups: dict[str, list[Pair]] = {name: [] for name in SHEET_GROUPS}
    for pair in sorted(planned_pairs(plan)):
        ways = plan[pair[0]]
        new, meaning = pair[1] in ways[NEW_LINKS], pair[1] in ways[MEANING]
        if verdicts[pair] not in DIRECTED:
            groups[NO_DIRECTION].append(pair)
        elif new and not meaning:
            groups[ONLY_NEW].append(pair)
        elif meaning and not new:
            groups[ONLY_MEANING].append(pair)
    return groups


def draw_rows(
    groups: Mapping[str, Sequence[Pair]], verdicts: Mapping[Pair, str]
) -> list[dict[str, Any]]:
    """The registered number of each group, all of a smaller one, shuffled."""

    rng = random.Random(SEED)
    drawn = [
        (name, pair)
        for name, count in SHEET_GROUPS.items()
        for pair in rng.sample(groups[name], min(count, len(groups[name])))
    ]
    rng.shuffle(drawn)
    return [
        {
            "row": number,
            "assumption_id": pair[0],
            "signal_id": pair[1],
            "group": name,
            "impact": verdicts[pair],
        }
        for number, (name, pair) in enumerate(drawn, start=1)
    ]


def render_sheet(
    sample_id: str,
    rows: Sequence[Mapping[str, Any]],
    signals: Mapping[int, ExtractedSignal],
) -> str:
    """What the judge saw on each row, and nothing about its answer or origin."""

    registered = {item.id: item for item in ASSUMPTIONS}
    lines = [
        "# 盲標表 / Blind labelling sheet",
        "",
        f"{SAMPLE_LINE}{sample_id}",
        "",
        f"共 {len(rows)} 列。每一列只問一件事：**這一則訊號，對這一條假設有什麼影響？**",
        "",
        "1. 讀假設，再讀訊號的 summary 和 evidence_text。",
        "2. 在 `label:` 後面寫一個英文字：",
        "   - `support`：訊號支持這條假設。",
        "   - `weaken`：訊號和這條假設相反，或明顯讓它變弱。",
        "   - `neutral`：有關，但沒有明顯支持或削弱；只是背景也算。",
        "   - `unclear`：資訊不夠，看不出方向。",
        "3. 只看這一列寫的內容，不要用你自己知道的事，也不用查資料。",
        "4. 沒提到證據不等於 `weaken`。",
        "5. `note:` 可以不寫。不要改 `## Row` 開頭的那幾行。",
        "",
        "答案在另一個檔案。全部標完之前請不要打開。",
        "",
        f"There are {len(rows)} rows. Each asks one thing: **what does this one "
        + "signal do to this one assumption?**",
        "",
        "1. Read the assumption, then the signal's summary and evidence_text.",
        "2. Write one word after `label:`: `support`, `weaken`, `neutral` or `unclear`.",
        "3. Use only what the row says. Do not add what you know or look anything up.",
        "4. `note:` is optional. Leave the lines that start with `## Row` as they are.",
        "",
        "The answers are in another file. Please do not open it before you finish.",
        "",
        "The judge had these definitions and rules:",
        "",
        *judge_rules(),
    ]
    for row in rows:
        assumption = registered[row["assumption_id"]]
        signal = build_signal_context(signals[row["signal_id"]])
        lines += [
            "",
            "---",
            "",
            f"## Row {row['row']:02d} (assumption {assumption.id}, "
            + f"signal {row['signal_id']})",
            "",
            f"**{assumption.description}**",
            "",
            assumption.chinese,
            "",
            f"thesis: {TITLES[assumption.thesis_id]}",
            "",
            *(f"- {name}: {one_line(value)}" for name, value in signal.items()),
            "",
            "label:",
            "note:",
        ]
    return "\n".join(lines) + "\n"


def run_sheet(db: Session, snapshot: Path, sheet: Path, key: Path) -> None:
    for path in (sheet, key):
        if path.exists():
            raise TestRefusedError(f"{path} exists. A sheet is drawn once.")

    _, plan = read_plan(snapshot)
    verdicts = impacts(snapshot)
    groups = sheet_groups(plan, verdicts)
    rows = draw_rows(groups, verdicts)
    signals = {
        signal.id: signal
        for signal in db.scalars(
            select(ExtractedSignal).where(
                ExtractedSignal.id.in_({row["signal_id"] for row in rows})
            )
        )
    }
    sample_id = f"{snapshot.stem} seed {SEED}"
    with sheet.open("x", encoding="utf-8") as file:
        file.write(render_sheet(sample_id, rows, signals))
    with key.open("x", encoding="utf-8") as file:
        population = {name: len(pairs) for name, pairs in groups.items()}
        json.dump(
            {"sample_id": sample_id, "population": population, "rows": rows},
            file,
            indent=2,
        )
    print(f"{len(rows)} rows: {repo_path(sheet)}")
    print(f"answers, to open after labelling: {repo_path(key)}")


def weighted_lead(
    population: Mapping[str, int], agreed: Mapping[str, tuple[int, int]]
) -> float:
    """The new links' lead over meaning, with each side counted only as far as
    the person agrees with it. Pairs both ways found cancel out.

    agreed holds, per group, the rows the person gave the judge's direction and
    the rows drawn.
    """

    def believed(group: str) -> float:
        hits, drawn = agreed[group]
        return population[group] * hits / drawn if drawn else 0.0

    return believed(ONLY_NEW) - believed(ONLY_MEANING)


def run_score_sheet(sheet: Path, key_path: Path) -> None:
    key = json.loads(key_path.read_text(encoding="utf-8"))
    sample_id, sheet_rows = read_sheet(sheet)
    if sample_id != key["sample_id"]:
        raise TestRefusedError("The sheet and the key are from two samples.")

    scored = {row.row: row for row in match_labels(key["rows"], sheet_rows)}
    agreed = {}
    for group in SHEET_GROUPS:
        mine = [scored[row["row"]] for row in key["rows"] if row["group"] == group]
        # A row without a direction agrees when the person gave none either.
        hits = sum(
            row.label == row.judge
            if row.judge in DIRECTED
            else row.label not in DIRECTED
            for row in mine
        )
        agreed[group] = (hits, len(mine))
        labels = {label: sum(row.label == label for row in mine) for label in LABELS}
        print(f"{group}: agreed {hits} of {len(mine)}; labels {labels}")

    lead = weighted_lead(key["population"], agreed)
    print(f"weighted lead of links_41 over meaning: {lead:.1f} pairs")
    print("the lead holds" if lead > 0 else "the lead is gone: not confirmed")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Test week 12's links.")
    parser.add_argument(
        "command", choices=("plan", "judge", "score", "sheet", "score-sheet")
    )
    command = parser.parse_args(argv).command

    try:
        if command == "score":
            run_score(SNAPSHOT)
        elif command == "score-sheet":
            run_score_sheet(SHEET, KEY)
        else:
            with SessionLocal() as db:
                if command == "plan":
                    run_plan(db, SNAPSHOT)
                elif command == "judge":
                    run_judge(db, SNAPSHOT)
                else:
                    run_sheet(db, SNAPSHOT, SHEET, KEY)
    except TestRefusedError as error:
        raise SystemExit(f"Refused: {error}") from None


if __name__ == "__main__":
    main()
