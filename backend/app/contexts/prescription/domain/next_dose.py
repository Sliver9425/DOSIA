from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.contexts.prescription.domain.entities import Prescription, Schedule
from app.contexts.prescription.domain.exceptions import InvalidValueError
from app.contexts.prescription.domain.value_objects import PrescriptionId, ScheduleId, Weekday

LOOKAHEAD_DAYS = 8  # cubre un ciclo semanal completo desde el día de referencia


@dataclass(frozen=True, slots=True)
class DoseOccurrence:
    prescription_id: PrescriptionId
    schedule_id: ScheduleId
    scheduled_for: datetime  # siempre UTC


def _local_to_utc(day: date, at: time, zone: ZoneInfo) -> datetime:
    # Horas ambiguas (fin de DST) usan la primera ocurrencia; las inexistentes
    # (inicio de DST) se desplazan según el offset previo. Ambos casos son aceptables.
    return datetime.combine(day, at, tzinfo=zone).astimezone(UTC)


def iter_occurrences(
    prescription: Prescription, after: datetime, *, days: int = LOOKAHEAD_DAYS
) -> Iterator[DoseOccurrence]:
    """Tomas de una receta en o después de `after`, en orden cronológico, dentro de `days` días."""
    if after.tzinfo is None or after.utcoffset() is None:
        raise InvalidValueError("after must be timezone-aware")
    if not prescription.active:
        return

    after_utc = after.astimezone(UTC)
    local_today = after_utc.astimezone(prescription.timezone).date()
    first_day = max(local_today, prescription.start_date)

    for offset in range(days):
        day = first_day + timedelta(days=offset)
        if prescription.end_date is not None and day > prescription.end_date:
            return
        candidates = [
            (when, schedule)
            for schedule in prescription.schedules
            if Weekday(day.weekday()) in schedule.days
            and (when := _local_to_utc(day, schedule.dose_time, prescription.timezone)) >= after_utc
        ]
        for when, schedule in sorted(candidates, key=lambda pair: pair[0]):
            yield DoseOccurrence(prescription.id, schedule.id, when)


def next_occurrence(prescription: Prescription, after: datetime) -> DoseOccurrence | None:
    """Próxima toma de una receta en o después de `after` (comparación inclusiva)."""
    return next(iter_occurrences(prescription, after), None)


def is_scheduled_occurrence(
    prescription: Prescription, schedule: Schedule, instant: datetime
) -> bool:
    """¿`instant` es exactamente una toma real de este horario?"""
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise InvalidValueError("instant must be timezone-aware")
    instant_utc = instant.astimezone(UTC)
    local_day = instant_utc.astimezone(prescription.timezone).date()
    if not prescription.covers(local_day):
        return False
    if Weekday(local_day.weekday()) not in schedule.days:
        return False
    return _local_to_utc(local_day, schedule.dose_time, prescription.timezone) == instant_utc