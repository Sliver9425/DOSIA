from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field

from app.contexts.dispenser_iot.application.registrations import RegistrationResult
from app.contexts.dispenser_iot.domain.entities import DispenserRegistration
from app.contexts.dispenser_iot.domain.value_objects import MAX_DISPENSER_NAME_LENGTH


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