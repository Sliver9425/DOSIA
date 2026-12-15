from collections.abc import Sequence
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.assistant.domain.knowledge import (
    InteractionDocument,
    RetrievedDocument,
    Severity,
)
from app.contexts.assistant.infrastructure.models import InteractionDocumentRow


class SqlAlchemyInteractionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def existing_hashes(self, hashes: Sequence[str]) -> set[str]:
        if not hashes:
            return set()
        statement = select(InteractionDocumentRow.content_hash).where(
            InteractionDocumentRow.content_hash.in_(list(hashes))
        )
        return set((await self._session.execute(statement)).scalars())

    async def add_many(self, items: Sequence[tuple[InteractionDocument, list[float]]]) -> None:
        self._session.add_all(
            InteractionDocumentRow(
                id=uuid4(),
                title=document.title,
                content=document.content,
                drugs=list(document.drugs),
                severity=document.severity.value,
                source=document.source,
                content_hash=document.content_hash,
                embedding=vector,
            )
            for document, vector in items
        )
        await self._session.flush()

    async def search(self, embedding: Sequence[float], limit: int) -> list[RetrievedDocument]:
        distance = InteractionDocumentRow.embedding.cosine_distance(list(embedding))
        statement = (
            select(
                InteractionDocumentRow.id,
                InteractionDocumentRow.title,
                InteractionDocumentRow.content,
                InteractionDocumentRow.severity,
                InteractionDocumentRow.source,
                (1 - distance).label("similarity"),
            )
            .order_by(distance)
            .limit(limit)
        )
        rows = (await self._session.execute(statement)).all()
        return [
            RetrievedDocument(
                id=row.id,
                title=row.title,
                content=row.content,
                severity=Severity(row.severity),
                source=row.source,
                similarity=float(row.similarity),
            )
            for row in rows
        ]