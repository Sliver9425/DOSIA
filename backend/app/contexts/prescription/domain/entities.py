from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from typing import Self
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.contexts.prescription.domain.exceptions import (
    BusinessRuleViolationError,
    InvalidValueError,
    ScheduleConflictError,
    ScheduleNotFoundError,
)
from app.contexts.prescription.domain.value_objects import (
    EVERY_DAY,
    MAX_SCHEDULES_PER_PRESCRIPTION,
    ClientEventId,
    Dosage,
    DoseLogId,
    DoseSource,
    DoseStatus,
    MedicationName,
    PatientId,
    PrescriptionId,
    Presentation,
    ScheduleId,
    Weekday,
)


@dataclass(frozen=True, slots=True)
class Schedule:
    """Hora local de toma y días de la semana. Entidad interna del agregado Prescription."""

    id: ScheduleId
    dose_time: time
    days: frozenset[Weekday]

    def __post_init__(self) -> None:
        if self.dose_time.tzinfo is not None:
            raise InvalidValueError("dose_time must be a local time without timezone")
        object.__setattr__(self, "dose_time", self.dose_time.replace(second=0, microsecond=0))
        try:
            days = frozenset(Weekday(day) for day in self.days)
        except ValueError as exc:
            raise InvalidValueError("Invalid weekday") from exc
        if not days:
            raise InvalidValueError("A schedule needs at least one weekday")
        object.__setattr__(self, "days", days)

    @classmethod
    def new(cls, dose_time: time, days: Iterable[Weekday] = EVERY_DAY) -> Self:
        return cls(id=ScheduleId(uuid4()), dose_time=dose_time, days=frozenset(days))

    def overlaps(self, other: "Schedule") -> bool:
        return self.dose_time == other.dose_time and bool(self.days & other.days)


class Prescription:
    """Raíz del agregado. Toda modificación de horarios pasa por aquí."""

    def __init__(
        self,
        *,
        id: PrescriptionId,
        patient_id: PatientId,
        medication: MedicationName,
        dosage: Dosage,
        timezone: ZoneInfo,
        start_date: date,
        schedules: Iterable[Schedule],
        end_date: date | None = None,
        active: bool = True,
        monitored_since: datetime | None = None,
        presentation: Presentation | None = None,
    ) -> None:
        if end_date is not None and end_date < start_date:
            raise InvalidValueError("end_date cannot be before start_date")
        initial = list(schedules)
        if not initial:
            raise BusinessRuleViolationError("A prescription needs at least one schedule")
        if len(initial) > MAX_SCHEDULES_PER_PRESCRIPTION:
            raise BusinessRuleViolationError(
                f"A prescription cannot have more than {MAX_SCHEDULES_PER_PRESCRIPTION} schedules"
            )
        for index, schedule in enumerate(initial):
            for other in initial[index + 1 :]:
                if schedule.overlaps(other):
                    raise ScheduleConflictError("Schedules overlap in time and weekdays")

        self.id = id
        self.patient_id = patient_id
        self.medication = medication
        self.dosage = dosage
        self.timezone = timezone
        self.start_date = start_date
        self.end_date = end_date
        self.active = active
        self.presentation = presentation if presentation is not None else Presentation()
        self.monitored_since = (
            _to_utc(monitored_since, "monitored_since") if monitored_since else None
        )
        self._schedules = initial

    @classmethod
    def create(
        cls,
        *,
        patient_id: PatientId,
        medication: MedicationName,
        dosage: Dosage,
        timezone: ZoneInfo,
        start_date: date,
        schedules: Iterable[Schedule],
        end_date: date | None = None,
        monitored_since: datetime | None = None,
        presentation: Presentation | None = None,
    ) -> Self:
        return cls(
            id=PrescriptionId(uuid4()),
            patient_id=patient_id,
            medication=medication,
            dosage=dosage,
            timezone=timezone,
            start_date=start_date,
            end_date=end_date,
            schedules=schedules,
            monitored_since=monitored_since,
            presentation=presentation,
        )

    @property
    def schedules(self) -> tuple[Schedule, ...]:
        return tuple(sorted(self._schedules, key=lambda schedule: schedule.dose_time))

    @property
    def tracking_start(self) -> datetime:
        """Desde cuándo se vigila el cumplimiento: lo anterior nunca se marca como perdido."""
        if self.monitored_since is not None:
            return self.monitored_since
        return datetime.combine(self.start_date, time.min, tzinfo=self.timezone).astimezone(UTC)

    def add_schedule(self, schedule: Schedule) -> None:
        if len(self._schedules) >= MAX_SCHEDULES_PER_PRESCRIPTION:
            raise BusinessRuleViolationError(
                f"A prescription cannot have more than {MAX_SCHEDULES_PER_PRESCRIPTION} schedules"
            )
        for existing in self._schedules:
            if existing.id == schedule.id or existing.overlaps(schedule):
                raise ScheduleConflictError("Schedule overlaps an existing one")
        self._schedules.append(schedule)

    def remove_schedule(self, schedule_id: ScheduleId) -> None:
        remaining = [s for s in self._schedules if s.id != schedule_id]
        if len(remaining) == len(self._schedules):
            raise ScheduleNotFoundError(f"Schedule {schedule_id} not found")
        if not remaining:
            raise BusinessRuleViolationError("A prescription needs at least one schedule")
        self._schedules = remaining

    def rename_medication(self, medication: MedicationName) -> None:
        self.medication = medication

    @property
    def display_name(self) -> str:
        """El nombre que ve la persona: su alias o, si no tiene, el del medicamento."""
        return self.presentation.nickname or self.medication.value

    def change_presentation(self, presentation: Presentation) -> None:
        self.presentation = presentation

    def change_dosage(self, dosage: Dosage) -> None:
        self.dosage = dosage

    def set_end_date(self, end_date: date | None) -> None:
        if end_date is not None and end_date < self.start_date:
            raise InvalidValueError("end_date cannot be before start_date")
        self.end_date = end_date

    def deactivate(self) -> None:
        self.active = False

    def get_schedule(self, schedule_id: ScheduleId) -> Schedule:
        for schedule in self._schedules:
            if schedule.id == schedule_id:
                return schedule
        raise ScheduleNotFoundError(f"Schedule {schedule_id} not found")

    def covers(self, day: date) -> bool:
        """Vigencia por fechas, sin mirar el flag `active` (útil para el historial)."""
        return day >= self.start_date and (self.end_date is None or day <= self.end_date)

    def is_active_on(self, day: date) -> bool:
        return self.active and self.covers(day)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Prescription) and other.id == self.id

    def __hash__(self) -> int:
        return hash(self.id)


def _to_utc(value: datetime, field_name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValueError(f"{field_name} must be timezone-aware")
    return value.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class DoseLog:
    """Registro inmutable de una toma. Agregado propio, referencia la receta por ID."""

    id: DoseLogId
    prescription_id: PrescriptionId
    schedule_id: ScheduleId
    client_event_id: ClientEventId
    status: DoseStatus
    scheduled_for: datetime
    recorded_at: datetime
    source: DoseSource

    def __post_init__(self) -> None:
        object.__setattr__(self, "scheduled_for", _to_utc(self.scheduled_for, "scheduled_for"))
        object.__setattr__(self, "recorded_at", _to_utc(self.recorded_at, "recorded_at"))

    @classmethod
    def register(
        cls,
        *,
        prescription_id: PrescriptionId,
        schedule_id: ScheduleId,
        client_event_id: ClientEventId,
        status: DoseStatus,
        scheduled_for: datetime,
        recorded_at: datetime,
        source: DoseSource = DoseSource.APP,
    ) -> Self:
        return cls(
            id=DoseLogId(uuid4()),
            prescription_id=prescription_id,
            schedule_id=schedule_id,
            client_event_id=client_event_id,
            status=status,
            scheduled_for=scheduled_for,
            recorded_at=recorded_at,
            source=source,
        )

    def same_event_as(self, other: "DoseLog") -> bool:
        """Mismo contenido que otro registro (ignora el id interno)."""
        return (
            self.prescription_id == other.prescription_id
            and self.schedule_id == other.schedule_id
            and self.client_event_id == other.client_event_id
            and self.status == other.status
            and self.scheduled_for == other.scheduled_for
            and self.recorded_at == other.recorded_at
            and self.source == other.source
        )