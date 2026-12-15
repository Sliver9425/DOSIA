from collections.abc import Sequence
from dataclasses import dataclass

from app.contexts.assistant.domain.knowledge import InteractionDocument
from app.contexts.assistant.domain.rag_ports import EmbeddingPort, InteractionRepository
from app.core.unit_of_work import UnitOfWork

BATCH_SIZE = 16


@dataclass(frozen=True, slots=True)
class IngestResult:
    added: int
    skipped: int


class IngestInteractionsUseCase:
    """Carga fichas con su embedding. Idempotente: las ya existentes (mismo contenido) se omiten."""

    def __init__(
        self, repository: InteractionRepository, embedder: EmbeddingPort, uow: UnitOfWork
    ) -> None:
        self._repository = repository
        self._embedder = embedder
        self._uow = uow

    async def execute(self, documents: Sequence[InteractionDocument]) -> IngestResult:
        by_hash = {document.content_hash: document for document in documents}
        existing = await self._repository.existing_hashes(list(by_hash))
        new = [document for digest, document in by_hash.items() if digest not in existing]

        for start in range(0, len(new), BATCH_SIZE):
            batch = new[start : start + BATCH_SIZE]
            vectors = await self._embedder.embed_documents([d.embedding_text for d in batch])
            await self._repository.add_many(list(zip(batch, vectors, strict=True)))
        if new:
            await self._uow.commit()
        return IngestResult(added=len(new), skipped=len(by_hash) - len(new))