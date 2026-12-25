"""Each prompt keeps its label next to its text, and one command records them all."""

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base
from backend.app.models.prompt_version import PromptVersion
from backend.scripts import register_prompt_version
from backend.scripts.register_prompt_version import TEMPLATES, digest

# The digest of every text a label has stood for. Only add lines here. A changed
# prompt gets a new label and a new line; an old line never changes, because
# finished runs name the label to say which text they used.
LABELLED_TEXTS = {
    ("signal_extraction", "v1.9-en"): "d7f952ca86dc",
    ("document_segmentation", "v1"): "2fb514ab8768",
    ("document_segmentation", "v2-en"): "f9b0fcf5dfbf",
    ("thesis_decomposition", "v1"): "93370dbe2090",
    ("thesis_impact", "v1-en"): "64fba8b47d90",
    ("candidate_selection", "v1-en"): "65edd46f0095",
    ("thesis_agent", "v1"): "d2e09c406d60",
}


@pytest.fixture
def sessions(monkeypatch: pytest.MonkeyPatch) -> sessionmaker[Session]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine)
    monkeypatch.setattr(register_prompt_version, "SessionLocal", sessions)

    return sessions


def run_command(monkeypatch: pytest.MonkeyPatch, *arguments: str) -> None:
    monkeypatch.setattr("sys.argv", ["register_prompt_version", *arguments])
    register_prompt_version.main()


def recorded_labels(sessions: sessionmaker[Session]) -> list[tuple[str, str]]:
    with sessions() as db:
        rows = db.scalars(select(PromptVersion).order_by(PromptVersion.id)).all()

        return [(row.task_type, row.version) for row in rows]


@pytest.mark.parametrize("task", TEMPLATES)
def test_a_changed_prompt_needs_a_new_label(task: str) -> None:
    prompt = TEMPLATES[task]

    assert LABELLED_TEXTS.get((task, prompt.version)) == digest(prompt.text), (
        f"The {task} prompt is not the text that {prompt.version!r} stands for. "
        "Give the changed text a new label, then add its digest to LABELLED_TEXTS."
    )


def test_all_records_every_prompt_with_its_own_label(
    sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    run_command(monkeypatch, "--all")

    assert recorded_labels(sessions) == [
        (task, prompt.version) for task, prompt in TEMPLATES.items()
    ]
    with sessions() as db:
        for row in db.scalars(select(PromptVersion)):
            assert row.prompt_text == TEMPLATES[row.task_type].text


def test_all_can_be_repeated(
    sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    run_command(monkeypatch, "--all")
    first = recorded_labels(sessions)

    run_command(monkeypatch, "--all")

    assert recorded_labels(sessions) == first


def test_all_records_nothing_when_a_label_holds_another_text(
    sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    # The last prompt, so that the ones before it have been added by then.
    task, prompt = list(TEMPLATES.items())[-1]
    with sessions() as db:
        db.add(
            PromptVersion(
                name=prompt.name,
                task_type=task,
                version=prompt.version,
                prompt_text=prompt.text + " ",
            )
        )
        db.commit()

    with pytest.raises(SystemExit, match="different text"):
        run_command(monkeypatch, "--all")

    assert recorded_labels(sessions) == [(task, prompt.version)]


def test_one_prompt_can_be_recorded_under_a_given_label(
    sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    run_command(monkeypatch, "--task", "signal_extraction", "--version", "trial")

    assert recorded_labels(sessions) == [("signal_extraction", "trial")]

    with pytest.raises(SystemExit, match="already recorded as"):
        run_command(monkeypatch, "--task", "signal_extraction", "--version", "other")


def test_check_reports_a_prompt_that_is_not_recorded(
    sessions: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as missing:
        run_command(monkeypatch, "--check")

    assert missing.value.code == 1
    assert capsys.readouterr().out.count("NOT RECORDED") == len(TEMPLATES)

    run_command(monkeypatch, "--all")

    with pytest.raises(SystemExit) as complete:
        run_command(monkeypatch, "--check")

    assert complete.value.code == 0
