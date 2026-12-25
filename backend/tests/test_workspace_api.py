import re
from collections.abc import Generator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.ai.providers.base import LLMProvider
from backend.app.api.dependencies import (
    get_db,
    get_llm_provider,
    get_read_only_llm_provider,
)
from backend.app.core.database import Base
from backend.app.main import app
from backend.app.models import (
    Company,
    CompanyNodeExposure,
    DocumentChunk,
    EvaluationCase,
    EvaluationResult,
    EvaluationRun,
    ExtractedSignal,
    ExtractionRun,
    InvestmentThesis,
    PipelineRun,
    PromptVersion,
    SourceDocument,
    SupplyChainNode,
    SupplyChainNodeRelation,
    ThesisAssumption,
    ThesisImpact,
    WeeklyReport,
)
from backend.app.models.company_alias import CompanyAlias
from backend.app.models.document_segment import DocumentSegment
from backend.app.schemas.ask import (
    AnswerConfidence,
    AskResponse,
    WhyThisAnswerTrace,
)
from backend.app.services.signals.extraction_run_service import (
    ExtractionRunFailedError,
)
from backend.scripts.seed_supply_chain_graph import RELATIONS
from backend.tests.helpers import (
    add_whole_document_segments,
    register_extraction_template,
)

TEST_TABLES = [
    Company.__table__,
    SupplyChainNode.__table__,
    PromptVersion.__table__,
    SourceDocument.__table__,
    DocumentSegment.__table__,
    CompanyAlias.__table__,
    DocumentChunk.__table__,
    CompanyNodeExposure.__table__,
    SupplyChainNodeRelation.__table__,
    ExtractionRun.__table__,
    ExtractedSignal.__table__,
    EvaluationCase.__table__,
    EvaluationRun.__table__,
    EvaluationResult.__table__,
    InvestmentThesis.__table__,
    ThesisAssumption.__table__,
    ThesisImpact.__table__,
    WeeklyReport.__table__,
    PipelineRun.__table__,
]


class GroundedExtractionProvider(LLMProvider):
    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict,
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict:
        return {
            "signals": [
                {
                    "company": "TSMC",
                    "supply_chain_node": "Advanced packaging",
                    "signal_type": "capacity_expansion",
                    "sentiment": "positive",
                    "summary": "TSMC expands advanced packaging.",
                    "confidence_level": "high",
                    "evidence_level": "primary",
                    "evidence_directness": "direct",
                    "salience": "high",
                    "time_horizon": "long_term",
                    "evidence_text": ("TSMC expands advanced packaging capacity."),
                }
            ]
        }


class TruncatedExtractionProvider(LLMProvider):
    model = "test-claude"

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict,
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict:
        self.last_usage = {
            "input_tokens": 100,
            "output_tokens": 4096,
        }
        raise RuntimeError(
            "Claude response was truncated at max_tokens=4096."
        )


def test_seed_relations_do_not_use_legacy_requires() -> None:
    relation_types = {
        relation_type
        for _from_node, _to_node, relation_type in RELATIONS
    }

    assert "requires" not in relation_types
    assert "depends_on" in relation_types


def seed_workspace(db: Session) -> None:
    now = datetime(2026, 7, 27, 12, tzinfo=UTC)
    db.add_all(
        [
            Company(id=1, name="TSMC", ticker="2330"),
            SupplyChainNode(id=1, name="Advanced packaging"),
            SupplyChainNode(id=2, name="ABF substrate"),
            SourceDocument(
                id=1,
                title="TSMC report",
                source_type="financial_report",
                raw_text=("TSMC expands advanced packaging capacity."),
            ),
            PromptVersion(
                id=1,
                name="Signal extraction",
                version="v1",
                task_type="signal_extraction",
                prompt_text="Test prompt",
            ),
        ]
    )
    db.flush()
    db.add_all(
        [
            CompanyNodeExposure(
                id=1,
                company_id=1,
                node_id=1,
                exposure_type="manufacturer",
                source_document_id=1,
                evidence_text="TSMC expands advanced packaging capacity.",
            ),
            SupplyChainNodeRelation(
                id=1,
                from_node_id=1,
                to_node_id=2,
                relation_type="drives",
                source_document_id=1,
                evidence_text="TSMC expands advanced packaging capacity.",
            ),
            ExtractionRun(
                id=1,
                source_document_id=1,
                prompt_version_id=1,
                model_provider="mock",
                model_name="mock",
                status="success",
                created_at=now,
            ),
        ]
    )
    db.flush()
    db.add(
        ExtractedSignal(
            id=1,
            source_document_id=1,
            extraction_run_id=1,
            company_id=1,
            node_id=1,
            company="TSMC",
            supply_chain_node="Advanced packaging",
            signal_type="capacity_expansion",
            sentiment="positive",
            summary="TSMC expands advanced packaging.",
            confidence_level="high",
            evidence_level="primary",
            evidence_directness="direct",
            salience="high",
            time_horizon="long_term",
            evidence_text="TSMC expands advanced packaging capacity.",
        )
    )
    db.flush()
    db.add(
        EvaluationCase(
            id=1,
            source_document_id=1,
            input_text="TSMC expands advanced packaging capacity.",
            expected_company_id=1,
            expected_node_id=1,
            expected_signal_type="capacity_expansion",
            expected_sentiment="positive",
            expected_evidence_level="primary",
            expected_evidence_directness="direct",
            expected_salience="high",
        )
    )
    db.add(
        EvaluationRun(
            id=8,
            prompt_version_id=1,
            model_provider="claude",
            model_name="test-model",
            total_cases=1,
            passed_cases=1,
            failed_cases=0,
            partial_cases=0,
            metrics={"company_accuracy": 1.0},
            created_at=now,
        )
    )
    db.flush()
    db.add(
        EvaluationResult(
            id=1,
            evaluation_case_id=1,
            evaluation_run_id=8,
            actual_company_id=1,
            actual_node_id=1,
            actual_signal_type="capacity_expansion",
            actual_sentiment="positive",
            actual_evidence_level="primary",
            actual_evidence_directness="direct",
            actual_salience="high",
            result="pass",
            notes='{"field_matches": {"company": true}}',
            created_at=now,
        )
    )
    db.add(
        InvestmentThesis(
            id=1,
            title="Advanced packaging capacity expands.",
            status="draft",
            related_node_id=1,
        )
    )
    db.flush()
    db.add_all(
        [
            ThesisAssumption(
                id=1,
                thesis_id=1,
                description="TSMC keeps investing.",
                importance="high",
            ),
            ThesisAssumption(
                id=2,
                thesis_id=1,
                description="Demand remains durable.",
                importance="medium",
            ),
        ]
    )
    db.flush()
    db.add(
        ThesisImpact(
            id=1,
            thesis_id=1,
            assumption_id=1,
            signal_id=1,
            impact="support",
            impact_weight="high",
            graph_distance="direct",
            reason="Direct capacity evidence.",
            confidence_level="high",
        )
    )
    db.commit()


@pytest.fixture()
def workspace_client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )
    Base.metadata.create_all(bind=engine, tables=TEST_TABLES)
    with testing_session() as db:
        seed_workspace(db)
        add_whole_document_segments(db)
        # seed_workspace's PromptVersion is placeholder text that no run sends, and
        # extraction refuses unless the template it does send is on record.
        register_extraction_template(db)
        db.commit()

    def override_get_db() -> Generator[Session, None, None]:
        with testing_session() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine, tables=TEST_TABLES)
        engine.dispose()


def test_graph_read_endpoints_show_legacy_enum_warning(
    workspace_client: TestClient,
) -> None:
    companies = workspace_client.get("/companies")
    company = workspace_client.get("/companies/1")
    nodes = workspace_client.get("/nodes")
    node = workspace_client.get("/nodes/1")

    assert companies.status_code == 200
    assert companies.json()["total"] == 1
    assert nodes.status_code == 200
    assert nodes.json()["total"] == 2

    exposure = company.json()["exposures"][0]
    assert exposure["exposure_type"] == "unknown"
    assert exposure["source_document_id"] == 1
    assert exposure["evidence_text"] == "TSMC expands advanced packaging capacity."
    assert "manufacturer" in exposure["schema_warning"]

    relation = node.json()["outgoing_relations"][0]
    assert relation["relation_type"] == "unknown"
    assert relation["source_document_id"] == 1
    assert relation["evidence_text"] == "TSMC expands advanced packaging capacity."
    assert "drives" in relation["schema_warning"]


def test_graph_visualization_uses_persisted_edges_without_ai(
    workspace_client: TestClient,
) -> None:
    response = workspace_client.get("/graph")

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["nodes"]) == 3
    assert len(payload["edges"]) == 2
    assert payload["stats"] == {
        "supply_chain_node_count": 2,
        "company_count": 1,
        "node_relation_count": 1,
        "company_exposure_count": 1,
        "legacy_edge_count": 2,
    }
    assert {edge["relation_type"] for edge in payload["edges"]} == {"unknown"}
    assert {edge["source_document_id"] for edge in payload["edges"]} == {1}
    assert any(
        "manufacturer" in edge["schema_warning"]
        for edge in payload["edges"]
    )
    assert any(
        "drives" in edge["schema_warning"]
        for edge in payload["edges"]
    )
    assert "AI provider" in payload["boundary_note"]


def test_capabilities_are_read_only_and_explicit(
    workspace_client: TestClient,
) -> None:
    response = workspace_client.get("/capabilities")

    assert response.status_code == 200
    assert response.json()["llm_provider"] in {"mock", "claude", "deepinfra"}
    assert response.json()["embedding_provider"] in {"mock", "voyage"}
    assert isinstance(response.json()["real_llm_enabled"], bool)
    assert isinstance(response.json()["real_embedding_enabled"], bool)


def test_evaluation_and_thesis_are_read_only_evidence_views(
    workspace_client: TestClient,
) -> None:
    evaluation = workspace_client.get("/evaluation/8")
    thesis = workspace_client.get("/theses/1")

    assert evaluation.status_code == 200
    assert evaluation.json()["results"][0]["result"] == "pass"
    assert "five-case" in evaluation.json()["limitation_note"]

    assert thesis.status_code == 200
    payload = thesis.json()
    assert payload["status"] == "draft"
    assert payload["assumptions"][0]["evidence_state"] == (
        "supported_by_current_evidence"
    )
    assert payload["assumptions"][1]["evidence_state"] == ("missing_evidence")
    assert "overall_verdict" not in payload
    assert "does not produce an overall thesis verdict" in (payload["boundary_note"])


def test_dashboard_is_read_only_and_reports_are_deterministic(
    workspace_client: TestClient,
) -> None:
    dashboard = workspace_client.get("/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.json()["source_count"] == 1
    assert dashboard.json()["missing_assumption_count"] == 1

    create_response = workspace_client.post(
        "/reports",
        json={
            "start_date": "2026-07-20",
            "end_date": "2026-07-26",
        },
    )
    assert create_response.status_code == 201
    report = create_response.json()
    assert "Deterministic current-corpus snapshot" in report["content"]
    assert "overall verdict" not in report["content"].lower()
    assert workspace_client.get("/reports").json()["total"] == 1


def test_extraction_requires_explicit_post(
    workspace_client: TestClient,
) -> None:
    app.dependency_overrides[get_llm_provider] = lambda: GroundedExtractionProvider()
    try:
        assert workspace_client.get("/sources/1/extract").status_code == 405
        unconfirmed = workspace_client.post("/sources/1/extract")
        response = workspace_client.post(
            "/sources/1/extract",
            headers={"X-Confirm-Provider-Action": "true"},
        )
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)

    assert unconfirmed.status_code == 428
    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["persisted_signal_count"] == 1


MISSING_EVIDENCE_VIEWS = ("thesis page", "thesis list", "dashboard", "weekly report")


def missing_evidence_by_view(client: TestClient) -> dict[str, int]:
    """How many assumptions each view reports as missing evidence."""

    detail = client.get("/theses/1").json()
    listed = client.get("/theses").json()["items"][0]
    dashboard = client.get("/dashboard").json()
    report = client.post(
        "/reports",
        json={"start_date": "2026-07-20", "end_date": "2026-07-26"},
    ).json()
    reported = re.search(r"Assumptions missing evidence: (\d+)", report["content"])

    return {
        "thesis page": sum(
            assumption["evidence_state"] == "missing_evidence"
            for assumption in detail["assumptions"]
        ),
        "thesis list": listed["missing_evidence_count"],
        "dashboard": dashboard["missing_assumption_count"],
        "weekly report": int(reported.group(1)),
    }


def test_a_replaced_signal_moves_its_assumption_to_missing_in_every_view(
    workspace_client: TestClient,
) -> None:
    """The seeded judgment supports assumption 1 through signal 1.

    Re-extracting source 1 replaces signal 1, so the judgment stops counting. All
    four views have to say so together: each used to count missing assumptions
    its own way, and none of them knew about generations.
    """

    before = missing_evidence_by_view(workspace_client)

    app.dependency_overrides[get_llm_provider] = lambda: GroundedExtractionProvider()
    try:
        extraction = workspace_client.post(
            "/sources/1/extract",
            headers={"X-Confirm-Provider-Action": "true"},
        )
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)

    after = missing_evidence_by_view(workspace_client)
    first = workspace_client.get("/theses/1").json()["assumptions"][0]

    assert extraction.status_code == 200
    assert before == dict.fromkeys(MISSING_EVIDENCE_VIEWS, 1)
    assert after == dict.fromkeys(MISSING_EVIDENCE_VIEWS, 2)
    assert first["impacts"] == []
    assert first["superseded_impact_count"] == 1


def test_a_replaced_signal_leaves_every_signal_list(
    workspace_client: TestClient,
) -> None:
    """Re-extracting source 1 replaces signal 1 with a new signal of the same text.

    The source page already showed only the new one. The dashboard count, the
    company and node pages and the weekly report have to agree with it.
    """

    app.dependency_overrides[get_llm_provider] = lambda: GroundedExtractionProvider()
    try:
        extraction = workspace_client.post(
            "/sources/1/extract",
            headers={"X-Confirm-Provider-Action": "true"},
        )
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)

    dashboard = workspace_client.get("/dashboard").json()
    company = workspace_client.get("/companies/1").json()
    node = workspace_client.get("/nodes/1").json()
    report = workspace_client.post(
        "/reports",
        json={"start_date": "2026-07-20", "end_date": "2026-07-26"},
    ).json()
    listed = {
        signal["id"] for signal in company["recent_signals"] + node["recent_signals"]
    }

    assert extraction.status_code == 200
    assert dashboard["signal_count"] == 1
    assert 1 not in listed
    assert report["content"].count("TSMC expands advanced packaging.") == 1


def test_truncated_extraction_persists_failed_run_usage(
    workspace_client: TestClient,
) -> None:
    provider = TruncatedExtractionProvider()
    app.dependency_overrides[get_llm_provider] = lambda: provider

    try:
        with pytest.raises(
            ExtractionRunFailedError,
            match="Claude response was truncated",
        ) as exc_info:
            workspace_client.post(
                "/sources/1/extract",
                headers={
                    "X-Confirm-Provider-Action": "true",
                },
            )
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)

    detail = workspace_client.get("/sources/1").json()
    run = detail["extraction_runs"][0]

    assert exc_info.value.run_id == run["id"]
    assert run["status"] == "failed"
    # Both attempts: the retry was paid for too.
    assert run["input_token_count"] == 200
    assert run["output_token_count"] == 8192
    # Wrapped with which segment failed, and that the retry was spent. A run reads
    # many segments now, so "which one" is the part worth recording.
    assert "Claude response was truncated at max_tokens=4096." in run["error_message"]


def test_ask_has_no_page_load_get_and_validates_post(
    workspace_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_answer_question(**kwargs: object) -> AskResponse:
        return AskResponse(
            question=str(kwargs["question"]),
            answer="Stored evidence indicates expansion. [S1]",
            citations=[],
            confidence=AnswerConfidence.MEDIUM,
            missing_information=["No quantified capacity increase."],
            graph_context_used=[],
            retrieved_chunks=[],
            why_this_answer=WhyThisAnswerTrace(),
        )

    monkeypatch.setattr(
        "backend.app.api.routes.ask.answer_question",
        fake_answer_question,
    )
    app.dependency_overrides[get_read_only_llm_provider] = lambda: (
        GroundedExtractionProvider()
    )
    try:
        assert workspace_client.get("/ask").status_code == 405
        invalid = workspace_client.post(
            "/ask",
            json={"question": "x", "top_k": 5},
            headers={"X-Confirm-Provider-Action": "true"},
        )
        unconfirmed = workspace_client.post(
            "/ask",
            json={"question": "What is the evidence?", "top_k": 5},
        )
        response = workspace_client.post(
            "/ask",
            json={"question": "What is the evidence?", "top_k": 5},
            headers={"X-Confirm-Provider-Action": "true"},
        )
    finally:
        app.dependency_overrides.pop(get_read_only_llm_provider, None)

    assert invalid.status_code == 422
    assert unconfirmed.status_code == 428
    assert response.status_code == 200
    assert response.json()["result"]["confidence"] == "medium"
