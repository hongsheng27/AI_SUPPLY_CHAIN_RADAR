import http.client
import io
import json
import urllib.error
from collections.abc import Callable, Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.ai.providers.mock_provider import MockProvider
from backend.app.api.dependencies import (
    get_db,
    get_embedding_provider,
    get_read_only_llm_provider,
)
from backend.app.core.database import Base
from backend.app.main import app
from backend.app.models import Company, CompanyAlias
from backend.app.rag import embeddings
from backend.app.rag.embeddings import (
    EmbeddingUnavailableError,
    MockEmbeddingProvider,
    VoyageEmbeddingProvider,
)


def test_mock_embedding_supports_pgvector_dimensions() -> None:
    provider = MockEmbeddingProvider(dimensions=1024)

    first = provider.embed_text("TSMC", input_type="query")
    second = provider.embed_text("TSMC", input_type="query")

    assert len(first) == 1024
    assert first == second
    assert all(-1.0 <= value <= 1.0 for value in first)


def test_mock_embedding_input_type_changes_vector() -> None:
    provider = MockEmbeddingProvider(dimensions=1024)

    query = provider.embed_text("TSMC", input_type="query")
    document = provider.embed_text("TSMC", input_type="document")

    assert query != document


class FakeEmbeddingResponse:
    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps({"data": [{"embedding": [0.1, 0.2]}]}).encode()


def test_voyage_embedding_paces_consecutive_requests(monkeypatch) -> None:
    waits = []
    provider = VoyageEmbeddingProvider(
        api_key="test-key",
        request_interval_seconds=1.0,
        sleep_fn=waits.append,
        monotonic_fn=lambda: 0.0,
    )
    monkeypatch.setattr(
        embeddings,
        "urlopen",
        lambda request, timeout: FakeEmbeddingResponse(),
    )

    provider.embed_text("first", input_type="document")
    provider.embed_text("second", input_type="document")

    assert waits == [1.0]


def test_voyage_embedding_retries_rate_limit_with_retry_after(
    monkeypatch,
) -> None:
    calls = 0
    waits = []

    def rate_limited_once(request, timeout):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise urllib.error.HTTPError(
                url="https://api.voyageai.com/v1/embeddings",
                code=429,
                msg="rate limited",
                hdrs={"Retry-After": "3"},
                fp=io.BytesIO(b'{"detail":"rate limited"}'),
            )
        return FakeEmbeddingResponse()

    provider = VoyageEmbeddingProvider(
        api_key="test-key",
        request_interval_seconds=0,
        max_retries=1,
        sleep_fn=waits.append,
        monotonic_fn=lambda: 0.0,
    )
    monkeypatch.setattr(embeddings, "urlopen", rate_limited_once)

    result = provider.embed_text("retry me", input_type="document")

    assert result == [0.1, 0.2]
    assert calls == 2
    assert waits == [3.0]


def test_voyage_embedding_does_not_retry_non_transient_error(
    monkeypatch,
) -> None:
    waits = []

    def bad_request(request, timeout):
        raise urllib.error.HTTPError(
            url="https://api.voyageai.com/v1/embeddings",
            code=400,
            msg="bad request",
            hdrs={},
            fp=io.BytesIO(b'{"detail":"bad request"}'),
        )

    provider = VoyageEmbeddingProvider(
        api_key="test-key",
        sleep_fn=waits.append,
    )
    monkeypatch.setattr(embeddings, "urlopen", bad_request)

    with pytest.raises(RuntimeError, match="bad request"):
        provider.embed_text("invalid", input_type="document")

    assert waits == []


def error_status(code: int, body: str) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        url="https://api.voyageai.com/v1/embeddings",
        code=code,
        msg="",
        hdrs={},
        fp=io.BytesIO(body.encode()),
    )


# What goes wrong, how many requests are sent, and what the reader is told. Made
# anew for every request, because the body of an error can be read only once.
NO_ANSWER = {
    "refused": (lambda: error_status(401, "wrong key"), 1, "HTTP 401: wrong key"),
    "busy": (lambda: error_status(503, "too busy"), 3, "HTTP 503: too busy"),
    "no connection": (
        lambda: urllib.error.URLError("connection refused"),
        1,
        "connection refused",
    ),
    "connection lost": (
        lambda: http.client.IncompleteRead(b"half"),
        1,
        "IncompleteRead",
    ),
    "too slow": (lambda: TimeoutError("timed out"), 1, "TimeoutError: timed out"),
}


@pytest.mark.parametrize(
    ("failure", "requests", "reason"), NO_ANSWER.values(), ids=NO_ANSWER
)
def test_voyage_that_gives_no_answer_raises_one_error_with_the_reason(
    monkeypatch,
    failure: Callable[[], Exception],
    requests: int,
    reason: str,
) -> None:
    sent = []

    def fail(request, timeout):
        sent.append(request)
        raise failure()

    provider = VoyageEmbeddingProvider(
        api_key="test-key",
        request_interval_seconds=0,
        max_retries=2,
        sleep_fn=lambda _seconds: None,
    )
    monkeypatch.setattr(embeddings, "urlopen", fail)

    with pytest.raises(EmbeddingUnavailableError) as raised:
        provider.embed_text("TSMC")

    assert str(raised.value).startswith("Voyage gave no answer (")
    assert reason in str(raised.value)
    # Only a busy service is asked again.
    assert len(sent) == requests


def test_the_reason_is_short_and_never_holds_the_key(monkeypatch) -> None:
    def refuse(request, timeout):
        raise error_status(401, "The key test-key is not valid. " * 100)

    monkeypatch.setattr(embeddings, "urlopen", refuse)

    with pytest.raises(EmbeddingUnavailableError) as raised:
        VoyageEmbeddingProvider(api_key="test-key").embed_text("TSMC")

    assert "test-key" not in str(raised.value)
    assert len(str(raised.value)) < 350


def test_a_route_answers_502_with_the_reason(monkeypatch) -> None:
    """No route catches the error; the app answers for all of them at once."""

    def no_connection(request, timeout):
        raise urllib.error.URLError("connection refused")

    # Ask looks for company names before it searches, so it reads these two.
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        bind=engine, tables=[Company.__table__, CompanyAlias.__table__]
    )

    def empty_database() -> Generator[Session, None, None]:
        with Session(engine) as session:
            yield session

    monkeypatch.setattr(embeddings, "urlopen", no_connection)
    monkeypatch.setattr(
        app,
        "dependency_overrides",
        {
            get_db: empty_database,
            get_embedding_provider: lambda: VoyageEmbeddingProvider(api_key="test-key"),
            get_read_only_llm_provider: lambda: MockProvider(),
        },
    )

    response = TestClient(app).post(
        "/ask",
        json={"question": "What limits substrate supply?"},
        headers={"X-Confirm-Provider-Action": "true"},
    )
    engine.dispose()

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "Voyage gave no answer (URLError: <urlopen error connection refused>)."
    )


class BatchEmbeddingResponse:
    """Answers a batch, deliberately out of order to exercise index handling."""

    def __init__(self, count: int, *, reverse: bool = False) -> None:
        indexes = list(range(count))
        if reverse:
            indexes.reverse()
        self.payload = {
            "data": [{"index": i, "embedding": [float(i)]} for i in indexes]
        }

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self.payload).encode()


def test_voyage_batches_many_texts_into_one_request(monkeypatch) -> None:
    """One request per batch, not per text.

    The account is on the free tier at 3 requests per minute, so a loop over N
    texts costs N/3 minutes however short they are.
    """

    sent = []

    def capture(request, timeout):
        sent.append(json.loads(request.data.decode()))
        return BatchEmbeddingResponse(len(sent[-1]["input"]))

    provider = VoyageEmbeddingProvider(
        api_key="test-key",
        request_interval_seconds=0,
        sleep_fn=lambda _seconds: None,
        monotonic_fn=lambda: 0.0,
    )
    monkeypatch.setattr(embeddings, "urlopen", capture)

    vectors = provider.embed_texts(["a", "b", "c"], input_type="query")

    assert len(sent) == 1
    assert sent[0]["input"] == ["a", "b", "c"]
    assert vectors == [[0.0], [1.0], [2.0]]


def test_voyage_orders_a_batch_by_the_index_field(monkeypatch) -> None:
    """The API may answer out of order; positions must still line up."""

    provider = VoyageEmbeddingProvider(
        api_key="test-key",
        request_interval_seconds=0,
        sleep_fn=lambda _seconds: None,
        monotonic_fn=lambda: 0.0,
    )
    monkeypatch.setattr(
        embeddings,
        "urlopen",
        lambda request, timeout: BatchEmbeddingResponse(2, reverse=True),
    )

    assert provider.embed_texts(["first", "second"]) == [[0.0], [1.0]]


def test_voyage_splits_input_larger_than_the_batch_size(monkeypatch) -> None:
    """batch_size is bounded by the free tier's token ceiling, not the API."""

    sizes = []

    def capture(request, timeout):
        payload = json.loads(request.data.decode())
        sizes.append(len(payload["input"]))
        return BatchEmbeddingResponse(len(payload["input"]))

    provider = VoyageEmbeddingProvider(
        api_key="test-key",
        request_interval_seconds=0,
        sleep_fn=lambda _seconds: None,
        monotonic_fn=lambda: 0.0,
    )
    monkeypatch.setattr(embeddings, "urlopen", capture)

    provider.embed_texts(["a", "b", "c", "d", "e"], batch_size=2)

    assert sizes == [2, 2, 1]


def test_default_embed_texts_falls_back_to_a_loop() -> None:
    """Providers without a batch API still satisfy the interface."""

    provider = MockEmbeddingProvider(dimensions=8)

    batched = provider.embed_texts(["a", "b"], input_type="query")

    assert batched == [
        provider.embed_text("a", input_type="query"),
        provider.embed_text("b", input_type="query"),
    ]
