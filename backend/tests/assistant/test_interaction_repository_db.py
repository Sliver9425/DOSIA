from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.assistant.domain.knowledge import (
    EMBEDDING_DIMENSIONS,
    InteractionDocument,
    Severity,
)
from app.contexts.assistant.infrastructure.repositories import SqlAlchemyInteractionRepository


def basis(index: int, weight: float = 1.0, other: int | None = None) -> list[float]:
    vector = [0.0] * EMBEDDING_DIMENSIONS
    vector[index] = weight
    if other is not None:
        vector[other] = 0.1
    return vector


def doc(title: str) -> InteractionDocument:
    return InteractionDocument(
        title=title,
        content=f"Contenido de prueba de {title}",
        drugs=("a", "b"),
        severity=Severity.SEVERE,
        source="Prueba",
    )


async def test_documents_are_stored_deduplicated_and_ranked_by_cosine_similarity(
    db_session: AsyncSession,
) -> None:
    repo = SqlAlchemyInteractionRepository(db_session)
    first, second = doc("Ficha de prueba A (test)"), doc("Ficha de prueba B (test)")
    await repo.add_many([(first, basis(0)), (second, basis(1))])

    assert await repo.existing_hashes([first.content_hash, "desconocido"]) == {first.content_hash}
    assert await repo.existing_hashes([]) == set()

    [best] = await repo.search(basis(0, 0.9, other=1), limit=1)  # casi idéntico al primero
    assert best.title == "Ficha de prueba A (test)"
    assert best.severity is Severity.SEVERE
    assert best.similarity > 0.95