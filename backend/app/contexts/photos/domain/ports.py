from typing import Protocol
from uuid import UUID

from app.contexts.photos.domain.models import ProcessedImage


class ImageProcessorPort(Protocol):
    async def process(self, raw: bytes) -> ProcessedImage:
        """Valida, orienta, reduce y limpia la imagen. Lanza InvalidImageError."""


class PhotoStoragePort(Protocol):
    """Lanza StorageUnavailableError si el almacenamiento falla o no está configurado."""

    async def put(self, key: str, data: bytes, content_type: str) -> None: ...

    async def delete(self, key: str) -> None:
        """Idempotente: borrar algo que no existe no es un error."""

    async def get(self, key: str) -> bytes: ...

    def presigned_url(self, key: str, expires_seconds: int) -> str: ...


class PrescriptionOwnershipPort(Protocol):
    """Pregunta al contexto de recetas (adaptador en app/integrations)."""

    async def belongs_to(self, patient_id: UUID, prescription_id: UUID) -> bool: ...