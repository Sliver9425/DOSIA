from datetime import time
from typing import Annotated, Literal, Self
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from app.contexts.prescription_reader.application.read_prescription import (
    ReadPrescriptionPhotoUseCase,
)
from app.contexts.prescription_reader.domain.models import (
    Confidence,
    DraftMedication,
    PrescriptionDraft,
)
from app.contexts.prescription_reader.interfaces.dependencies import get_reader_use_case
from app.core.schemas import ErrorResponse
from app.core.security import CurrentUser
from app.integrations.access import ActingPatient

router = APIRouter(prefix="/photos", tags=["prescription-reader"])

ReaderDep = Annotated[ReadPrescriptionPhotoUseCase, Depends(get_reader_use_case)]
NOTICE = (
    "Borrador generado por IA a partir de la foto. Puede tener errores: "
    "revisa cada dato con la receta antes de guardar."
)


class DraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consent: bool = Field(
        description="Debe ser true: la persona acepta que la foto sea analizada por un modelo de IA"
    )


class DraftMedicationResponse(BaseModel):
    name: str
    strength: str | None
    pills: int | None = Field(description="Pastillas por toma. null en fotos de cajas")
    times: list[time] = Field(description="Horas leídas o propuestas (ver `notes`)")
    days: list[int] = Field(description="0 = lunes ... 6 = domingo")
    duration_days: int | None = Field(description="La app calcula `end_date` a partir de `start_date`")
    confidence: Confidence
    notes: list[str] = Field(description="Qué se supuso o no se pudo leer; mostrar siempre")

    @classmethod
    def from_domain(cls, medication: DraftMedication) -> Self:
        return cls(
            name=medication.name,
            strength=medication.strength,
            pills=medication.pills,
            times=list(medication.times),
            days=list(medication.days),
            duration_days=medication.duration_days,
            confidence=medication.confidence,
            notes=list(medication.notes),
        )


class DraftResponse(BaseModel):
    is_draft: Literal[True] = True
    notice: str = NOTICE
    provider_used: str
    medications: list[DraftMedicationResponse]

    @classmethod
    def from_domain(cls, draft: PrescriptionDraft) -> Self:
        return cls(
            provider_used=draft.provider_used,
            medications=[DraftMedicationResponse.from_domain(m) for m in draft.medications],
        )


@router.post(
    "/{photo_id}/prescription-draft",
    response_model=DraftResponse,
    summary="Preparar un borrador de receta a partir de una foto (con IA)",
    description=(
        "Lee la foto de una receta o de una caja y propone los medicamentos. **No guarda nada**: "
        "la app debe mostrar el borrador junto a la foto, dejar que la persona lo corrija y "
        "crear la receta con el endpoint de recetas. Requiere `consent: true` en cada llamada. "
        "Un cuidador vinculado debe indicar `patient_id` en la consulta. "
        "Máximo 10 lecturas por hora."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "photo_not_found"},
        422: {"model": ErrorResponse, "description": "consent_required, unreadable_photo"},
        429: {"model": ErrorResponse, "description": "draft_quota_exceeded"},
        503: {"model": ErrorResponse, "description": "draft_unavailable, storage_unavailable"},
    },
)
async def create_draft(
    photo_id: UUID,
    body: DraftRequest,
    patient_id: ActingPatient,
    user: CurrentUser,
    use_case: ReaderDep,
) -> DraftResponse:
    draft = await use_case.execute(
        user_key=str(user.user_id),
        patient_id=patient_id,
        photo_id=photo_id,
        consent=body.consent,
    )
    return DraftResponse.from_domain(draft)