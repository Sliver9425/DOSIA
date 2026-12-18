from dataclasses import dataclass
from functools import lru_cache

from app.contexts.photos.application.photos import (
    AttachPhotoUseCase,
    DeletePhotoUseCase,
    DetachPhotoUseCase,
    GetPhotoUseCase,
    ListPrescriptionPhotosUseCase,
    UploadPhotoUseCase,
)
from app.contexts.photos.domain.ports import PhotoStoragePort
from app.contexts.photos.infrastructure.b2_storage import B2PhotoStorage, UnconfiguredPhotoStorage
from app.contexts.photos.infrastructure.pillow_processor import PillowImageProcessor
from app.contexts.photos.infrastructure.repositories import SqlAlchemyPhotoRepository
from app.core.config import get_settings
from app.core.database import SqlAlchemyUnitOfWork
from app.core.deps import ClockDep, SessionDep
from app.integrations.photo_ownership import build_prescription_ownership


@lru_cache
def get_photo_storage() -> PhotoStoragePort:
    settings = get_settings()
    if not (settings.b2_endpoint_url and settings.b2_key_id and settings.b2_application_key and settings.b2_bucket):
        return UnconfiguredPhotoStorage()
    return B2PhotoStorage(
        endpoint_url=settings.b2_endpoint_url,
        region=settings.b2_region,
        key_id=settings.b2_key_id,
        application_key=settings.b2_application_key,
        bucket=settings.b2_bucket,
    )


@dataclass(frozen=True, slots=True)
class PhotoUseCases:
    upload: UploadPhotoUseCase
    get: GetPhotoUseCase
    list_for_prescription: ListPrescriptionPhotosUseCase
    attach: AttachPhotoUseCase
    detach: DetachPhotoUseCase
    delete: DeletePhotoUseCase


def get_photo_use_cases(session: SessionDep, clock: ClockDep) -> PhotoUseCases:
    settings = get_settings()
    photos = SqlAlchemyPhotoRepository(session)
    storage = get_photo_storage()
    uow = SqlAlchemyUnitOfWork(session)
    ownership = build_prescription_ownership(session)
    ttl = settings.photo_url_ttl_seconds
    return PhotoUseCases(
        upload=UploadPhotoUseCase(
            photos,
            storage,
            PillowImageProcessor(),
            uow,
            clock,
            max_per_patient=settings.photo_max_per_patient,
            url_ttl_seconds=ttl,
        ),
        get=GetPhotoUseCase(photos, storage, clock, ttl),
        list_for_prescription=ListPrescriptionPhotosUseCase(photos, ownership, storage, clock, ttl),
        attach=AttachPhotoUseCase(photos, ownership, uow),
        detach=DetachPhotoUseCase(photos, ownership, uow),
        delete=DeletePhotoUseCase(photos, storage, uow),
    )