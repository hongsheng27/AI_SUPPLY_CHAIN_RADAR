from collections.abc import Generator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.api.dependencies import (
    get_db,
    get_embedding_provider,
)
from backend.app.core.database import Base
from backend.app.main import app
from backend.app.models.company import Company
from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.extracted_signal import ExtractedSignal
from backend.app.models.extraction_run import ExtractionRun
from backend.app.models.prompt_version import PromptVersion
from backend.app.models.source_document import SourceDocument
from backend.app.models.supply_chain_node import SupplyChainNode
from backend.app.rag.embeddings import MockEmbeddingProvider

TEST_TABLES = [
    Company.__table__,
    SupplyChainNode.__table__,
    PromptVersion.__table__,
    SourceDocument.__table__,
    DocumentChunk.__table__,
    ExtractionRun.__table__,
    ExtractedSignal.__table__,
]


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
                published_at=None,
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
            model_provider="MockProvider",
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
                "signal_count": 1,
                "extraction_run_count": 1,
            },
            {
                "id": 1,
                "title": "Local research note",
                "source_type": "manual_note",
                "url": None,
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
            "raw_text": "Duplicate text is ignored.",
        },
    )

    assert first_response.status_code == 201
    assert duplicate_response.status_code == 200
    assert duplicate_response.json()["created"] is False
    assert duplicate_response.json()["source"]["id"] == (
        first_response.json()["source"]["id"]
    )
    assert client.get("/sources").json()["total"] == 3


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
            "published_at": "2026-07-27T12:00:00Z",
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
