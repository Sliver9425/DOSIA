import logging
from uuid import UUID

from app.contexts.prescription_reader.application.draft_parsing import parse_draft
from app.contexts.prescription_reader.application.prompts import SYSTEM_PROMPT, instruction_for
from app.contexts.prescription_reader.domain.exceptions import (
    ConsentRequiredError,
    DraftQuotaExceededError,
)
from app.contexts.prescription_reader.domain.models import PrescriptionDraft
from app.contexts.prescription_reader.domain.ports import PhotoImageSource, VisionPort
from app.core.rate_limit import FailureRateLimiter

logger = logging.getLogger(__name__)


class ReadPrescriptionPhotoUseCase:
    """Prepara un BORRADOR a partir de una foto. No guarda nada: la persona lo revisa y lo corrige."""

    def __init__(
        self, images: PhotoImageSource, vision: VisionPort, limiter: FailureRateLimiter
    ) -> None:
        self._images = images
        self._vision = vision
        self._limiter = limiter

    async def execute(
        self, *, user_key: str, patient_id: UUID, photo_id: UUID, consent: bool
    ) -> PrescriptionDraft:
        if not consent:
            raise ConsentRequiredError("The person must accept that the photo is analyzed by AI")
        if self._limiter.is_blocked(user_key):
            raise DraftQuotaExceededError("Too many photo readings, try again later")
        self._limiter.record_failure(user_key)  # se usa como cuota: cada intento cuenta

        image = await self._images.load(patient_id, photo_id)
        answer = await self._vision.read(
            system=SYSTEM_PROMPT, instruction=instruction_for(image.kind), image=image.data
        )
        medications = parse_draft(answer.text, image.kind)
        # Nunca se registra el contenido de la foto ni la respuesta: son datos de salud
        logger.info("Photo read by %s: %d medications", answer.provider, len(medications))
        return PrescriptionDraft(medications, answer.provider)