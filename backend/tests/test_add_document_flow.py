"""A document added from the page: segmented first, then extracted, in one request."""

import threading
from collections.abc import Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.ai.prompts.segment_document import SEGMENT_DOCUMENT_TOOL_NAME
from backend.app.ai.providers.base import LLMProvider, ProviderUnavailableError
from backend.app.ai.providers.mock_provider import MockProvider
from backend.app.api.dependencies import get_db, get_llm_provider
from backend.app.core.database import Base
from backend.app.main import app
from backend.app.models import (
    DocumentSegment,
    ExtractedSignal,
    ExtractionRun,
    SourceDocument,
)
from backend.app.services.signals.batch_extraction_service import (
    run_batch_source_extraction,
)
from backend.app.services.signals.extraction_run_service import (
    ExtractionRunFailedError,
    run_source_extraction,
)
from backend.scripts.register_prompt_version import TEMPLATES, record_prompt

BARRIER_TIMEOUT_SECONDS = 5

PARTS = [
    "Packaging capacity stays short of demand.",
    "Memory makers move their lines to HBM.",
    "Packaging capacity is short, and more of it is ordered.",
    "Substrates grow larger with each generation.",
]
TEXT = "\n\n".join(PARTS)


def signal(node: str, signal_type: str, evidence: str) -> dict[str, Any]:
    return {
        "company": None,
        "supply_chain_node": node,
        "signal_type": signal_type,
        "summary": f"From: {evidence}",
        "evidence_text": evidence,
    }


# What the fake model finds in each part. The first and third are the same signal, so
# which part keeps it shows that the parts are read in document order.
SIGNALS = [
    [signal("CoWoS / Advanced Packaging", "capacity_constraint", PARTS[0])],
    [signal("HBM", "capacity_expansion", PARTS[1])],
    [signal("CoWoS / Advanced Packaging", "capacity_constraint", PARTS[2])],
    [
        signal("ABF Substrate", "technology_transition", PARTS[3]),
        signal("ABF Substrate", "demand_increase", "A sentence that is not there."),
    ],
]


class FakeModel(LLMProvider):
    """Divides TEXT into its four parts and answers each with its signals.

    Every extraction call reports tokens of its own, so a total shows which calls
    were counted. The lists are shared by the copies for_thread makes.
    """

    model = "fake-model"

    def __init__(self, anchors: list[str] | None = None) -> None:
        self.anchors = [part[:20] for part in PARTS] if anchors is None else anchors
        self.segmentation_calls: list[str] = []
        self.sent: list[int] = []

    def generate_tool_input(
        self, *, prompt: str, tool_name: str, **_: Any
    ) -> dict[str, Any]:
        if tool_name == SEGMENT_DOCUMENT_TOOL_NAME:
            self.segmentation_calls.append(prompt)
            return {"segments": [{"anchor": a, "subject": None} for a in self.anchors]}

        part = next(i for i, text in enumerate(PARTS) if text in prompt)
        self.sent.append(part)
        self.last_usage = {"input_tokens": 10**part, "output_tokens": 2 * 10**part}

        return self.extract(part)

    def extract(self, part: int) -> dict[str, Any]:
        return {"signals": SIGNALS[part]}


class ReversedModel(FakeModel):
    """Answers only when all four calls are out, the last part first."""

    def __init__(self) -> None:
        super().__init__()
        self.all_out = threading.Barrier(len(PARTS), timeout=BARRIER_TIMEOUT_SECONDS)
        self.answered = [threading.Event() for _ in PARTS]

    def extract(self, part: int) -> dict[str, Any]:
        self.all_out.wait()
        if part + 1 < len(PARTS):
            assert self.answered[part + 1].wait(BARRIER_TIMEOUT_SECONDS)
        self.answered[part].set()

        return super().extract(part)


class FailingModel(FakeModel):
    """Fails on the first part every time it is asked."""

    def extract(self, part: int) -> dict[str, Any]:
        if part == 0:
            raise RuntimeError("The answer was cut off.")

        return super().extract(part)


@pytest.fixture
def engine() -> Generator[Engine]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Generator[Session]:
    with Session(engine) as db:
        for task, prompt in TEMPLATES.items():
            record_prompt(db, task, prompt.version)
        db.commit()
        yield db


def add_document(db: Session, text: str = TEXT) -> SourceDocument:
    source = SourceDocument(title="Added", source_type="industry_report", raw_text=text)
    db.add(source)
    db.commit()

    return source


def stored_segments(db: Session, source: SourceDocument) -> list[DocumentSegment]:
    return list(
        db.scalars(
            select(DocumentSegment)
            .where(DocumentSegment.source_document_id == source.id)
            .order_by(DocumentSegment.segmentation_version, DocumentSegment.segment_index)
        )
    )


def stored_signals(db: Session, source: SourceDocument) -> list[tuple[int, str, str]]:
    """Each stored signal with the index of the segment it came from."""

    rows = db.execute(
        select(
            DocumentSegment.segment_index,
            ExtractedSignal.signal_type,
            ExtractedSignal.evidence_text,
        )
        .join(DocumentSegment, DocumentSegment.id == ExtractedSignal.segment_id)
        .where(ExtractedSignal.source_document_id == source.id)
        .order_by(ExtractedSignal.id)
    )

    return [tuple(row) for row in rows]


def test_a_new_document_is_segmented_and_then_extracted(db: Session) -> None:
    source = add_document(db)
    model = FakeModel()

    outcome = run_source_extraction(db=db, source=source, provider=model)

    segments = stored_segments(db, source)
    assert [(row.segmentation_version, row.anchor) for row in segments] == [
        ("v2", part[:20]) for part in PARTS
    ]
    assert outcome.run.status == "success"
    assert outcome.run.segmentation_version == "v2"
    assert outcome.persisted_signal_count == 3
    assert outcome.rejected_signal_count == 1
    assert [index for index, _, _ in stored_signals(db, source)] == [0, 1, 3]

    # The second run reads the segments the first one made.
    run_source_extraction(db=db, source=source, provider=model)

    assert len(model.segmentation_calls) == 1
    assert len(stored_segments(db, source)) == len(PARTS)


class CutOffModel(FakeModel):
    def generate_tool_input(self, **_: Any) -> dict[str, Any]:
        raise RuntimeError("The response was truncated.")


@pytest.mark.parametrize(
    ("model", "reason"),
    [
        (FakeModel(anchors=["Packaging is short of demand"]), "is not in the document"),
        (FakeModel(anchors=[]), "no segments"),
        (CutOffModel(), "The response was truncated"),
    ],
    ids=["rewritten_anchor", "no_anchors", "cut_off"],
)
def test_a_segmentation_that_cannot_be_used_leaves_nothing_behind(
    db: Session, model: FakeModel, reason: str
) -> None:
    source = add_document(db)

    with pytest.raises(ExtractionRunFailedError, match=reason) as refused:
        run_source_extraction(db=db, source=source, provider=model)

    assert refused.value.run_id is None
    assert stored_segments(db, source) == []
    assert db.scalars(select(ExtractionRun)).all() == []


def test_an_unusable_segmentation_is_asked_for_once_more(db: Session) -> None:
    class SecondTimeLucky(FakeModel):
        def generate_tool_input(self, **request: Any) -> dict[str, Any]:
            if not self.segmentation_calls:
                self.segmentation_calls.append(request["prompt"])
                return {"segments": [{"anchor": "Not in the text", "subject": None}]}

            return super().generate_tool_input(**request)

    source = add_document(db)
    model = SecondTimeLucky()

    outcome = run_source_extraction(db=db, source=source, provider=model)

    assert outcome.run.status == "success"
    assert len(model.segmentation_calls) == 2
    assert model.segmentation_calls[0] == model.segmentation_calls[1]


def test_segments_at_once_give_what_one_at_a_time_gives(db: Session) -> None:
    """The calls come back last part first, and nothing about the result shows it."""

    one_by_one, at_once = add_document(db), add_document(db)

    first = run_source_extraction(
        db=db, source=one_by_one, provider=FakeModel(), workers=1
    )
    second = run_source_extraction(
        db=db, source=at_once, provider=ReversedModel(), workers=len(PARTS)
    )

    assert stored_signals(db, at_once) == stored_signals(db, one_by_one)
    assert second.run.raw_output == first.run.raw_output
    for run in (first.run, second.run):
        assert (run.input_token_count, run.output_token_count) == (1111, 2222)


def test_a_failing_segment_stops_the_run_and_keeps_nothing(db: Session) -> None:
    source = add_document(db)
    model = FailingModel()

    with pytest.raises(ExtractionRunFailedError, match="Segment 0 .* cut off") as failed:
        run_source_extraction(db=db, source=source, provider=model, workers=1)

    # Tried twice, and none of the parts after it was sent.
    assert model.sent == [0, 0]
    run = db.get(ExtractionRun, failed.value.run_id)
    assert run.status == "failed"
    assert (run.input_token_count, run.output_token_count) == (2, 4)
    assert stored_signals(db, source) == []


def test_calls_already_out_are_waited_for_and_counted(db: Session) -> None:
    source = add_document(db)

    with pytest.raises(ExtractionRunFailedError) as failed:
        run_source_extraction(
            db=db, source=source, provider=FailingModel(), workers=len(PARTS)
        )

    run = db.get(ExtractionRun, failed.value.run_id)
    assert run.input_token_count == 1 + 1 + 10 + 100 + 1000
    assert stored_signals(db, source) == []


def test_batch_extraction_segments_what_it_finds_unsegmented(db: Session) -> None:
    source = add_document(db)

    response = run_batch_source_extraction(db=db, provider=FakeModel())

    assert response.status == "success"
    assert response.results[0].persisted_signal_count == 3
    assert len(stored_segments(db, source)) == len(PARTS)


def test_a_model_service_that_is_down_is_not_a_bad_segmentation(db: Session) -> None:
    class Down(FakeModel):
        def generate_tool_input(self, **_: Any) -> dict[str, Any]:
            raise ProviderUnavailableError("The service gave no answer.")

    source = add_document(db)

    with pytest.raises(ProviderUnavailableError):
        run_source_extraction(db=db, source=source, provider=Down())

    assert stored_segments(db, source) == []


@pytest.mark.parametrize(
    "text",
    [TEXT, "Short.", "Document:\n\nA text that repeats the prompt's own heading."],
    ids=["several_parts", "one_word", "repeats_the_heading"],
)
def test_the_mock_puts_the_whole_document_in_one_segment(
    db: Session, text: str
) -> None:
    source = add_document(db, text)

    outcome = run_source_extraction(db=db, source=source, provider=MockProvider())

    assert outcome.run.status == "success"
    [whole] = stored_segments(db, source)
    assert whole.segmentation_version == "mock"
    assert (whole.start_offset, whole.end_offset) == (0, len(text))


def test_a_real_model_does_not_read_the_split_the_mock_made(db: Session) -> None:
    """It would find the document segmented, and read all of it in one call."""

    source = add_document(db)
    run_source_extraction(db=db, source=source, provider=MockProvider())

    outcome = run_source_extraction(db=db, source=source, provider=FakeModel())

    assert outcome.run.segmentation_version == "v2"
    assert outcome.run.raw_output["segment_count"] == len(PARTS)


@pytest.fixture
def client(db: Session) -> Generator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


def extract(client: TestClient, source_id: int, model: LLMProvider) -> Any:
    app.dependency_overrides[get_llm_provider] = lambda: model

    return client.post(
        f"/sources/{source_id}/extract",
        headers={"X-Confirm-Provider-Action": "true"},
    )


def test_a_document_goes_from_the_form_to_signals_over_http(
    client: TestClient,
) -> None:
    added = client.post(
        "/sources",
        json={"title": "Added", "source_type": "industry_report", "raw_text": TEXT},
    )
    source_id = added.json()["source"]["id"]

    extracted = extract(client, source_id, FakeModel())

    assert extracted.status_code == 200
    assert extracted.json()["persisted_signal_count"] == 3
    assert len(client.get(f"/sources/{source_id}").json()["signals"]) == 3


def test_a_refusal_is_409_and_a_failed_run_is_502_each_with_its_reason(
    client: TestClient, db: Session
) -> None:
    source_id = add_document(db).id

    refused = extract(client, source_id, FakeModel(anchors=["Not in the text"]))

    assert refused.status_code == 409
    assert "is not in the document" in refused.json()["detail"]
    assert client.get(f"/sources/{source_id}").json()["extraction_runs"] == []

    failed = extract(client, source_id, FailingModel())

    assert failed.status_code == 502
    assert "The answer was cut off." in failed.json()["detail"]
    runs = client.get(f"/sources/{source_id}").json()["extraction_runs"]
    assert [run["status"] for run in runs] == ["failed"]
