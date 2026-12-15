"""Carga la base de interacciones (con embeddings) en pgvector. Necesita Ollama con `nomic-embed-text`.

Uso (desde /backend):
    python -m scripts.ingest_interactions [data/interactions_sample.json]
"""

import argparse
import asyncio
from pathlib import Path


async def run(path: Path) -> None:
    from app.contexts.assistant.application.ingestion import IngestInteractionsUseCase
    from app.contexts.assistant.infrastructure.dataset import load_documents
    from app.contexts.assistant.infrastructure.repositories import SqlAlchemyInteractionRepository
    from app.contexts.assistant.interfaces.dependencies import build_embedder
    from app.core.database import SqlAlchemyUnitOfWork, get_engine, get_session_factory

    documents = load_documents(path)
    async with get_session_factory()() as session:
        use_case = IngestInteractionsUseCase(
            SqlAlchemyInteractionRepository(session), build_embedder(), SqlAlchemyUnitOfWork(session)
        )
        result = await use_case.execute(documents)
    await get_engine().dispose()
    print(f"Añadidas: {result.added} · ya existentes: {result.skipped}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Carga la base de interacciones")
    parser.add_argument("path", nargs="?", default="data/interactions_sample.json", type=Path)
    args = parser.parse_args()
    asyncio.run(run(args.path))


if __name__ == "__main__":
    main()