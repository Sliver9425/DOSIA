import logging
from collections.abc import Sequence

import httpx

from app.contexts.assistant.domain.exceptions import EmbeddingUnavailableError
from app.contexts.assistant.domain.knowledge import EMBEDDING_DIMENSIONS

logger = logging.getLogger(__name__)


class OllamaEmbeddingAdapter:
    """Embeddings con nomic-embed-text (usa prefijos distintos para documentos y consultas)."""

    def __init__(
        self,
        *,
        model: str = "nomic-embed-text",
        base_url: str = "http://localhost:11434",
        timeout: float = 30.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._client = client or httpx.AsyncClient()

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return await self._embed([f"search_document: {text}" for text in texts])

    async def embed_query(self, text: str) -> list[float]:
        return (await self._embed([f"search_query: {text}"]))[0]

    async def _embed(self, inputs: list[str]) -> list[list[float]]:
        try:
            response = await self._client.post(
                f"{self._base_url}/api/embed",
                json={"model": self._model, "input": inputs},
                timeout=self._timeout,
            )
        except httpx.TimeoutException as exc:
            raise EmbeddingUnavailableError("embeddings: timeout") from exc
        except httpx.HTTPError as exc:
            raise EmbeddingUnavailableError("embeddings: network_error") from exc

        if response.status_code != 200:
            if response.status_code == 404:
                logger.error("Embedding model not found: run `ollama pull %s`", self._model)
            raise EmbeddingUnavailableError(f"embeddings: http_{response.status_code}")
        try:
            vectors = response.json()["embeddings"]
        except (ValueError, KeyError, TypeError) as exc:
            raise EmbeddingUnavailableError("embeddings: malformed_body") from exc
        if len(vectors) != len(inputs) or any(len(v) != EMBEDDING_DIMENSIONS for v in vectors):
            raise EmbeddingUnavailableError("embeddings: unexpected_shape")
        return vectors