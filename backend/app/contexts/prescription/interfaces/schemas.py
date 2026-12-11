from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict

from app.contexts.prescription.domain.entities import DoseLog
from app.contexts.prescription.domain.value_objects import DoseSource, DoseStatus
from app.contexts.prescription.application.dto import NextDoseSlot


class RegisterDoseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_event_id: UUID
    schedule_id: UUID
    status: Literal["taken", "skipped"]
    scheduled_for: AwareDatetime  # exactamente el valor que devolvió la próxima toma
    recorded_at: AwareDatetime  # momento real en el celular, con zona horaria


class DoseLogResponse(BaseModel):
    id: UUID
    prescription_id: UUID
    schedule_id: UUID
    client_event_id: UUID
    status: DoseStatus
    scheduled_for: datetime
    recorded_at: datetime
    source: DoseSource

    @classmethod
    def from_domain(cls, dose_log: DoseLog) -> Self:
        return cls(
            id=dose_log.id,
            prescription_id=dose_log.prescription_id,
            schedule_id=dose_log.schedule_id,
            client_event_id=dose_log.client_event_id,
            status=dose_log.status,
            scheduled_for=dose_log.scheduled_for,
            recorded_at=dose_log.recorded_at,
            source=dose_log.source,
        )


class NextDoseItemResponse(BaseModel):
    prescription_id: UUID
    schedule_id: UUID
    medication: str
    pills: int
    strength: str | None


class NextDoseSlotResponse(BaseModel):
    scheduled_for: datetime  # UTC; usar tal cual al registrar la toma
    items: list[NextDoseItemResponse]

    @classmethod
    def from_domain(cls, slot: NextDoseSlot) -> Self:
        return cls(
            scheduled_for=slot.scheduled_for,
            items=[
                NextDoseItemResponse(
                    prescription_id=item.prescription_id,
                    schedule_id=item.schedule_id,
                    medication=item.medication,
                    pills=item.pills,
                    strength=item.strength,
                )
                for item in slot.items
            ],
        )


class NextDoseResponse(BaseModel):
    next_dose: NextDoseSlotResponse | None