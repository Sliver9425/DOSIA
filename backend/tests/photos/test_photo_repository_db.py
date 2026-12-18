from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.photos.domain.models import Photo, PhotoKind
from app.contexts.photos.infrastructure.repositories import SqlAlchemyPhotoRepository

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def new_photo(patient_id, days_old: int = 0) -> Photo:  # noqa: ANN001
    photo_id = uuid4()
    return Photo(
        id=photo_id,
        patient_id=patient_id,
        kind=PhotoKind.PRESCRIPTION,
        storage_key=f"{patient_id}/{photo_id}.jpg",
        content_type="image/jpeg",
        size_bytes=100,
        width=10,
        height=10,
        created_at=NOW - timedelta(days=days_old),
    )


async def test_photos_links_orphans_and_cascading_delete(db_session: AsyncSession) -> None:
    repo = SqlAlchemyPhotoRepository(db_session)
    patient, prescription = uuid4(), uuid4()
    linked, orphan, recent = new_photo(patient, 10), new_photo(patient, 10), new_photo(patient, 1)
    for photo in (linked, orphan, recent):
        await repo.add(photo)
    assert await repo.count_for_patient(patient) == 3

    await repo.attach(linked.id, prescription)
    await repo.attach(linked.id, prescription)  # idempotente
    assert [p.id for p in await repo.list_for_prescription(prescription)] == [linked.id]

    orphans = await repo.list_orphans(NOW - timedelta(days=7), 10)
    assert [p.id for p in orphans if p.patient_id == patient] == [orphan.id]

    await repo.detach(linked.id, prescription)
    assert await repo.list_for_prescription(prescription) == []

    await repo.attach(linked.id, prescription)
    await repo.delete(linked.id)  # el enlace se borra en cascada
    assert await repo.get(linked.id) is None
    assert await repo.list_for_prescription(prescription) == []