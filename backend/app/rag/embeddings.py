import hashlib
import json
import os
import urllib.error
from abc import ABC, abstractmethod
from typing import Literal
from urllib.request import Request, urlopen


EmbeddingInputType = Literal["query", "document"]


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed_text(
        self,
        text: str,
        *,
        input_type: EmbeddingInputType | None = None,
    ) -> list[float]:
        """Return one embedding vector for one text string."""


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
        digest = hashlib.sha256(typed_text.encode("utf-8")).digest()

        values: list[float] = []
        for index in range(self.dimensions):
            byte_value = digest[index]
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
    ) -> None:
        self.api_key = api_key or os.environ.get("VOYAGE_API_KEY")
        self.model = model
        self.output_dimension = output_dimension

        if not self.api_key:
            raise ValueError("VOYAGE_API_KEY is required for Voyage embeddings")

    def embed_text(
        self,
        text: str,
        *,
        input_type: EmbeddingInputType | None = None,
    ) -> list[float]:
        payload: dict[str, object] = {
            "input": text,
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

        try:
            with urlopen(request, timeout=30) as response:
                response_body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            error_body = exc.read().decode("utf-8")
            raise RuntimeError(f"Voyage embedding request failed: {error_body}") from exc

        embedding = response_body["data"][0]["embedding"]
        return [float(value) for value in embedding]
