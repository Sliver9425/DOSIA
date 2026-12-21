from typing import Protocol
from uuid import UUID

from app.contexts.prescription_reader.domain.models import PhotoImage, VisionAnswer


class PhotoImageSource(Protocol):
    """Lanza PhotoNotFoundError si la foto no existe o no es del paciente."""

    async def load(self, patient_id: UUID, photo_id: UUID) -> PhotoImage: ...


class VisionPort(Protocol):
    """Lanza DraftUnavailableError si ningún proveedor puede responder."""

    async def read(self, *, system: str, instruction: str, image: bytes) -> VisionAnswer: ...