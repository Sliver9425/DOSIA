from collections.abc import Sequence
from typing import Protocol

from app.contexts.assistant.domain.knowledge import InteractionDocument, RetrievedDocument
from app.contexts.assistant.domain.models import LLMRequest, LLMResponse


class EmbeddingPort(Protocol):
    """Lanza EmbeddingUnavailableError si no puede responder."""

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    async def embed_query(self, text: str) -> list[float]: ...


class InteractionRepository(Protocol):
    async def existing_hashes(self, hashes: Sequence[str]) -> set[str]: ...

    async def add_many(
        self, items: Sequence[tuple[InteractionDocument, list[float]]]
    ) -> None: ...

    async def search(self, embedding: Sequence[float], limit: int) -> list[RetrievedDocument]:
        """Las fichas más parecidas, de mayor a menor similitud."""


class CompletionPort(Protocol):
    """Lo que necesita el asistente de la capa de IA (la cumple ResilientLLMGateway)."""

    async def complete(self, request: LLMRequest) -> LLMResponse: ...