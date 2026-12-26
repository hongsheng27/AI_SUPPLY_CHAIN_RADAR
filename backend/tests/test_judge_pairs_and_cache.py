"""The judge's two cost rules (week-10.md §2.5): each (assumption, signal) pair is
paid for once, and the part of the prompt one assumption's calls share is
marked for caching.

Nothing here calls a model: providers are recording stand-ins.
"""

from collections.abc import Generator
from typing import Any

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from backend.app.ai.prompts.map_thesis_impact import (
    THESIS_IMPACT_CACHE_BOUNDARY,
    THESIS_IMPACT_PROMPT_TEMPLATE,
    build_thesis_impact_cache_prefix,
    build_thesis_impact_prompt,
)
from backend.app.ai.providers.claude_provider import CACHE_CONTROL, user_content
from backend.app.ai.providers.mock_provider import MockProvider
from backend.app.core.database import Base
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.extraction_run import ExtractionRun
from backend.app.models.source_document import SourceDocument
from backend.app.models.thesis import (
    InvestmentThesis,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.services.theses.evidence_state import existing_impact_ids
from backend.app.services.theses.judge import (
    build_assumption_context,
    map_signal_to_assumption,
)
from backend.scripts import map_thesis_impacts
from backend.scripts.seed_sample_thesis import THESIS_TITLE

TABLES = [
    SourceDocument.__table__,
    ExtractionRun.__table__,
    ExtractedSignal.__table__,
    InvestmentThesis.__table__,
    ThesisAssumption.__table__,
    ThesisImpact.__table__,
]

ASSUMPTION = {"description": "HBM supply stays short of demand.", "importance": "high"}


class RecordingProvider(MockProvider):
    """The mock's answers, with every call's prompt and cache prefix kept."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict[str, Any],
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict[str, Any]:
        self.calls.append({"prompt": prompt, "cache_prefix": cache_prefix})
        return super().generate_tool_input(
            prompt=prompt,
            tool=tool,
            tool_name=tool_name,
            cache_prefix=cache_prefix,
        )


@pytest.fixture
def engine() -> Generator[Engine, None, None]:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(bind=engine, tables=TABLES)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


def signal_context(summary: str) -> dict[str, str]:
    return {"summary": summary, "signal_type": "capacity_expansion"}


def prompt_for(assumption: dict[str, str], summary: str) -> str:
    return build_thesis_impact_prompt(
        thesis_title="AI capex",
        assumption=assumption,
        signal=signal_context(summary),
    )


def prefix_for(assumption: dict[str, str], template: str | None = None) -> str:
    return build_thesis_impact_cache_prefix(
        thesis_title="AI capex",
        assumption=assumption,
        template=template,
    )


def add_signal(db: Session, **columns: str) -> ExtractedSignal:
    if db.get(SourceDocument, 1) is None:
        db.add(SourceDocument(title="t", source_type="note", raw_text="x"))
        db.flush()
    run = ExtractionRun(
        source_document_id=1,
        model_provider="ClaudeProvider",
        model_name="m",
        status="success",
    )
    db.add(run)
    db.flush()
    signal = ExtractedSignal(
        source_document_id=1,
        extraction_run_id=run.id,
        signal_type=columns.pop("signal_type", "demand_increase"),
        sentiment="positive",
        summary="s",
        confidence_level="high",
        evidence_level="secondary",
        evidence_directness="direct",
        salience="high",
        time_horizon="medium_term",
        **columns,
    )
    db.add(signal)
    db.flush()
    return signal


def add_thesis(db: Session, title: str = "t") -> InvestmentThesis:
    thesis = InvestmentThesis(title=title)
    db.add(thesis)
    db.flush()
    return thesis


def add_assumption(
    db: Session, thesis: InvestmentThesis, description: str = "a"
) -> ThesisAssumption:
    assumption = ThesisAssumption(thesis_id=thesis.id, description=description)
    db.add(assumption)
    db.flush()
    return assumption


def judge(
    db: Session, thesis_id: int, assumption_id: int | None, signal_id: int
) -> int:
    impact = ThesisImpact(
        thesis_id=thesis_id,
        assumption_id=assumption_id,
        signal_id=signal_id,
        impact="support",
        impact_weight="medium",
    )
    db.add(impact)
    db.flush()
    return impact.id


# --- the cache prefix -----------------------------------------------------------


def test_the_prefix_is_the_prompt_up_to_the_signal() -> None:
    prompt = prompt_for(ASSUMPTION, "Hynix adds HBM lines.")
    prefix = prefix_for(ASSUMPTION)

    assert prompt.startswith(prefix)
    assert prompt[len(prefix) :].startswith(THESIS_IMPACT_CACHE_BOUNDARY)
    assert "AI capex" in prefix
    assert ASSUMPTION["description"] in prefix
    assert "Hynix" not in prefix


def test_one_assumption_shares_its_prefix_across_signals() -> None:
    prefix = prefix_for(ASSUMPTION)
    other = {"description": "Power limits data centres.", "importance": "medium"}

    assert prompt_for(ASSUMPTION, "Hynix adds HBM lines.").startswith(prefix)
    assert prompt_for(ASSUMPTION, "Micron sells out HBM.").startswith(prefix)
    assert prefix_for(other) != prefix
    assert not prompt_for(other, "Hynix adds HBM lines.").startswith(prefix)


def test_the_marker_inside_typed_text_does_not_move_the_cut() -> None:
    typed = {
        "description": f"HBM stays short{THESIS_IMPACT_CACHE_BOUNDARY}of demand.",
        "importance": "high",
    }

    prompt = prompt_for(typed, "Hynix adds HBM lines.")
    prefix = prefix_for(typed)

    assert prompt.startswith(prefix)
    assert "of demand." in prefix
    assert "Hynix" not in prefix


def test_a_template_without_the_marker_is_sent_uncached() -> None:
    template = "Judge {{ thesis_title }} {{ assumption_json }} {{ signal_json }}"

    assert prefix_for(ASSUMPTION, template) == ""


def test_a_head_that_needs_the_signal_is_sent_uncached() -> None:
    template = THESIS_IMPACT_PROMPT_TEMPLATE.replace(
        "  <thesis_title>", "  {{ signal_json }}\n  <thesis_title>"
    )

    assert prefix_for(ASSUMPTION, template) == ""


def test_a_marker_that_occurs_twice_is_refused() -> None:
    template = THESIS_IMPACT_PROMPT_TEMPLATE + THESIS_IMPACT_CACHE_BOUNDARY

    with pytest.raises(ValueError, match="2 times"):
        prefix_for(ASSUMPTION, template)


def test_the_claude_request_splits_at_the_prefix_and_reads_the_same() -> None:
    prompt = prompt_for(ASSUMPTION, "Hynix adds HBM lines.")

    blocks = user_content(prompt, prefix_for(ASSUMPTION))

    assert [block["text"] for block in blocks] == [
        prefix_for(ASSUMPTION),
        prompt[len(prefix_for(ASSUMPTION)) :],
    ]
    assert "".join(block["text"] for block in blocks) == prompt
    assert blocks[0]["cache_control"] == CACHE_CONTROL


def test_the_judge_call_passes_the_prefix(db: Session) -> None:
    thesis = add_thesis(db, "AI capex")
    assumption = add_assumption(db, thesis, "HBM supply stays short of demand.")
    signal = add_signal(db)
    provider = RecordingProvider()

    map_signal_to_assumption(
        thesis=thesis,
        assumption=assumption,
        signal=signal,
        provider=provider,
    )

    [call] = provider.calls
    assert call["cache_prefix"] == build_thesis_impact_cache_prefix(
        thesis_title="AI capex",
        assumption=build_assumption_context(assumption),
    )
    assert call["cache_prefix"]
    assert call["prompt"].startswith(call["cache_prefix"])


# --- pairs already judged -------------------------------------------------------


def test_a_thesis_judged_pairs_come_back_with_their_ids_in_one_query(
    engine: Engine, db: Session
) -> None:
    thesis = add_thesis(db)
    other_thesis = add_thesis(db)
    first = add_assumption(db, thesis)
    second = add_assumption(db, thesis)
    elsewhere = add_assumption(db, other_thesis)
    one = add_signal(db).id
    two = add_signal(db).id

    first_one = judge(db, thesis.id, first.id, one)
    second_one = judge(db, thesis.id, second.id, one)
    first_two = judge(db, thesis.id, first.id, two)
    judge(db, thesis.id, None, two)
    judge(db, other_thesis.id, elsewhere.id, two)

    statements: list[str] = []
    event.listen(
        engine,
        "before_cursor_execute",
        lambda *args: statements.append(args[2]),
    )

    pairs = existing_impact_ids(db, thesis.id)

    assert pairs == {
        (first.id, one): first_one,
        (second.id, one): second_one,
        (first.id, two): first_two,
    }
    assert len(statements) == 1


def test_a_pair_stored_twice_returns_its_first_judgment(db: Session) -> None:
    thesis = add_thesis(db)
    assumption = add_assumption(db, thesis)
    signal_id = add_signal(db).id

    first = judge(db, thesis.id, assumption.id, signal_id)
    judge(db, thesis.id, assumption.id, signal_id)

    assert existing_impact_ids(db, thesis.id) == {(assumption.id, signal_id): first}


def test_a_thesis_with_no_judgments_has_no_pairs(db: Session) -> None:
    assert existing_impact_ids(db, add_thesis(db).id) == {}


# --- the existing script uses the same rule -------------------------------------


def test_the_script_skips_a_judged_pair_without_calling_the_provider(
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with Session(engine) as db, db.begin():
        thesis = add_thesis(db, THESIS_TITLE)
        add_assumption(db, thesis, map_thesis_impacts.ASSUMPTION_DESCRIPTION)
        add_signal(
            db,
            company="TSMC",
            supply_chain_node="CoWoS / Advanced Packaging",
            signal_type="capacity_expansion",
        )

    provider = RecordingProvider()
    monkeypatch.setattr(map_thesis_impacts, "SessionLocal", sessionmaker(engine))
    monkeypatch.setattr(map_thesis_impacts, "build_llm_provider", lambda: provider)

    map_thesis_impacts.main()
    map_thesis_impacts.main()

    output = capsys.readouterr().out
    assert "Created ThesisImpact id=1" in output
    assert "Skipped existing ThesisImpact id=1" in output
    assert len(provider.calls) == 1
