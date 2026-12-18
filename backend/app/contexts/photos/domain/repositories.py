from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.contexts.photos.domain.models import Photo


class PhotoRepository(Protocol):
    async def add(self, photo: Photo) -> None: ...

    async def get(self, photo_id: UUID) -> Photo | None: ...

    async def count_for_patient(self, patient_id: UUID) -> int: ...

    async def list_for_prescription(self, prescription_id: UUID) -> list[Photo]:
        """Más recientes primero."""

    async def attach(self, photo_id: UUID, prescription_id: UUID) -> None:
        """Idempotente."""

    async def detach(self, photo_id: UUID, prescription_id: UUID) -> None:
        """Idempotente."""

    async def delete(self, photo_id: UUID) -> None: ...

    async def list_orphans(self, before: datetime, limit: int) -> list[Photo]:
        """Fotos anteriores a `before` que no están enlazadas a ninguna receta."""