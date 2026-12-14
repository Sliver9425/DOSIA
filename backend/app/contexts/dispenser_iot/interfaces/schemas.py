from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.contexts.dispenser_iot.application.registrations import RegistrationResult
from app.contexts.dispenser_iot.application.status import DispenserStatusView
from app.contexts.dispenser_iot.domain.entities import DispenseRequest, DispenserRegistration
from app.contexts.dispenser_iot.domain.value_objects import (
    COMPARTMENT_COUNT,
    MAX_DISPENSER_NAME_LENGTH,
    DispenseRequestStatus,
    DispenserStatus,
)


class RegisterDispenserRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=MAX_DISPENSER_NAME_LENGTH)


class DispenserResponse(BaseModel):
    device_id: str
    name: str
    registered_at: datetime

    @classmethod
    def from_domain(cls, registration: DispenserRegistration) -> Self:
        return cls(
            device_id=registration.id.value,
            name=registration.name.value,
            registered_at=registration.registered_at,
        )


class DispenserCredentialResponse(DispenserResponse):
    credential: str = Field(
        description="Credencial del dispositivo. Se muestra UNA sola vez: no se puede recuperar."
    )

    @classmethod
    def from_result(cls, result: RegistrationResult) -> Self:
        registration = result.registration
        return cls(
            device_id=registration.id.value,
            name=registration.name.value,
            registered_at=registration.registered_at,
            credential=result.credential,
        )


class DispenseOrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prescription_id: UUID
    schedule_id: UUID
    scheduled_for: AwareDatetime = Field(
        description="Exactamente el valor devuelto por `next-dose` para este medicamento"
    )
    compartment: int | None = Field(
        default=None, ge=1, le=COMPARTMENT_COUNT, description="Si es null, el pastillero elige"
    )


class DispenseOrderResponse(BaseModel):
    dose_id: UUID
    device_id: str
    prescription_id: UUID
    schedule_id: UUID
    scheduled_for: datetime
    pills: int
    status: DispenseRequestStatus
    requested_at: datetime

    @classmethod
    def from_domain(cls, request: DispenseRequest) -> Self:
        return cls(
            dose_id=request.id,
            device_id=request.device_id.value,
            prescription_id=request.prescription_id,
            schedule_id=request.schedule_id,
            scheduled_for=request.scheduled_for,
            pills=request.pills,
            status=request.status,
            requested_at=request.requested_at,
        )


class DispenserStatusResponse(BaseModel):
    device_id: str
    name: str
    status: DispenserStatus
    battery_percent: int | None
    battery_days_remaining: float | None = Field(
        description="Días de autonomía estimados. null si aún no hay datos suficientes"
    )
    last_seen_at: datetime | None

    @classmethod
    def from_view(cls, view: DispenserStatusView) -> Self:
        return cls(
            device_id=view.device_id.value,
            name=view.name,
            status=view.status,
            battery_percent=view.battery_percent,
            battery_days_remaining=view.battery_days_remaining,
            last_seen_at=view.last_seen_at,
        )