from pathlib import Path

from app.contexts.assistant.application.ingestion import BATCH_SIZE, IngestInteractionsUseCase
from app.contexts.assistant.domain.knowledge import InteractionDocument, Severity
from app.contexts.assistant.infrastructure.dataset import load_documents
from tests.assistant.fakes import FakeEmbedder, FakeRepository
from tests.prescription.in_memory import FakeUnitOfWork

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "interactions_sample.json"


def doc(index: int) -> InteractionDocument:
    return InteractionDocument(
        title=f"Interacción {index}",
        content="Contenido",
        drugs=("a", "b"),
        severity=Severity.MINOR,
        source="Ejemplo",
    )


async def test_ingestion_embeds_in_batches_and_skips_existing_documents() -> None:
    repo, uow = FakeRepository(), FakeUnitOfWork()
    use_case = IngestInteractionsUseCase(repo, FakeEmbedder(), uow)
    documents = [doc(i) for i in range(BATCH_SIZE + 3)]

    first = await use_case.execute(documents)
    assert (first.added, first.skipped) == (BATCH_SIZE + 3, 0)
    assert len(repo.added) == BATCH_SIZE + 3
    assert uow.commits == 1

    second = await use_case.execute(documents + [doc(999)])  # idempotente: solo la nueva
    assert (second.added, second.skipped) == (1, BATCH_SIZE + 3)
    assert uow.commits == 2

    third = await use_case.execute(documents)
    assert third.added == 0
    assert uow.commits == 2  # sin cambios, sin commit


def test_the_sample_dataset_is_valid_and_has_clinical_sources() -> None:
    documents = load_documents(SAMPLE)
    assert len(documents) >= 10
    assert len({d.title for d in documents}) == len(documents)
    assert Severity.SEVERE in {d.severity for d in documents}
    assert all(d.source.strip() for d in documents)
    assert all(d.drugs and d.content for d in documents)