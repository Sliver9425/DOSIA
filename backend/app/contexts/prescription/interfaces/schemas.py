from datetime import date, datetime, time
from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.contexts.prescription.application.dto import NextDoseSlot
from app.contexts.prescription.domain.entities import DoseLog, Prescription
from app.contexts.prescription.domain.value_objects import (
    EVERY_DAY,
    MAX_SCHEDULES_PER_PRESCRIPTION,
    DoseSource,
    DoseStatus,
    PillColor,
    Weekday,
)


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
    nickname: str | None
    purpose: str | None
    color: PillColor | None
    display_name: str


class NextDoseSlotResponse(BaseModel):
    scheduled_for: datetime  # UTC; usar tal cual al registrar la toma
    items: list[NextDoseItemResponse]
    is_overdue: bool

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
                    nickname=item.nickname,
                    purpose=item.purpose,
                    color=item.color,
                    display_name=item.display_name,
                )
                for item in slot.items
            ],
            is_overdue=slot.is_overdue,
        )


class NextDoseResponse(BaseModel):
    next_dose: NextDoseSlotResponse | None


class ScheduleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dose_time: time = Field(description="Hora local de la toma, formato HH:MM")
    days: list[Weekday] = Field(
        default_factory=lambda: sorted(EVERY_DAY),
        min_length=1,
        max_length=7,
        description="Días de la semana: 0 = lunes ... 6 = domingo. Por defecto, todos",
    )


class CreatePrescriptionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    medication_name: str
    pills: int = Field(description="Pastillas por toma")
    strength: str | None = Field(default=None, description='Concentración, ej. "50 mg"')
    timezone: str = Field(description="Zona horaria IANA, ej. America/Guayaquil")
    start_date: date | None = Field(
        default=None, description="Por defecto, hoy en la zona horaria del paciente"
    )
    end_date: date | None = None
    nickname: str | None = Field(
        default=None, description='Cómo la llama la persona, ej. "La pastilla de la presión" (máx. 40)'
    )
    purpose: str | None = Field(
        default=None, description='Para qué sirve, en palabras sencillas, ej. "Para la presión" (máx. 80)'
    )
    color: PillColor | None = Field(
        default=None, description="Color con el que la app identifica el medicamento"
    )
    schedules: list[ScheduleRequest] = Field(
        min_length=1, max_length=MAX_SCHEDULES_PER_PRESCRIPTION
    )


class UpdatePrescriptionRequest(BaseModel):
    """`timezone` y `start_date` no se pueden editar. Un null explícito en
    strength, end_date, nickname, purpose o color los borra; omitirlos los deja
    como están."""

    model_config = ConfigDict(extra="forbid")

    medication_name: str | None = None
    pills: int | None = None
    strength: str | None = None
    end_date: date | None = None
    nickname: str | None = None
    purpose: str | None = None
    color: PillColor | None = None


class ScheduleResponse(BaseModel):
    id: UUID
    dose_time: time
    days: list[Weekday]


class PrescriptionResponse(BaseModel):
    id: UUID
    patient_id: UUID
    medication_name: str
    pills: int
    strength: str | None
    timezone: str
    start_date: date
    end_date: date | None
    active: bool
    nickname: str | None
    purpose: str | None
    color: PillColor | None
    display_name: str = Field(
        description="Nombre para mostrar en grande: el alias si existe y, si no, el del medicamento"
    )
    schedules: list[ScheduleResponse]

    @classmethod
    def from_domain(cls, prescription: Prescription) -> Self:
        return cls(
            id=prescription.id,
            patient_id=prescription.patient_id,
            medication_name=prescription.medication.value,
            pills=prescription.dosage.pills,
            strength=prescription.dosage.strength,
            timezone=prescription.timezone.key,
            start_date=prescription.start_date,
            end_date=prescription.end_date,
            active=prescription.active,
            nickname=prescription.presentation.nickname,
            purpose=prescription.presentation.purpose,
            color=prescription.presentation.color,
            display_name=prescription.display_name,
            schedules=[
                ScheduleResponse(id=s.id, dose_time=s.dose_time, days=sorted(s.days))
                for s in prescription.schedules
            ],
        )