from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.contexts.caregiving.application.linking import InvitationResult
from app.contexts.caregiving.domain.entities import CareLink
from app.contexts.caregiving.domain.value_objects import MAX_NAME_LENGTH


class CreateInvitationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_name: str = Field(
        min_length=1,
        max_length=MAX_NAME_LENGTH,
        description='Nombre con el que el cuidador verá al paciente, ej. "Abuela Rosa"',
    )


class InvitationResponse(BaseModel):
    invitation_id: UUID
    patient_id: UUID
    code: str = Field(description="Código para el cuidador. Se muestra UNA sola vez")
    expires_at: datetime

    @classmethod
    def from_result(cls, result: InvitationResult) -> Self:
        return cls(
            invitation_id=result.invitation.id,
            patient_id=result.invitation.patient_id,
            code=result.code,
            expires_at=result.invitation.expires_at,
        )


class AcceptInvitationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=4, max_length=32)
    caregiver_name: str = Field(
        min_length=1,
        max_length=MAX_NAME_LENGTH,
        description='Nombre con el que el paciente verá al cuidador, ej. "María"',
    )


class CareLinkResponse(BaseModel):
    link_id: UUID
    patient_id: UUID
    patient_name: str
    caregiver_id: UUID
    caregiver_name: str
    created_at: datetime

    @classmethod
    def from_domain(cls, link: CareLink) -> Self:
        return cls(
            link_id=link.id,
            patient_id=link.patient_id,
            patient_name=link.patient_name.value,
            caregiver_id=link.caregiver_id,
            caregiver_name=link.caregiver_name.value,
            created_at=link.created_at,
        )