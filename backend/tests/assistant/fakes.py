from collections.abc import Sequence
from uuid import uuid4

from app.contexts.assistant.domain.exceptions import (
    AssistantUnavailableError,
    EmbeddingUnavailableError,
)
from app.contexts.assistant.domain.knowledge import (
    InteractionDocument,
    RetrievedDocument,
    Severity,
)
from app.contexts.assistant.domain.models import LLMRequest, LLMResponse, ProviderName

GOOD_JSON = '{"answer_text": "Puede aumentar el sangrado.", "is_danger_alert": false}'


def retrieved(
    title: str = "Warfarina con antiinflamatorios",
    severity: Severity = Severity.MODERATE,
    similarity: float = 0.8,
) -> RetrievedDocument:
    return RetrievedDocument(
        id=uuid4(),
        title=title,
        content=f"Contenido de {title}",
        severity=severity,
        source="Ejemplo educativo",
        similarity=similarity,
    )


class FakeEmbedder:
    def __init__(self, error: EmbeddingUnavailableError | None = None) -> None:
        self.error = error
        self.queries: list[str] = []

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if self.error:
            raise self.error
        return [[float(len(text))] for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        self.queries.append(text)
        if self.error:
            raise self.error
        return [1.0]


class FakeRepository:
    def __init__(self, found: Sequence[RetrievedDocument] = ()) -> None:
        self.found = list(found)
        self.hashes: set[str] = set()
        self.added: list[tuple[InteractionDocument, list[float]]] = []

    async def existing_hashes(self, hashes: Sequence[str]) -> set[str]:
        return {h for h in hashes if h in self.hashes}

    async def add_many(self, items: Sequence[tuple[InteractionDocument, list[float]]]) -> None:
        self.added.extend(items)
        self.hashes |= {document.content_hash for document, _ in items}

    async def search(self, embedding: Sequence[float], limit: int) -> list[RetrievedDocument]:
        return self.found[:limit]


class FakeCompleter:
    def __init__(self, text: str = GOOD_JSON, error: AssistantUnavailableError | None = None) -> None:
        self.text = text
        self.error = error
        self.requests: list[LLMRequest] = []

    async def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        if self.error:
            raise self.error
        return LLMResponse(text=self.text, provider=ProviderName.GROQ, model="fake")