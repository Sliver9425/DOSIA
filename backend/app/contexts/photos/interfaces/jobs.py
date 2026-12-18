from datetime import timedelta

from app.contexts.photos.application.photos import PurgeOrphanPhotosUseCase
from app.contexts.photos.infrastructure.b2_storage import UnconfiguredPhotoStorage
from app.contexts.photos.infrastructure.repositories import SqlAlchemyPhotoRepository
from app.contexts.photos.interfaces.dependencies import get_photo_storage
from app.core.clock import SystemClock
from app.core.config import get_settings
from app.core.database import SqlAlchemyUnitOfWork, get_session_factory


async def purge_orphan_photos() -> None:
    storage = get_photo_storage()
    if isinstance(storage, UnconfiguredPhotoStorage):
        return  # sin almacenamiento no hay nada que limpiar
    max_age = timedelta(days=get_settings().photo_orphan_days)
    async with get_session_factory()() as session:
        await PurgeOrphanPhotosUseCase(
            SqlAlchemyPhotoRepository(session),
            storage,
            SqlAlchemyUnitOfWork(session),
            SystemClock(),
            max_age,
        ).execute()