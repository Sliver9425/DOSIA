from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict

from app.contexts.prescription.domain.entities import DoseLog
from app.contexts.prescription.domain.value_objects import DoseSource, DoseStatus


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