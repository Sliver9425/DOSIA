from datetime import UTC, date, datetime, time
from uuid import uuid4

from app.contexts.prescription.domain.entities import DoseLog, Prescription, Schedule
from app.contexts.prescription.domain.value_objects import (
    EVERY_DAY,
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
from app.contexts.prescription.infrastructure.mappers import (
    days_to_mask,
    dose_log_to_domain,
    dose_log_to_row,
    mask_to_days,
    prescription_to_domain,
    prescription_to_row,
)


def test_days_mask_roundtrip() -> None:
    days = frozenset({Weekday.MONDAY, Weekday.WEDNESDAY, Weekday.SUNDAY})
    assert days_to_mask(days) == 69  # bits 0, 2 y 6 = 1 + 4 + 64
    assert mask_to_days(69) == days
    assert days_to_mask(EVERY_DAY) == 127


def test_prescription_survives_a_row_roundtrip() -> None:
    prescription = Prescription.create(
        patient_id=PatientId(uuid4()),
        medication=MedicationName("Losartán 50 mg"),
        dosage=Dosage(pills=2, strength="50 mg"),
        timezone=parse_timezone("America/Guayaquil"),
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 31),
        schedules=[
            Schedule.new(time(8, 0), {Weekday.MONDAY, Weekday.FRIDAY}),
            Schedule.new(time(20, 30)),
        ],
    )
    restored = prescription_to_domain(prescription_to_row(prescription))
    assert restored == prescription  # misma identidad
    assert restored.medication == prescription.medication
    assert restored.dosage == prescription.dosage
    assert restored.timezone.key == "America/Guayaquil"
    assert (restored.start_date, restored.end_date) == (date(2026, 12, 1), date(2026, 12, 31))
    assert restored.active is True
    assert restored.schedules == prescription.schedules


def test_dose_log_survives_a_row_roundtrip() -> None:
    log = DoseLog.register(
        prescription_id=PrescriptionId(uuid4()),
        schedule_id=ScheduleId(uuid4()),
        client_event_id=ClientEventId(uuid4()),
        status=DoseStatus.SKIPPED,
        scheduled_for=datetime(2026, 12, 4, 13, 0, tzinfo=UTC),
        recorded_at=datetime(2026, 12, 4, 13, 5, tzinfo=UTC),
    )
    assert dose_log_to_domain(dose_log_to_row(log)) == log