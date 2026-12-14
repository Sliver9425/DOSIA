from datetime import UTC, date, datetime, time
from typing import Any
from uuid import uuid4

import pytest

from app.contexts.prescription.domain.entities import Prescription, Schedule
from app.contexts.prescription.domain.exceptions import (
    BusinessRuleViolationError,
    InvalidValueError,
)
from app.contexts.prescription.domain.value_objects import (
    MAX_SCHEDULES_PER_PRESCRIPTION,
    Dosage,
    MedicationName,
    PatientId,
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


def hourly_schedules(count: int) -> list[Schedule]:
    return [Schedule.new(time(8 + hour, 0)) for hour in range(count)]


def test_prescription_details_can_be_updated() -> None:
    prescription = make_prescription()
    prescription.rename_medication(MedicationName("Enalapril 10 mg"))
    prescription.change_dosage(Dosage(pills=2, strength="10 mg"))
    assert prescription.medication.value == "Enalapril 10 mg"
    assert prescription.dosage == Dosage(pills=2, strength="10 mg")


def test_end_date_cannot_precede_start_date_but_can_be_cleared() -> None:
    prescription = make_prescription(end_date=date(2026, 12, 31))
    with pytest.raises(InvalidValueError):
        prescription.set_end_date(date(2026, 11, 30))
    assert prescription.end_date == date(2026, 12, 31)
    prescription.set_end_date(None)
    assert prescription.end_date is None


def test_schedule_count_is_capped() -> None:
    with pytest.raises(BusinessRuleViolationError):
        make_prescription(schedules=hourly_schedules(MAX_SCHEDULES_PER_PRESCRIPTION + 1))
    prescription = make_prescription(schedules=hourly_schedules(MAX_SCHEDULES_PER_PRESCRIPTION))
    with pytest.raises(BusinessRuleViolationError):
        prescription.add_schedule(Schedule.new(time(22, 0)))


def test_tracking_start_defaults_to_the_start_date_and_can_be_overridden() -> None:
    assert make_prescription().tracking_start == datetime(2026, 12, 1, 5, 0, tzinfo=UTC)  # 00:00 local
    since = datetime(2026, 12, 4, 20, 0, tzinfo=UTC)
    assert make_prescription(monitored_since=since).tracking_start == since