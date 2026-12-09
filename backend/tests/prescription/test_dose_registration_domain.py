from datetime import UTC, date, datetime, time
from typing import Any
from uuid import uuid4

from app.contexts.prescription.domain.entities import DoseLog, Prescription, Schedule
from app.contexts.prescription.domain.next_dose import is_scheduled_occurrence
from app.contexts.prescription.domain.value_objects import (
    ClientEventId,
    Dosage,
    DoseStatus,
    MedicationName,
    PatientId,
    PrescriptionId,
    ScheduleId,
    Weekday,
    parse_timezone,
)


def make_prescription(**overrides: Any) -> Prescription:
    params: dict[str, Any] = {
        "patient_id": PatientId(uuid4()),
        "medication": MedicationName("Losartán 50 mg"),
        "dosage": Dosage(pills=1),
        "timezone": parse_timezone("America/Guayaquil"),
        "start_date": date(2026, 12, 1),
        "schedules": [Schedule.new(time(8, 0))],
    }
    params.update(overrides)
    return Prescription.create(**params)


def test_occurrence_accepts_the_exact_slot() -> None:
    schedule = Schedule.new(time(8, 0))
    prescription = make_prescription(schedules=[schedule])
    assert is_scheduled_occurrence(prescription, schedule, datetime(2026, 12, 4, 13, 0, tzinfo=UTC))


def test_occurrence_rejects_a_different_time() -> None:
    schedule = Schedule.new(time(8, 0))
    prescription = make_prescription(schedules=[schedule])
    assert not is_scheduled_occurrence(
        prescription, schedule, datetime(2026, 12, 4, 13, 1, tzinfo=UTC)
    )


def test_occurrence_rejects_other_weekdays_and_dates_outside_validity() -> None:
    monday_only = Schedule.new(time(8, 0), {Weekday.MONDAY})
    prescription = make_prescription(
        schedules=[monday_only], start_date=date(2026, 12, 1), end_date=date(2026, 12, 31)
    )

    def check(day: int, month: int, year: int = 2026) -> bool:
        instant = datetime(year, month, day, 13, 0, tzinfo=UTC)
        return is_scheduled_occurrence(prescription, monday_only, instant)

    assert not check(4, 12)  # viernes
    assert check(7, 12)  # lunes dentro de la vigencia
    assert not check(30, 11)  # lunes antes del inicio
    assert not check(4, 1, 2027)  # lunes después del fin


def test_occurrence_handles_daylight_saving_time() -> None:
    schedule = Schedule.new(time(8, 0))
    prescription = make_prescription(
        schedules=[schedule],
        timezone=parse_timezone("America/New_York"),
        start_date=date(2026, 3, 1),
    )
    assert is_scheduled_occurrence(prescription, schedule, datetime(2026, 3, 8, 12, 0, tzinfo=UTC))
    assert not is_scheduled_occurrence(
        prescription, schedule, datetime(2026, 3, 8, 13, 0, tzinfo=UTC)
    )


def test_same_event_ignores_internal_id_but_detects_changes() -> None:
    params: dict[str, Any] = {
        "prescription_id": PrescriptionId(uuid4()),
        "schedule_id": ScheduleId(uuid4()),
        "client_event_id": ClientEventId(uuid4()),
        "status": DoseStatus.TAKEN,
        "scheduled_for": datetime(2026, 12, 4, 13, 0, tzinfo=UTC),
        "recorded_at": datetime(2026, 12, 4, 13, 5, tzinfo=UTC),
    }
    original = DoseLog.register(**params)
    retry = DoseLog.register(**params)
    changed = DoseLog.register(**{**params, "status": DoseStatus.SKIPPED})
    assert original.id != retry.id
    assert original.same_event_as(retry)
    assert not original.same_event_as(changed)


def test_covers_ignores_active_flag_but_is_active_on_does_not() -> None:
    prescription = make_prescription()
    prescription.deactivate()
    assert prescription.covers(date(2026, 12, 5))
    assert not prescription.is_active_on(date(2026, 12, 5))