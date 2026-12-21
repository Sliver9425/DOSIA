from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.contexts.photos.application.photos import (
    AttachPhotoUseCase,
    DeletePhotoUseCase,
    DetachPhotoUseCase,
    GetPhotoUseCase,
    ListPrescriptionPhotosUseCase,
    PurgeOrphanPhotosUseCase,
    UploadPhotoUseCase,
)
from app.contexts.photos.domain.exceptions import (
    InvalidImageError,
    PhotoLimitReachedError,
    PhotoNotFoundError,
    PrescriptionNotFoundError,
    StorageUnavailableError,
)
from app.contexts.photos.domain.models import Photo, PhotoKind
from tests.photos.fakes import (
    FailingUnitOfWork,
    FakeOwnership,
    FakeProcessor,
    FakeStorage,
    InMemoryPhotoRepository,
)
from tests.prescription.in_memory import FakeUnitOfWork, FixedClock

T0 = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
PATIENT, OTHER, PRESCRIPTION = uuid4(), uuid4(), uuid4()
TTL = 300


@dataclass
class Ctx:
    photos: InMemoryPhotoRepository
    storage: FakeStorage
    ownership: FakeOwnership
    uow: Any
    upload: UploadPhotoUseCase
    get: GetPhotoUseCase
    listing: ListPrescriptionPhotosUseCase
    attach: AttachPhotoUseCase
    detach: DetachPhotoUseCase
    delete: DeletePhotoUseCase
    purge: PurgeOrphanPhotosUseCase


def make_ctx(*, storage: FakeStorage | None = None, uow: Any = None, max_per_patient: int = 60) -> Ctx:
    photos, ownership, clock = InMemoryPhotoRepository(), FakeOwnership(), FixedClock(T0)
    storage, uow = storage or FakeStorage(), uow or FakeUnitOfWork()
    ownership.owned.add((PATIENT, PRESCRIPTION))
    return Ctx(
        photos=photos,
        storage=storage,
        ownership=ownership,
        uow=uow,
        upload=UploadPhotoUseCase(
            photos, storage, FakeProcessor(), uow, clock, max_per_patient=max_per_patient,
            url_ttl_seconds=TTL,
        ),
        get=GetPhotoUseCase(photos, storage, clock, TTL),
        listing=ListPrescriptionPhotosUseCase(photos, ownership, storage, clock, TTL),
        attach=AttachPhotoUseCase(photos, ownership, uow),
        detach=DetachPhotoUseCase(photos, ownership, uow),
        delete=DeletePhotoUseCase(photos, storage, uow),
        purge=PurgeOrphanPhotosUseCase(photos, storage, uow, clock, timedelta(days=7)),
    )


def old_photo(patient_id: UUID, days_old: int) -> Photo:
    photo_id = uuid4()
    return Photo(
        id=photo_id,
        patient_id=patient_id,
        kind=PhotoKind.BOX,
        storage_key=f"{patient_id}/{photo_id}.jpg",
        content_type="image/jpeg",
        size_bytes=3,
        width=1,
        height=1,
        created_at=T0 - timedelta(days=days_old),
    )


async def test_upload_stores_the_object_and_the_row_and_returns_a_signed_url() -> None:
    ctx = make_ctx()
    view = await ctx.upload.execute(PATIENT, PhotoKind.BOX, b"img-bytes")

    assert view.photo.storage_key == f"{PATIENT}/{view.photo.id}.jpg"
    assert ctx.storage.objects == {view.photo.storage_key: b"img-bytes"}
    assert ctx.photos.items[view.photo.id] == view.photo
    assert view.url == f"https://storage.test/{view.photo.storage_key}?expires={TTL}"
    assert view.url_expires_at == T0 + timedelta(seconds=TTL)
    assert ctx.uow.commits == 1


async def test_upload_rejects_invalid_images_and_enforces_the_per_patient_limit() -> None:
    ctx = make_ctx(max_per_patient=2)
    with pytest.raises(InvalidImageError):
        await ctx.upload.execute(PATIENT, PhotoKind.BOX, b"bad")
    assert ctx.storage.objects == {}

    await ctx.upload.execute(PATIENT, PhotoKind.BOX, b"one")
    await ctx.upload.execute(PATIENT, PhotoKind.PRESCRIPTION, b"two")
    with pytest.raises(PhotoLimitReachedError):
        await ctx.upload.execute(PATIENT, PhotoKind.BOX, b"three")
    await ctx.upload.execute(OTHER, PhotoKind.BOX, b"other")  # el límite es por paciente


async def test_storage_or_database_failures_leave_no_orphan_object() -> None:
    ctx = make_ctx(storage=FakeStorage(fail_put=True))
    with pytest.raises(StorageUnavailableError):
        await ctx.upload.execute(PATIENT, PhotoKind.BOX, b"img")
    assert ctx.uow.commits == 0

    ctx = make_ctx(uow=FailingUnitOfWork())
    with pytest.raises(RuntimeError):
        await ctx.upload.execute(PATIENT, PhotoKind.BOX, b"img")
    assert ctx.storage.objects == {}  # el objeto subido se retira si falla la base de datos


async def test_photos_are_only_visible_to_their_patient_and_prescription_owner() -> None:
    ctx = make_ctx()
    view = await ctx.upload.execute(PATIENT, PhotoKind.PRESCRIPTION, b"img")
    assert (await ctx.get.execute(PATIENT, view.photo.id)).photo.id == view.photo.id
    with pytest.raises(PhotoNotFoundError):
        await ctx.get.execute(OTHER, view.photo.id)

    await ctx.attach.execute(PATIENT, PRESCRIPTION, view.photo.id)
    listed = await ctx.listing.execute(PATIENT, PRESCRIPTION)
    assert [item.photo.id for item in listed] == [view.photo.id]
    with pytest.raises(PrescriptionNotFoundError):
        await ctx.listing.execute(OTHER, PRESCRIPTION)


async def test_attach_and_detach_are_idempotent_and_checked() -> None:
    ctx = make_ctx()
    view = await ctx.upload.execute(PATIENT, PhotoKind.PRESCRIPTION, b"img")
    await ctx.attach.execute(PATIENT, PRESCRIPTION, view.photo.id)
    await ctx.attach.execute(PATIENT, PRESCRIPTION, view.photo.id)  # repetir no falla
    assert len(await ctx.listing.execute(PATIENT, PRESCRIPTION)) == 1

    foreign_photo = await ctx.upload.execute(OTHER, PhotoKind.BOX, b"other")
    with pytest.raises(PhotoNotFoundError):  # receta propia, pero la foto es de otro paciente
        await ctx.attach.execute(PATIENT, PRESCRIPTION, foreign_photo.photo.id)
    with pytest.raises(PrescriptionNotFoundError):  # foto propia, pero la receta es de otro
        await ctx.attach.execute(OTHER, PRESCRIPTION, view.photo.id)
    with pytest.raises(PrescriptionNotFoundError):  # la receta no existe
        await ctx.attach.execute(PATIENT, uuid4(), view.photo.id)

    await ctx.detach.execute(PATIENT, PRESCRIPTION, view.photo.id)
    await ctx.detach.execute(PATIENT, PRESCRIPTION, view.photo.id)  # repetir no falla
    assert await ctx.listing.execute(PATIENT, PRESCRIPTION) == []
    assert view.photo.id in ctx.photos.items  # quitar de la receta no borra la foto


async def test_delete_removes_object_and_row_and_keeps_the_photo_if_storage_fails() -> None:
    ctx = make_ctx()
    view = await ctx.upload.execute(PATIENT, PhotoKind.BOX, b"img")
    with pytest.raises(PhotoNotFoundError):
        await ctx.delete.execute(OTHER, view.photo.id)

    await ctx.delete.execute(PATIENT, view.photo.id)
    assert ctx.storage.objects == {}
    assert ctx.photos.items == {}

    failing = make_ctx(storage=FakeStorage(fail_delete=True))
    stuck = await failing.upload.execute(PATIENT, PhotoKind.BOX, b"img")
    with pytest.raises(StorageUnavailableError):
        await failing.delete.execute(PATIENT, stuck.photo.id)
    assert stuck.photo.id in failing.photos.items  # sigue visible y se puede reintentar


async def test_purge_removes_only_old_unattached_photos() -> None:
    ctx = make_ctx()
    old_orphan, recent_orphan, old_attached = (
        old_photo(PATIENT, 10), old_photo(PATIENT, 1), old_photo(PATIENT, 10),
    )
    for photo in (old_orphan, recent_orphan, old_attached):
        await ctx.photos.add(photo)
        ctx.storage.objects[photo.storage_key] = b"x"
    await ctx.photos.attach(old_attached.id, PRESCRIPTION)

    assert await ctx.purge.execute() == 1

    assert set(ctx.photos.items) == {recent_orphan.id, old_attached.id}
    assert set(ctx.storage.objects) == {recent_orphan.storage_key, old_attached.storage_key}