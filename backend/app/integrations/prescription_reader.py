from datetime import timedelta
from functools import lru_cache
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.assistant.domain.exceptions import AssistantUnavailableError
from app.contexts.assistant.domain.models import ChatMessage, ChatRole, LLMRequest
from app.contexts.assistant.domain.rag_ports import CompletionPort
from app.contexts.assistant.interfaces.dependencies import get_vision_gateway
from app.contexts.photos.domain.ports import PhotoStoragePort
from app.contexts.photos.domain.repositories import PhotoRepository
from app.contexts.photos.infrastructure.repositories import SqlAlchemyPhotoRepository
from app.contexts.photos.interfaces.dependencies import get_photo_storage
from app.contexts.prescription_reader.application.read_prescription import (
    ReadPrescriptionPhotoUseCase,
)
from app.contexts.prescription_reader.domain.exceptions import (
    DraftUnavailableError,
    PhotoNotFoundError,
)
from app.contexts.prescription_reader.domain.models import PhotoImage, VisionAnswer
from app.core.clock import SystemClock
from app.core.config import get_settings
from app.core.rate_limit import FailureRateLimiter


class PhotoImageSourceAdapter:
    """Implementa PhotoImageSource (puerto del lector) con el contexto de fotos."""

    def __init__(self, photos: PhotoRepository, storage: PhotoStoragePort) -> None:
        self._photos = photos
        self._storage = storage

    async def load(self, patient_id: UUID, photo_id: UUID) -> PhotoImage:
        photo = await self._photos.get(photo_id)
        if photo is None or photo.patient_id != patient_id:
            raise PhotoNotFoundError("Photo not found")
        return PhotoImage(data=await self._storage.get(photo.storage_key), kind=photo.kind.value)


class AssistantVisionAdapter:
    """Implementa VisionPort (puerto del lector) con el gateway de visión del asistente."""

    def __init__(self, gateway: CompletionPort) -> None:
        self._gateway = gateway

    async def read(self, *, system: str, instruction: str, image: bytes) -> VisionAnswer:
        request = LLMRequest(
            messages=(
                ChatMessage(ChatRole.SYSTEM, system),
                ChatMessage(ChatRole.USER, instruction, images=(image,)),
            ),
            json_mode=False,  # no todos los modelos de visión admiten el modo JSON con imágenes
            temperature=0.0,
            max_tokens=1500,
        )
        try:
            response = await self._gateway.complete(request)
        except AssistantUnavailableError as exc:
            raise DraftUnavailableError("No AI provider can read the photo right now") from exc
        return VisionAnswer(text=response.text, provider=response.provider.value)


@lru_cache
def get_reader_limiter() -> FailureRateLimiter:
    """Cuota de lecturas por usuario. En memoria: un solo proceso."""
    return FailureRateLimiter(
        SystemClock(),
        max_failures=get_settings().prescription_reader_per_hour,
        window=timedelta(hours=1),
    )


def build_reader_use_case(session: AsyncSession) -> ReadPrescriptionPhotoUseCase:
    return ReadPrescriptionPhotoUseCase(
        PhotoImageSourceAdapter(SqlAlchemyPhotoRepository(session), get_photo_storage()),
        AssistantVisionAdapter(get_vision_gateway()),
        get_reader_limiter(),
    )