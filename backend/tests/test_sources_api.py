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
    get_embedding_provider,
    get_llm_provider,
)
from backend.app.core.database import Base
from backend.app.main import app
from backend.app.models.company import Company
from backend.app.models.company_alias import CompanyAlias
from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.document_segment import DocumentSegment
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.extraction_run import ExtractionRun
from backend.app.models.prompt_version import PromptVersion
from backend.app.models.source_document import SourceDocument
from backend.app.models.supply_chain_node import SupplyChainNode
from backend.app.rag.embeddings import MockEmbeddingProvider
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
    ExtractionRun.__table__,
    ExtractedSignal.__table__,
]


class EmptyExtractionProvider(LLMProvider):
    model = "mock-empty"

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict,
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict:
        return {"signals": []}


def seed_sources(db: Session) -> None:
    db.add_all(
        [
            Company(
                id=1,
                name="TSMC",
            ),
            SupplyChainNode(
                id=1,
                name="Advanced packaging",
            ),
            SourceDocument(
                id=1,
                title="Local research note",
                source_type="manual_note",
                url=None,
                published_at=None,
                raw_text="A persisted local note.",
            ),
            SourceDocument(
                id=2,
                title="TSMC annual report",
                source_type="financial_report",
                url="https://example.com/tsmc-report",
                published_at="2026-03-01",
                raw_text="TSMC will invest in advanced packaging capacity.",
            ),
        ]
    )
    db.flush()

    db.add(
        ExtractionRun(
            id=1,
            source_document_id=2,
            prompt_version_id=None,
            model_provider="EmptyExtractionProvider",
            model_name="mock",
            input_token_count=120,
            output_token_count=30,
            status="success",
            raw_output=None,
            error_message=None,
            created_at=datetime(
                2026,
                7,
                27,
                12,
                0,
                0,
                tzinfo=UTC,
            ),
        )
    )
    db.flush()

    db.add(
        ExtractedSignal(
            id=1,
            source_document_id=2,
            extraction_run_id=1,
            company_id=1,
            node_id=1,
            company=None,
            supply_chain_node=None,
            signal_type="capacity_expansion",
            sentiment="positive",
            summary="TSMC plans advanced packaging expansion.",
            confidence_level="high",
            evidence_level="primary",
            evidence_directness="direct",
            salience="high",
            time_horizon="long_term",
            evidence_text=(
                "TSMC will invest in advanced packaging capacity."
            ),
        )
    )
    db.commit()


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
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

    Base.metadata.create_all(
        bind=engine,
        tables=TEST_TABLES,
    )

    with testing_session() as db:
        seed_sources(db)
        add_whole_document_segments(db)
        register_extraction_template(db)
        db.commit()

    def override_get_db() -> Generator[Session, None, None]:
        with testing_session() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_embedding_provider] = (
        lambda: MockEmbeddingProvider(dimensions=1024)
    )

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_embedding_provider, None)
        Base.metadata.drop_all(
            bind=engine,
            tables=TEST_TABLES,
        )
        engine.dispose()


def test_list_sources_returns_counts(
    client: TestClient,
) -> None:
    response = client.get("/sources")

    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                "id": 2,
                "title": "TSMC annual report",
                "source_type": "financial_report",
                "url": "https://example.com/tsmc-report",
                "published_at": "2026-03-01",
                "signal_count": 1,
                "extraction_run_count": 1,
            },
            {
                "id": 1,
                "title": "Local research note",
                "source_type": "manual_note",
                "url": None,
                "published_at": None,
                "signal_count": 0,
                "extraction_run_count": 0,
            },
        ],
        "total": 2,
    }


def test_get_source_returns_traceable_detail(
    client: TestClient,
) -> None:
    response = client.get("/sources/2")

    assert response.status_code == 200

    payload = response.json()

    assert payload["id"] == 2
    assert payload["source_type"] == "financial_report"
    assert payload["raw_text"] == (
        "TSMC will invest in advanced packaging capacity."
    )
    assert payload["search_index"] == {
        "status": "not_indexed",
        "chunk_count": 0,
        "embedded_chunk_count": 0,
    }
    assert "overall_thesis_verdict" not in payload

    assert len(payload["extraction_runs"]) == 1
    assert payload["extraction_runs"][0]["status"] == "success"
    assert payload["extraction_runs"][0]["source_document_id"] == 2

    assert len(payload["signals"]) == 1
    signal = payload["signals"][0]
    assert signal["source_document_id"] == 2
    assert signal["extraction_run_id"] == 1
    assert signal["signal_type"] == "capacity_expansion"
    assert signal["evidence_text"] == (
        "TSMC will invest in advanced packaging capacity."
    )
    assert signal["company_id"] == 1
    assert signal["company_name"] == "TSMC"
    assert signal["company_ticker"] is None
    assert signal["extracted_company"] is None
    assert signal["node_id"] == 1
    assert signal["node_name"] == "Advanced packaging"
    assert signal["extracted_node"] is None


def test_create_manual_source_returns_201(
    client: TestClient,
) -> None:
    response = client.post(
        "/sources",
        json={
            "title": "New manual source",
            "source_type": "manual_note",
            "url": None,
            "raw_text": "A newly persisted source document.",
        },
    )

    assert response.status_code == 201

    payload = response.json()
    assert payload["created"] is True
    assert payload["source"]["title"] == "New manual source"
    assert payload["source"]["source_type"] == "manual_note"
    assert payload["source"]["raw_text"] == (
        "A newly persisted source document."
    )
    assert payload["source"]["language"] == "unknown"
    assert payload["source"]["region"] == "unknown"
    assert payload["source"]["signals"] == []
    assert payload["source"]["extraction_runs"] == []
    assert payload["source"]["search_index"]["status"] == (
        "not_indexed"
    )

    list_payload = client.get("/sources").json()
    assert list_payload["total"] == 3


def test_create_manual_source_is_idempotent_by_url(
    client: TestClient,
) -> None:
    request_payload = {
        "title": "New report",
        "source_type": "financial_report",
        "url": "https://example.com/new-report",
        "raw_text": "Persisted report text.",
    }

    first_response = client.post(
        "/sources",
        json=request_payload,
    )
    duplicate_response = client.post(
        "/sources",
        json={
            **request_payload,
            "title": "Duplicate title is ignored",
            "source_name": "Human-reviewed publisher",
            "published_at": "2026-07-01",
            "retrieved_at": "2026-07-08",
            "language": "en",
            "region": "us",
            "raw_text": "Duplicate text is ignored.",
        },
    )

    assert first_response.status_code == 201
    assert duplicate_response.status_code == 200
    assert duplicate_response.json()["created"] is False
    assert duplicate_response.json()["source"]["id"] == (
        first_response.json()["source"]["id"]
    )
    source = duplicate_response.json()["source"]
    assert source["title"] == "New report"
    assert source["raw_text"] == "Persisted report text."
    assert source["source_name"] == "Human-reviewed publisher"
    assert source["published_at"] == "2026-07-01"
    assert source["retrieved_at"] == "2026-07-08"
    assert source["language"] == "en"
    assert source["region"] == "us"
    assert client.get("/sources").json()["total"] == 3


def test_create_manual_source_persists_anchor_report_metadata(
    client: TestClient,
) -> None:
    response = client.post(
        "/sources",
        json={
            "title": "揚博(2493)：營運簡評",
            "source_name": "定錨產業筆記",
            "source_type": "industry_report",
            "url": "https://investanchors.com/user/vip_contents/17817557871586",
            "published_at": "2026-06-18",
            "retrieved_at": "2026-07-08",
            "language": "zh_tw",
            "region": "taiwan",
            "raw_text": "真實報告內容",
        },
    )

    assert response.status_code == 201

    source = response.json()["source"]
    assert source["source_name"] == "定錨產業筆記"
    assert source["published_at"] == "2026-06-18"
    assert source["retrieved_at"] == "2026-07-08"
    assert source["language"] == "zh_tw"
    assert source["region"] == "taiwan"

    detail = client.get(f"/sources/{source['id']}").json()
    assert detail["source_name"] == "定錨產業筆記"
    assert detail["retrieved_at"] == "2026-07-08"
    assert detail["language"] == "zh_tw"
    assert detail["region"] == "taiwan"


def test_create_manual_source_rejects_invalid_enum(
    client: TestClient,
) -> None:
    response = client.post(
        "/sources",
        json={
            "title": "Invalid source",
            "source_type": "blog_post",
            "url": None,
            "raw_text": "This should not persist.",
        },
    )

    assert response.status_code == 422
    assert client.get("/sources").json()["total"] == 2


@pytest.mark.parametrize(
    ("field_name", "invalid_value"),
    [
        ("language", "traditional_chinese"),
        ("region", "tw"),
    ],
)
def test_create_manual_source_rejects_invalid_metadata_enums(
    client: TestClient,
    field_name: str,
    invalid_value: str,
) -> None:
    response = client.post(
        "/sources",
        json={
            "title": "Invalid metadata",
            "source_type": "industry_report",
            "raw_text": "This should not persist.",
            field_name: invalid_value,
        },
    )

    assert response.status_code == 422
    assert client.get("/sources").json()["total"] == 2


def test_create_manual_source_rejects_unsupported_fields(
    client: TestClient,
) -> None:
    response = client.post(
        "/sources",
        json={
            "title": "Unsupported metadata",
            "source_type": "manual_note",
            "url": None,
            "raw_text": "This should not persist.",
            "overall_thesis_verdict": "supported",
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == (
        "extra_forbidden"
    )
    assert client.get("/sources").json()["total"] == 2


def test_get_missing_source_returns_404(
    client: TestClient,
) -> None:
    response = client.get("/sources/999999")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Source document not found.",
    }


def test_extract_all_requires_confirmation_and_skips_successful_sources(
    client: TestClient,
) -> None:
    app.dependency_overrides[get_llm_provider] = (
        lambda: EmptyExtractionProvider()
    )

    try:
        unconfirmed = client.post("/sources/extract-all")
        response = client.post(
            "/sources/extract-all",
            headers={"X-Confirm-Provider-Action": "true"},
        )
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)

    assert unconfirmed.status_code == 428
    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["total"] == 2
    assert response.json()["succeeded"] == 1
    assert response.json()["failed"] == 0
    assert response.json()["skipped"] == 1
    assert [item["status"] for item in response.json()["results"]] == [
        "success",
        "skipped",
    ]


def test_extract_all_can_limit_extraction_to_requested_source_ids(
    client: TestClient,
) -> None:
    app.dependency_overrides[get_llm_provider] = (
        lambda: EmptyExtractionProvider()
    )

    try:
        response = client.post(
            "/sources/extract-all",
            headers={"X-Confirm-Provider-Action": "true"},
            json={"source_ids": [1]},
        )
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["succeeded"] == 1
    assert response.json()["skipped"] == 0
    assert [item["source_id"] for item in response.json()["results"]] == [1]


def test_extract_all_rejects_missing_requested_source_before_extraction(
    client: TestClient,
) -> None:
    app.dependency_overrides[get_llm_provider] = (
        lambda: EmptyExtractionProvider()
    )

    try:
        response = client.post(
            "/sources/extract-all",
            headers={"X-Confirm-Provider-Action": "true"},
            json={"source_ids": [1, 999]},
        )
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)

    assert response.status_code == 404
    assert response.json() == {
        "detail": {
            "message": "One or more source documents were not found.",
            "source_ids": [999],
        }
    }


@pytest.mark.parametrize(
    "source_ids",
    [[], [1, 1], [0], [-1]],
)
def test_extract_all_rejects_invalid_requested_source_ids(
    client: TestClient,
    source_ids: list[int],
) -> None:
    # The provider is not what is under test, and the real one depends on .env.
    app.dependency_overrides[get_llm_provider] = (
        lambda: EmptyExtractionProvider()
    )

    try:
        response = client.post(
            "/sources/extract-all",
            headers={"X-Confirm-Provider-Action": "true"},
            json={"source_ids": source_ids},
        )
    finally:
        app.dependency_overrides.pop(get_llm_provider, None)

    assert response.status_code == 422


def test_index_all_requires_confirmation_and_is_idempotent(
    client: TestClient,
) -> None:
    unconfirmed = client.post("/sources/index-all")
    first_response = client.post(
        "/sources/index-all",
        headers={"X-Confirm-Provider-Action": "true"},
    )
    second_response = client.post(
        "/sources/index-all",
        headers={"X-Confirm-Provider-Action": "true"},
    )

    assert unconfirmed.status_code == 428
    assert first_response.status_code == 200
    assert first_response.json()["status"] == "success"
    assert first_response.json()["total"] == 2
    assert first_response.json()["succeeded"] == 2
    assert first_response.json()["failed"] == 0
    assert first_response.json()["skipped"] == 0
    assert second_response.status_code == 200
    assert second_response.json()["succeeded"] == 0
    assert second_response.json()["skipped"] == 2


def test_index_all_can_limit_indexing_to_requested_source_ids(
    client: TestClient,
) -> None:
    response = client.post(
        "/sources/index-all",
        headers={"X-Confirm-Provider-Action": "true"},
        json={"source_ids": [2]},
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["succeeded"] == 1
    assert [item["source_id"] for item in response.json()["results"]] == [2]
    assert client.get("/sources/1").json()["search_index"]["status"] == (
        "not_indexed"
    )


def test_index_all_rejects_missing_requested_source_before_indexing(
    client: TestClient,
) -> None:
    response = client.post(
        "/sources/index-all",
        headers={"X-Confirm-Provider-Action": "true"},
        json={"source_ids": [1, 999]},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": {
            "message": "One or more source documents were not found.",
            "source_ids": [999],
        }
    }
    assert client.get("/sources/1").json()["search_index"]["status"] == (
        "not_indexed"
    )


@pytest.mark.parametrize(
    "source_ids",
    [[], [1, 1], [0], [-1]],
)
def test_index_all_rejects_invalid_requested_source_ids(
    client: TestClient,
    source_ids: list[int],
) -> None:
    response = client.post(
        "/sources/index-all",
        headers={"X-Confirm-Provider-Action": "true"},
        json={"source_ids": source_ids},
    )

    assert response.status_code == 422


def test_index_source_requires_explicit_confirmation(
    client: TestClient,
) -> None:
    response = client.post("/sources/2/index")

    assert response.status_code == 428
    assert client.get("/sources/2").json()["search_index"][
        "status"
    ] == "not_indexed"


def test_index_source_creates_chunks_and_embeddings(
    client: TestClient,
) -> None:
    response = client.post(
        "/sources/2/index",
        headers={"X-Confirm-Provider-Action": "true"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "source_id": 2,
        "status": "indexed",
        "chunk_count": 1,
        "embedded_chunk_count": 1,
        "created_chunk_count": 1,
        "newly_embedded_chunk_count": 1,
        "embedding_provider": "MockEmbeddingProvider",
        "embedding_model": "mock",
    }

    detail = client.get("/sources/2").json()
    assert detail["search_index"] == {
        "status": "indexed",
        "chunk_count": 1,
        "embedded_chunk_count": 1,
    }


def test_index_source_is_idempotent(
    client: TestClient,
) -> None:
    headers = {"X-Confirm-Provider-Action": "true"}

    first = client.post("/sources/2/index", headers=headers)
    second = client.post("/sources/2/index", headers=headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["created_chunk_count"] == 0
    assert second.json()["newly_embedded_chunk_count"] == 0
    assert second.json()["chunk_count"] == 1
    assert second.json()["embedded_chunk_count"] == 1


@pytest.mark.parametrize(
    "source_id",
    ["0", "-1", "abc", "1.5"],
)
def test_invalid_source_id_returns_422(
    client: TestClient,
    source_id: str,
) -> None:
    response = client.get(f"/sources/{source_id}")

    assert response.status_code == 422


def test_source_detail_rejects_post(
    client: TestClient,
) -> None:
    response = client.post("/sources/2")

    assert response.status_code == 405


def test_openapi_exposes_source_detail_contract(
    client: TestClient,
) -> None:
    document = client.get("/openapi.json").json()
    operation = document["paths"]["/sources/{source_id}"]["get"]

    assert operation["parameters"][0]["schema"][
        "exclusiveMinimum"
    ] == 0
    assert operation["responses"]["200"]["content"][
        "application/json"
    ]["schema"] == {
        "$ref": "#/components/schemas/SourceDetailResponse",
    }
