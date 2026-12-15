import json
from collections.abc import Callable

import httpx
import pytest

from app.contexts.assistant.domain.exceptions import EmbeddingUnavailableError
from app.contexts.assistant.domain.knowledge import EMBEDDING_DIMENSIONS
from app.contexts.assistant.infrastructure.ollama_embeddings import OllamaEmbeddingAdapter

Handler = Callable[[httpx.Request], httpx.Response]
VECTOR = [0.1] * EMBEDDING_DIMENSIONS


def adapter(handler: Handler) -> OllamaEmbeddingAdapter:
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return OllamaEmbeddingAdapter(client=client)


async def test_documents_and_queries_use_their_own_prefixes() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        count = len(json.loads(request.content)["input"])
        return httpx.Response(200, json={"embeddings": [VECTOR] * count})

    embedder = adapter(handler)
    assert await embedder.embed_documents(["uno", "dos"]) == [VECTOR, VECTOR]
    assert await embedder.embed_query("pregunta") == VECTOR

    first, second = (json.loads(request.content) for request in seen)
    assert str(seen[0].url) == "http://localhost:11434/api/embed"
    assert first == {
        "model": "nomic-embed-text",
        "input": ["search_document: uno", "search_document: dos"],
    }
    assert second["input"] == ["search_query: pregunta"]


async def test_embedding_failures_are_reported_as_unavailable() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    for handler in (timeout, down):
        with pytest.raises(EmbeddingUnavailableError):
            await adapter(handler).embed_query("x")
    bad_responses = (
        httpx.Response(404, json={}),
        httpx.Response(500, json={}),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json={"embeddings": [[0.1, 0.2]]}),  # dimensiones incorrectas
        httpx.Response(200, json={"embeddings": []}),  # número de vectores incorrecto
    )
    for response in bad_responses:
        with pytest.raises(EmbeddingUnavailableError):
            await adapter(lambda request, r=response: r).embed_query("x")