import logging
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from app.contexts.photos.domain.exceptions import (
    PhotoLimitReachedError,
    PhotoNotFoundError,
    PrescriptionNotFoundError,
    StorageUnavailableError,
)
from app.contexts.photos.domain.models import Photo, PhotoKind
from app.contexts.photos.domain.ports import (
    ImageProcessorPort,
    PhotoStoragePort,
    PrescriptionOwnershipPort,
)
from app.contexts.photos.domain.repositories import PhotoRepository
from app.core.clock import Clock
from app.core.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PhotoView:
    photo: Photo
    url: str  # URL firmada de vida corta
    url_expires_at: datetime


def _view(photo: Photo, storage: PhotoStoragePort, clock: Clock, ttl_seconds: int) -> PhotoView:
    return PhotoView(
        photo=photo,
        url=storage.presigned_url(photo.storage_key, ttl_seconds),
        url_expires_at=clock.now() + timedelta(seconds=ttl_seconds),
    )


async def _owned_photo(photos: PhotoRepository, patient_id: UUID, photo_id: UUID) -> Photo:
    photo = await photos.get(photo_id)
    if photo is None or photo.patient_id != patient_id:
        raise PhotoNotFoundError("Photo not found")
    return photo


async def _ensure_prescription(
    ownership: PrescriptionOwnershipPort, patient_id: UUID, prescription_id: UUID
) -> None:
    if not await ownership.belongs_to(patient_id, prescription_id):
        raise PrescriptionNotFoundError("Prescription not found")


class UploadPhotoUseCase:
    def __init__(
        self,
        photos: PhotoRepository,
        storage: PhotoStoragePort,
        processor: ImageProcessorPort,
        uow: UnitOfWork,
        clock: Clock,
        *,
        max_per_patient: int = 60,
        url_ttl_seconds: int = 300,
    ) -> None:
        self._photos = photos
        self._storage = storage
        self._processor = processor
        self._uow = uow
        self._clock = clock
        self._max_per_patient = max_per_patient
        self._ttl = url_ttl_seconds

    async def execute(self, patient_id: UUID, kind: PhotoKind, raw: bytes) -> PhotoView:
        if await self._photos.count_for_patient(patient_id) >= self._max_per_patient:
            raise PhotoLimitReachedError(f"A patient cannot have more than {self._max_per_patient} photos")
        image = await self._processor.process(raw)
        photo_id = uuid4()
        photo = Photo(
            id=photo_id,
            patient_id=patient_id,
            kind=kind,
            storage_key=f"{patient_id}/{photo_id}.jpg",  # el procesador siempre devuelve JPEG
            content_type=image.content_type,
            size_bytes=len(image.data),
            width=image.width,
            height=image.height,
            created_at=self._clock.now(),
        )
        await self._photos.add(photo)
        await self._storage.put(photo.storage_key, image.data, image.content_type)
        try:
            await self._uow.commit()
        except Exception:
            with suppress(StorageUnavailableError):  # no dejar un objeto sin fila
                await self._storage.delete(photo.storage_key)
            raise
        return _view(photo, self._storage, self._clock, self._ttl)


class GetPhotoUseCase:
    def __init__(
        self, photos: PhotoRepository, storage: PhotoStoragePort, clock: Clock, url_ttl_seconds: int
    ) -> None:
        self._photos = photos
        self._storage = storage
        self._clock = clock
        self._ttl = url_ttl_seconds

    async def execute(self, patient_id: UUID, photo_id: UUID) -> PhotoView:
        photo = await _owned_photo(self._photos, patient_id, photo_id)
        return _view(photo, self._storage, self._clock, self._ttl)


class ListPrescriptionPhotosUseCase:
    def __init__(
        self,
        photos: PhotoRepository,
        ownership: PrescriptionOwnershipPort,
        storage: PhotoStoragePort,
        clock: Clock,
        url_ttl_seconds: int,
    ) -> None:
        self._photos = photos
        self._ownership = ownership
        self._storage = storage
        self._clock = clock
        self._ttl = url_ttl_seconds

    async def execute(self, patient_id: UUID, prescription_id: UUID) -> list[PhotoView]:
        await _ensure_prescription(self._ownership, patient_id, prescription_id)
        photos = await self._photos.list_for_prescription(prescription_id)
        return [_view(photo, self._storage, self._clock, self._ttl) for photo in photos]


class AttachPhotoUseCase:
    def __init__(
        self, photos: PhotoRepository, ownership: PrescriptionOwnershipPort, uow: UnitOfWork
    ) -> None:
        self._photos = photos
        self._ownership = ownership
        self._uow = uow

    async def execute(self, patient_id: UUID, prescription_id: UUID, photo_id: UUID) -> None:
        await _ensure_prescription(self._ownership, patient_id, prescription_id)
        await _owned_photo(self._photos, patient_id, photo_id)
        await self._photos.attach(photo_id, prescription_id)
        await self._uow.commit()


class DetachPhotoUseCase:
    def __init__(
        self, photos: PhotoRepository, ownership: PrescriptionOwnershipPort, uow: UnitOfWork
    ) -> None:
        self._photos = photos
        self._ownership = ownership
        self._uow = uow

    async def execute(self, patient_id: UUID, prescription_id: UUID, photo_id: UUID) -> None:
        await _ensure_prescription(self._ownership, patient_id, prescription_id)
        await self._photos.detach(photo_id, prescription_id)
        await self._uow.commit()


class DeletePhotoUseCase:
    def __init__(self, photos: PhotoRepository, storage: PhotoStoragePort, uow: UnitOfWork) -> None:
        self._photos = photos
        self._storage = storage
        self._uow = uow

    async def execute(self, patient_id: UUID, photo_id: UUID) -> None:
        photo = await _owned_photo(self._photos, patient_id, photo_id)
        # Primero el objeto: si B2 falla, la foto sigue visible y se puede reintentar
        await self._storage.delete(photo.storage_key)
        await self._photos.delete(photo.id)
        await self._uow.commit()


class PurgeOrphanPhotosUseCase:
    """Borra las fotos que llevan días sin enlazarse a ninguna receta."""

    def __init__(
        self,
        photos: PhotoRepository,
        storage: PhotoStoragePort,
        uow: UnitOfWork,
        clock: Clock,
        max_age: timedelta,
        batch: int = 100,
    ) -> None:
        self._photos = photos
        self._storage = storage
        self._uow = uow
        self._clock = clock
        self._max_age = max_age
        self._batch = batch

    async def execute(self) -> int:
        orphans = await self._photos.list_orphans(self._clock.now() - self._max_age, self._batch)
        purged = 0
        for photo in orphans:
            try:
                await self._storage.delete(photo.storage_key)
            except StorageUnavailableError:
                logger.warning("Could not delete orphan photo %s; it will be retried", photo.id)
                continue
            await self._photos.delete(photo.id)
            purged += 1
        if purged:
            await self._uow.commit()
            logger.info("Purged %d orphan photos", purged)
        return purged