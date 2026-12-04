from datetime import UTC, date, time
from typing import Any
from uuid import uuid4

import pytest

from app.contexts.prescription.domain.entities import Prescription, Schedule
from app.contexts.prescription.domain.exceptions import (
    BusinessRuleViolationError,
    InvalidValueError,
    ScheduleConflictError,
    ScheduleNotFoundError,
)
from app.contexts.prescription.domain.value_objects import (
    MAX_PILLS_PER_DOSE,
    Dosage,
    MedicationName,
    PatientId,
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


def test_medication_name_is_normalized() -> None:
    assert MedicationName("  Losartán   50 mg ").value == "Losartán 50 mg"


def test_medication_name_rejects_blank() -> None:
    with pytest.raises(InvalidValueError):
        MedicationName("   ")


def test_dosage_rejects_out_of_range_pills() -> None:
    with pytest.raises(InvalidValueError):
        Dosage(pills=0)
    with pytest.raises(InvalidValueError):
        Dosage(pills=MAX_PILLS_PER_DOSE + 1)


def test_schedule_normalizes_time_and_requires_days() -> None:
    schedule = Schedule.new(time(8, 30, 45), {Weekday.MONDAY})
    assert schedule.dose_time == time(8, 30)
    with pytest.raises(InvalidValueError):
        Schedule.new(time(8, 0), set())
    with pytest.raises(InvalidValueError):
        Schedule.new(time(8, 0, tzinfo=UTC))


def test_schedules_overlap_only_with_same_time_and_shared_days() -> None:
    base = Schedule.new(time(8, 0), {Weekday.MONDAY, Weekday.TUESDAY})
    same_time_shared_day = Schedule.new(time(8, 0), {Weekday.TUESDAY})
    same_time_other_day = Schedule.new(time(8, 0), {Weekday.SUNDAY})
    other_time = Schedule.new(time(20, 0), {Weekday.MONDAY})
    assert base.overlaps(same_time_shared_day)
    assert not base.overlaps(same_time_other_day)
    assert not base.overlaps(other_time)


def test_parse_timezone_validates_iana_names() -> None:
    assert parse_timezone("America/Guayaquil").key == "America/Guayaquil"
    with pytest.raises(InvalidValueError):
        parse_timezone("Mars/Olympus")


def test_prescription_requires_at_least_one_schedule() -> None:
    with pytest.raises(BusinessRuleViolationError):
        make_prescription(schedules=[])


def test_prescription_rejects_end_date_before_start_date() -> None:
    with pytest.raises(InvalidValueError):
        make_prescription(end_date=date(2026, 11, 30))


def test_add_schedule_rejects_conflicting_slot() -> None:
    prescription = make_prescription()
    with pytest.raises(ScheduleConflictError):
        prescription.add_schedule(Schedule.new(time(8, 0), {Weekday.MONDAY}))


def test_add_schedule_accepts_different_time() -> None:
    prescription = make_prescription()
    prescription.add_schedule(Schedule.new(time(20, 0)))
    assert [s.dose_time for s in prescription.schedules] == [time(8, 0), time(20, 0)]


def test_remove_schedule_cannot_leave_prescription_empty() -> None:
    prescription = make_prescription()
    with pytest.raises(BusinessRuleViolationError):
        prescription.remove_schedule(prescription.schedules[0].id)


def test_remove_schedule_removes_existing_and_rejects_unknown() -> None:
    prescription = make_prescription(
        schedules=[Schedule.new(time(8, 0)), Schedule.new(time(20, 0))]
    )
    first = prescription.schedules[0]
    prescription.remove_schedule(first.id)
    assert len(prescription.schedules) == 1
    with pytest.raises(ScheduleNotFoundError):
        prescription.remove_schedule(first.id)


def test_is_active_on_respects_dates_and_active_flag() -> None:
    prescription = make_prescription(end_date=date(2026, 12, 10))
    assert not prescription.is_active_on(date(2026, 11, 30))
    assert prescription.is_active_on(date(2026, 12, 1))
    assert prescription.is_active_on(date(2026, 12, 10))
    assert not prescription.is_active_on(date(2026, 12, 11))
    prescription.deactivate()
    assert not prescription.is_active_on(date(2026, 12, 5))