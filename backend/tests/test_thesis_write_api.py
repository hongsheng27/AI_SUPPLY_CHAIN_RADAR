"""The thesis write routes: create, decompose, confirm, archive (week-10.md §2.4).

Requests go through the real app and an in-memory database. The provider answers
like the mock, or with a set output, and counts its calls, so nothing reaches a
model and a test can check that a route did not call one.
"""

from collections.abc import Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.ai.providers.base import LLMProvider, ProviderUnavailableError
from backend.app.ai.providers.mock_provider import MockProvider
from backend.app.api.dependencies import (
    get_db,
    get_llm_provider,
    get_read_only_llm_provider,
)
from backend.app.api.routes.theses import router as theses_router
from backend.app.core.database import Base
from backend.app.main import app
from backend.app.models import (
    Company,
    ExtractedSignal,
    ExtractionRun,
    InvestmentThesis,
    PipelineRun,
    SourceDocument,
    SupplyChainNode,
    ThesisAssumption,
    ThesisImpact,
)
from backend.app.services.theses.thesis_workflow_service import placeholder_title

NARRATIVE = (
    "AI capex keeps CoWoS capacity tight through 2026, and HBM supply has to "
    "keep up with accelerator demand."
)
CONFIRM_PROVIDER_ACTION = {"X-Confirm-Provider-Action": "true"}

# What the thesis detail reads, joins included.
TABLES = [
    Company.__table__,
    SupplyChainNode.__table__,
    SourceDocument.__table__,
    ExtractionRun.__table__,
    ExtractedSignal.__table__,
    InvestmentThesis.__table__,
    ThesisAssumption.__table__,
    ThesisImpact.__table__,
    PipelineRun.__table__,
]


class CountingProvider(LLMProvider):
    """Answers like the mock unless given an output; counts every call."""

    def __init__(self) -> None:
        self.output: dict[str, Any] | None = None
        self.calls = 0

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict[str, Any],
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict[str, Any]:
        self.calls += 1

        if self.output is not None:
            return self.output

        return MockProvider().generate_tool_input(
            prompt=prompt,
            tool=tool,
            tool_name=tool_name,
        )


@pytest.fixture()
def provider() -> CountingProvider:
    return CountingProvider()


@pytest.fixture()
def client(provider: CountingProvider) -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine, tables=TABLES)
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with sessions() as db:
        # The nodes the mock decomposition names.
        db.add_all(
            SupplyChainNode(name=name)
            for name in ["CSP Capex", "CoWoS / Advanced Packaging", "HBM"]
        )
        db.commit()

    def override_get_db() -> Generator:
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_llm_provider] = lambda: provider

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def create(client: TestClient, narrative: str = NARRATIVE) -> dict:
    response = client.post("/theses", json={"raw_narrative": narrative})
    assert response.status_code == 201, response.text

    return response.json()


def decompose(client: TestClient, thesis_id: int) -> Response:
    return client.post(
        f"/theses/{thesis_id}/decompose",
        headers=CONFIRM_PROVIDER_ACTION,
    )


def thesis_in(client: TestClient, status: str) -> int:
    """A decomposed thesis, moved to the given status through the routes."""

    thesis_id = create(client)["id"]
    assert decompose(client, thesis_id).status_code == 200

    if status == "confirmed":
        assert client.post(f"/theses/{thesis_id}/confirm").status_code == 200
    elif status == "archived":
        assert client.post(f"/theses/{thesis_id}/archive").status_code == 200

    return thesis_id


def read(client: TestClient, thesis_id: int) -> dict:
    return client.get(f"/theses/{thesis_id}").json()


def test_creating_takes_the_narrative_and_calls_no_model(
    client: TestClient,
    provider: CountingProvider,
) -> None:
    thesis = create(client)

    assert thesis["status"] == "draft"
    assert thesis["raw_narrative"] == NARRATIVE
    assert thesis["title"] == placeholder_title(NARRATIVE)
    assert thesis["assumptions"] == []
    assert provider.calls == 0


@pytest.mark.parametrize(
    "field",
    [{"title": "Mine"}, {"status": "confirmed"}, {"related_node_id": 1}],
    ids=["title", "status", "related_node_id"],
)
def test_creating_refuses_what_only_the_program_sets(
    client: TestClient,
    field: dict,
) -> None:
    response = client.post("/theses", json={"raw_narrative": NARRATIVE, **field})

    assert response.status_code == 422
    assert client.get("/theses").json()["total"] == 0


@pytest.mark.parametrize(
    ("narrative", "status_code"),
    [("  " + "x" * 19 + "  ", 422), ("x" * 20, 201), ("x" * 5001, 422)],
    ids=["19 after trimming", "20", "over 5000"],
)
def test_a_narrative_needs_20_to_5000_characters(
    client: TestClient,
    narrative: str,
    status_code: int,
) -> None:
    response = client.post("/theses", json={"raw_narrative": narrative})

    assert response.status_code == status_code


def test_the_placeholder_title_is_the_narrative_cut_between_words() -> None:
    assert placeholder_title("Short  narrative,\nkept whole") == (
        "Short narrative, kept whole"
    )

    # The 59th character ends a word, which is kept.
    assert placeholder_title("word " * 30) == " ".join(["word"] * 12) + "…"
    # The 59th character falls inside a word, which is dropped.
    assert placeholder_title("abcdef " * 20) == " ".join(["abcdef"] * 8) + "…"
    # No space to cut at.
    assert placeholder_title("x" * 100) == "x" * 59 + "…"


def test_decomposing_needs_the_explicit_confirmation_header(
    client: TestClient,
    provider: CountingProvider,
) -> None:
    thesis_id = create(client)["id"]

    response = client.post(f"/theses/{thesis_id}/decompose")

    assert response.status_code == 428
    assert provider.calls == 0
    assert read(client, thesis_id)["assumptions"] == []


def test_a_provider_that_gives_no_answer_is_a_502_with_the_reason(
    client: TestClient,
) -> None:
    """The route does not catch it; the app answers for every route at once."""

    class DownProvider(CountingProvider):
        def generate_tool_input(self, **_kwargs: Any) -> dict[str, Any]:
            raise ProviderUnavailableError("DeepInfra gave no answer (timeout).")

    thesis_id = create(client)["id"]
    before = read(client, thesis_id)
    app.dependency_overrides[get_llm_provider] = DownProvider

    response = decompose(client, thesis_id)

    assert response.status_code == 502
    assert response.json()["detail"] == "DeepInfra gave no answer (timeout)."
    assert read(client, thesis_id) == before


def test_decomposing_writes_the_assumptions_and_title(
    client: TestClient,
    provider: CountingProvider,
) -> None:
    thesis_id = create(client)["id"]

    response = decompose(client, thesis_id)

    assert response.status_code == 200
    body = response.json()
    assert body["unmatched_node_names"] == []
    assert body["thesis"]["status"] == "draft"
    assert body["thesis"]["title"] == "AI capex keeps advanced packaging tight"
    assert body["thesis"]["related_node_name"] == "CSP Capex"
    assert [a["related_node_name"] for a in body["thesis"]["assumptions"]] == [
        "CSP Capex",
        "CoWoS / Advanced Packaging",
        "HBM",
        None,
    ]
    assert {a["evidence_state"] for a in body["thesis"]["assumptions"]} == {
        "missing_evidence"
    }
    # Committed: a separate request reads the same thesis.
    assert read(client, thesis_id) == body["thesis"]
    assert provider.calls == 1


def test_decomposing_reports_names_that_match_no_node(
    client: TestClient,
    provider: CountingProvider,
) -> None:
    thesis_id = create(client)["id"]
    provider.output = {
        "title": "t",
        "assumptions": [
            {
                "description": "Memory makers sell out.",
                "related_node_name": "Memory",
                "importance": "high",
            }
        ],
    }

    body = decompose(client, thesis_id).json()

    assert body["unmatched_node_names"] == ["Memory"]
    assert body["thesis"]["assumptions"][0]["related_node_name"] is None


def test_decomposing_a_missing_thesis_is_404(
    client: TestClient,
    provider: CountingProvider,
) -> None:
    assert decompose(client, 999).status_code == 404
    assert provider.calls == 0


def test_output_that_fails_validation_is_502_and_changes_nothing(
    client: TestClient,
    provider: CountingProvider,
) -> None:
    thesis = create(client)
    provider.output = {"title": "t", "assumptions": []}

    response = decompose(client, thesis["id"])

    assert response.status_code == 502
    assert "failed validation" in response.json()["detail"]
    assert read(client, thesis["id"]) == thesis


@pytest.mark.parametrize(
    ("body", "title"),
    [
        (None, "AI capex keeps advanced packaging tight"),
        ({"title": "  Mine  "}, "Mine"),
    ],
    ids=["title kept", "title edited"],
)
def test_confirming_a_decomposed_draft(
    client: TestClient,
    provider: CountingProvider,
    body: dict | None,
    title: str,
) -> None:
    thesis_id = thesis_in(client, "draft")

    response = client.post(f"/theses/{thesis_id}/confirm", json=body)

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"
    assert response.json()["title"] == title
    assert len(response.json()["assumptions"]) == 4
    # The decomposition was the only call; confirming calls no model.
    assert provider.calls == 1


def test_confirming_needs_assumptions(client: TestClient) -> None:
    thesis_id = create(client)["id"]

    response = client.post(f"/theses/{thesis_id}/confirm")

    assert response.status_code == 409
    assert "Decompose it first" in response.json()["detail"]
    assert read(client, thesis_id)["status"] == "draft"


@pytest.mark.parametrize(
    "body",
    [{"title": "   "}, {"status": "draft"}],
    ids=["blank title", "status field"],
)
def test_confirming_refuses_a_blank_title_or_other_fields(
    client: TestClient,
    body: dict,
) -> None:
    thesis_id = thesis_in(client, "draft")

    response = client.post(f"/theses/{thesis_id}/confirm", json=body)

    assert response.status_code == 422
    assert read(client, thesis_id)["status"] == "draft"


@pytest.mark.parametrize("start", ["draft", "confirmed"])
def test_archiving_keeps_the_assumptions(client: TestClient, start: str) -> None:
    thesis_id = thesis_in(client, start)

    response = client.post(f"/theses/{thesis_id}/archive")

    assert response.status_code == 200
    assert response.json()["status"] == "archived"
    assert len(response.json()["assumptions"]) == 4


@pytest.mark.parametrize(
    ("start", "action"),
    [
        ("confirmed", "confirm"),
        ("confirmed", "decompose"),
        ("archived", "confirm"),
        ("archived", "archive"),
        ("archived", "decompose"),
    ],
)
def test_moves_the_table_does_not_allow_are_409(
    client: TestClient,
    provider: CountingProvider,
    start: str,
    action: str,
) -> None:
    thesis_id = thesis_in(client, start)
    before = read(client, thesis_id)

    response = client.post(
        f"/theses/{thesis_id}/{action}",
        headers=CONFIRM_PROVIDER_ACTION,
    )

    assert response.status_code == 409
    assert read(client, thesis_id) == before
    # Only the decomposition that set the thesis up called the model.
    assert provider.calls == 1


def test_decomposing_uses_the_provider_the_run_mode_guards() -> None:
    # Looked up on the router: this FastAPI keeps included routers whole in
    # app.routes instead of flattening their routes into it.
    route = next(
        route
        for route in theses_router.routes
        if route.path == "/theses/{thesis_id}/decompose"
    )
    dependencies = {dependency.call for dependency in route.dependant.dependencies}

    assert get_llm_provider in dependencies
    assert get_read_only_llm_provider not in dependencies
