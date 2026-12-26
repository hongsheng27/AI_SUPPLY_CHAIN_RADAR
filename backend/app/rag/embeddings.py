import hashlib
import http.client
import json
import os
import time
import urllib.error
from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Literal
from urllib.request import Request, urlopen

from backend.app.core.config import (
    EmbeddingProviderName,
    get_settings,
)

EmbeddingInputType = Literal["query", "document"]


class EmbeddingUnavailableError(RuntimeError):
    """The embedding service gave no answer: no connection, no answer in time, or
    an error status after the retries.

    What ProviderUnavailableError is for the model service. It is a second class
    because rag/ does not import ai/.
    """


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed_text(
        self,
        text: str,
        *,
        input_type: EmbeddingInputType | None = None,
    ) -> list[float]:
        """Return one embedding vector for one text string."""

    def embed_texts(
        self,
        texts: list[str],
        *,
        input_type: EmbeddingInputType | None = None,
    ) -> list[list[float]]:
        """Return one vector per text, in the order given.

        Default is a loop; providers whose API accepts a batch should override.
        Per-request overhead dominates on this project because the Voyage account
        is on the free tier at 3 requests per minute, so a loop over N texts costs
        N/3 minutes regardless of how little work each one is.
        """

        return [self.embed_text(text, input_type=input_type) for text in texts]


class MockEmbeddingProvider(EmbeddingProvider):
    def __init__(self, dimensions: int = 8) -> None:
        if dimensions <= 0:
            raise ValueError("dimensions must be greater than 0")

        self.dimensions = dimensions

    def embed_text(
        self,
        text: str,
        *,
        input_type: EmbeddingInputType | None = None,
    ) -> list[float]:
        typed_text = f"{input_type or 'none'}:{text}"
        seed = typed_text.encode("utf-8")
        digest = hashlib.sha256(seed).digest()

        values: list[float] = []
        for index in range(self.dimensions):
            offset = index % len(digest)
            if index > 0 and offset == 0:
                block = index // len(digest)
                digest = hashlib.sha256(
                    seed + block.to_bytes(4, "big")
                ).digest()
            byte_value = digest[offset]
            normalized = (byte_value / 255.0) * 2.0 - 1.0
            values.append(normalized)

        return values


class VoyageEmbeddingProvider(EmbeddingProvider):
    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str = "voyage-4-lite",
        output_dimension: int = 1024,
        # The least time between two requests, for accounts with a low limit.
        # Indexing sends many passages in each, so a document needs only a few.
        request_interval_seconds: float = 1.0,
        max_retries: int = 5,
        initial_retry_delay_seconds: float = 2.0,
        max_retry_delay_seconds: float = 30.0,
        sleep_fn: Callable[[float], None] = time.sleep,
        monotonic_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self.api_key = api_key or os.environ.get("VOYAGE_API_KEY")
        self.model = model
        self.output_dimension = output_dimension
        self.request_interval_seconds = request_interval_seconds
        self.max_retries = max_retries
        self.initial_retry_delay_seconds = initial_retry_delay_seconds
        self.max_retry_delay_seconds = max_retry_delay_seconds
        self._sleep = sleep_fn
        self._monotonic = monotonic_fn
        self._last_request_started_at: float | None = None

        if not self.api_key:
            raise ValueError("VOYAGE_API_KEY is required for Voyage embeddings")
        if request_interval_seconds < 0:
            raise ValueError("request_interval_seconds cannot be negative")
        if max_retries < 0:
            raise ValueError("max_retries cannot be negative")
        if initial_retry_delay_seconds <= 0:
            raise ValueError("initial_retry_delay_seconds must be positive")
        if max_retry_delay_seconds <= 0:
            raise ValueError("max_retry_delay_seconds must be positive")

    def _wait_for_request_slot(self) -> None:
        now = self._monotonic()
        if self._last_request_started_at is not None:
            elapsed = now - self._last_request_started_at
            wait_seconds = max(
                0.0,
                self.request_interval_seconds - elapsed,
            )
            if wait_seconds > 0:
                self._sleep(wait_seconds)
                now += wait_seconds

        self._last_request_started_at = now

    def _retry_delay_seconds(
        self,
        *,
        attempt: int,
        error: urllib.error.HTTPError,
    ) -> float:
        retry_after = error.headers.get("Retry-After") if error.headers else None
        if retry_after is not None:
            try:
                return min(float(retry_after), self.max_retry_delay_seconds)
            except ValueError:
                pass

        return min(
            self.initial_retry_delay_seconds * (2**attempt),
            self.max_retry_delay_seconds,
        )

    def _no_answer(self, reason: str) -> EmbeddingUnavailableError:
        """The page shows this message, so it is kept short. The key is taken out in
        case the service repeats it."""

        reason = reason.replace(self.api_key, "[key]")[:300]
        return EmbeddingUnavailableError(f"Voyage gave no answer ({reason}).")

    def embed_text(
        self,
        text: str,
        *,
        input_type: EmbeddingInputType | None = None,
    ) -> list[float]:
        return self._request([text], input_type=input_type)[0]

    def embed_texts(
        self,
        texts: list[str],
        *,
        input_type: EmbeddingInputType | None = None,
        batch_size: int = 32,
    ) -> list[list[float]]:
        """One request per batch instead of one per text.

        batch_size is bounded by the free tier's 10K tokens per minute, not by
        anything in the API: 32 short queries fit comfortably, 32 full chunks of
        800 characters would not.
        """

        vectors: list[list[float]] = []

        for start in range(0, len(texts), batch_size):
            vectors.extend(
                self._request(texts[start : start + batch_size], input_type=input_type)
            )

        return vectors

    def _request(
        self,
        texts: list[str],
        *,
        input_type: EmbeddingInputType | None = None,
    ) -> list[list[float]]:
        payload: dict[str, object] = {
            "input": texts,
            "model": self.model,
            "output_dimension": self.output_dimension,
        }
        if input_type is not None:
            payload["input_type"] = input_type

        request = Request(
            "https://api.voyageai.com/v1/embeddings",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        for attempt in range(self.max_retries + 1):
            self._wait_for_request_slot()
            try:
                with urlopen(request, timeout=30) as response:
                    response_body = json.loads(response.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as exc:
                error_body = exc.read().decode("utf-8", errors="replace")
                retryable = exc.code == 429 or exc.code in {
                    500,
                    502,
                    503,
                    504,
                }
                if not retryable or attempt == self.max_retries:
                    raise self._no_answer(f"HTTP {exc.code}: {error_body}") from exc

                self._sleep(
                    self._retry_delay_seconds(
                        attempt=attempt,
                        error=exc,
                    )
                )
            except (OSError, http.client.HTTPException) as exc:
                # No connection, one that broke, or no answer in time.
                raise self._no_answer(f"{type(exc).__name__}: {exc}") from exc

        # A batch may come back out of order, so "index" decides when present.
        # Test doubles omit it, so fall back to arrival order.
        data = response_body["data"]
        ordered = sorted(
            enumerate(data),
            key=lambda pair: pair[1].get("index", pair[0]),
        )

        return [
            [float(value) for value in item["embedding"]] for _position, item in ordered
        ]


def build_embedding_provider() -> EmbeddingProvider:
    provider_name = get_settings().embedding_provider

    if provider_name == EmbeddingProviderName.MOCK:
        return MockEmbeddingProvider(dimensions=1024)

    if provider_name == EmbeddingProviderName.VOYAGE:
        return VoyageEmbeddingProvider(
            request_interval_seconds=float(
                os.environ.get("VOYAGE_REQUEST_INTERVAL_SECONDS", "1.0")
            ),
            max_retries=int(os.environ.get("VOYAGE_MAX_RETRIES", "5")),
        )

    raise ValueError(f"Unsupported EMBEDDING_PROVIDER: {provider_name}")
