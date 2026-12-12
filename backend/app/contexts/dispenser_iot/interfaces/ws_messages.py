from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, TypeAdapter

from app.contexts.dispenser_iot.application.device_events import (
    DeviceEvent,
    DoseDispensedReported,
    DoseTakenReported,
    HeartbeatReceived,
    JamReported,
)
from app.contexts.dispenser_iot.domain.value_objects import OperationalState


class HeartbeatPayload(BaseModel):
    battery_percent: int = Field(strict=True, ge=0, le=100)
    state: OperationalState


class DosePayload(BaseModel):
    dose_id: UUID


class JamPayload(BaseModel):
    dose_id: UUID | None = None


class _Envelope(BaseModel):
    # El dispositivo puede omitir id y sent_at; el servidor usa su propia hora
    id: UUID | None = None
    sent_at: AwareDatetime | None = None


class HeartbeatMessage(_Envelope):
    type: Literal["TELEMETRY_HEARTBEAT"]
    payload: HeartbeatPayload


class DoseDispensedMessage(_Envelope):
    type: Literal["DOSE_DISPENSED"]
    payload: DosePayload


class DoseTakenMessage(_Envelope):
    type: Literal["DOSE_TAKEN"]
    payload: DosePayload


class JamDetectedMessage(_Envelope):
    type: Literal["JAM_DETECTED"]
    payload: JamPayload


DeviceMessage = Annotated[
    HeartbeatMessage | DoseDispensedMessage | DoseTakenMessage | JamDetectedMessage,
    Field(discriminator="type"),
]
_ADAPTER: TypeAdapter[DeviceMessage] = TypeAdapter(DeviceMessage)


def parse_device_message(raw: str) -> DeviceMessage:
    """Lanza pydantic.ValidationError si el texto no cumple el contrato."""
    return _ADAPTER.validate_json(raw)


def to_event(message: DeviceMessage) -> DeviceEvent:
    match message:
        case HeartbeatMessage():
            return HeartbeatReceived(
                battery_percent=message.payload.battery_percent, state=message.payload.state
            )
        case DoseDispensedMessage():
            return DoseDispensedReported(dose_id=message.payload.dose_id)
        case DoseTakenMessage():
            return DoseTakenReported(dose_id=message.payload.dose_id)
        case JamDetectedMessage():
            return JamReported(dose_id=message.payload.dose_id)
        case _:
            raise TypeError(f"Unsupported message: {type(message).__name__}")