import io
import json
import urllib.error

import pytest

from backend.app.rag import embeddings
from backend.app.rag.embeddings import MockEmbeddingProvider, VoyageEmbeddingProvider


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
