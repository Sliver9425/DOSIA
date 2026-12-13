from datetime import UTC, date, datetime, time, timedelta, timezone
from itertools import islice
from typing import Any
from uuid import uuid4

import pytest

from app.contexts.prescription.domain.entities import Prescription, Schedule
from app.contexts.prescription.domain.exceptions import InvalidValueError
from app.contexts.prescription.domain.next_dose import iter_occurrences, next_occurrence
from app.contexts.prescription.domain.value_objects import (
    Dosage,
    MedicationName,
    PatientId,
    Weekday,
    parse_timezone,
)

GUAYAQUIL = timezone(timedelta(hours=-5))  # Ecuador no tiene horario de verano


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


def test_returns_later_slot_of_the_same_day() -> None:
    morning, evening = Schedule.new(time(8, 0)), Schedule.new(time(20, 0))
    prescription = make_prescription(schedules=[morning, evening])
    result = next_occurrence(prescription, datetime(2026, 12, 4, 10, 0, tzinfo=GUAYAQUIL))
    assert result is not None
    assert result.schedule_id == evening.id
    assert result.scheduled_for == datetime(2026, 12, 5, 1, 0, tzinfo=UTC)


def test_rolls_over_to_next_day_after_last_slot() -> None:
    morning, evening = Schedule.new(time(8, 0)), Schedule.new(time(20, 0))
    prescription = make_prescription(schedules=[morning, evening])
    result = next_occurrence(prescription, datetime(2026, 12, 4, 21, 0, tzinfo=GUAYAQUIL))
    assert result is not None
    assert result.schedule_id == morning.id
    assert result.scheduled_for == datetime(2026, 12, 5, 13, 0, tzinfo=UTC)


def test_is_inclusive_at_the_exact_scheduled_instant() -> None:
    instant = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)  # 08:00 en Guayaquil
    result = next_occurrence(make_prescription(), instant)
    assert result is not None
    assert result.scheduled_for == instant


def test_respects_weekdays() -> None:
    prescription = make_prescription(schedules=[Schedule.new(time(8, 0), {Weekday.MONDAY})])
    # Viernes 4 de diciembre de 2026 -> próximo lunes 7
    result = next_occurrence(prescription, datetime(2026, 12, 4, 12, 0, tzinfo=GUAYAQUIL))
    assert result is not None
    assert result.scheduled_for == datetime(2026, 12, 7, 13, 0, tzinfo=UTC)


def test_waits_for_start_date() -> None:
    prescription = make_prescription(start_date=date(2026, 12, 10))
    result = next_occurrence(prescription, datetime(2026, 12, 4, 10, 0, tzinfo=GUAYAQUIL))
    assert result is not None
    assert result.scheduled_for == datetime(2026, 12, 10, 13, 0, tzinfo=UTC)


def test_returns_none_after_end_date() -> None:
    prescription = make_prescription(end_date=date(2026, 12, 5))
    assert next_occurrence(prescription, datetime(2026, 12, 5, 9, 0, tzinfo=GUAYAQUIL)) is None


def test_returns_none_when_prescription_is_inactive() -> None:
    prescription = make_prescription()
    prescription.deactivate()
    assert next_occurrence(prescription, datetime(2026, 12, 4, 10, 0, tzinfo=GUAYAQUIL)) is None


def test_accepts_reference_instant_in_any_timezone() -> None:
    tokyo = timezone(timedelta(hours=9))
    morning, evening = Schedule.new(time(8, 0)), Schedule.new(time(20, 0))
    prescription = make_prescription(schedules=[morning, evening])
    # 2026-12-05 00:00 en Tokio == 10:00 del 4 de diciembre en Guayaquil
    result = next_occurrence(prescription, datetime(2026, 12, 5, 0, 0, tzinfo=tokyo))
    assert result is not None
    assert result.schedule_id == evening.id
    assert result.scheduled_for == datetime(2026, 12, 5, 1, 0, tzinfo=UTC)


def test_rejects_naive_reference_datetime() -> None:
    with pytest.raises(InvalidValueError):
        next_occurrence(make_prescription(), datetime(2026, 12, 4, 10, 0))


def test_handles_daylight_saving_transition() -> None:
    prescription = make_prescription(
        timezone=parse_timezone("America/New_York"), start_date=date(2026, 3, 1)
    )
    before_dst = next_occurrence(prescription, datetime(2026, 3, 7, 12, 0, tzinfo=UTC))
    after_dst = next_occurrence(prescription, datetime(2026, 3, 7, 14, 0, tzinfo=UTC))
    assert before_dst is not None and after_dst is not None
    assert before_dst.scheduled_for == datetime(2026, 3, 7, 13, 0, tzinfo=UTC)  # 08:00 EST
    assert after_dst.scheduled_for == datetime(2026, 3, 8, 12, 0, tzinfo=UTC)  # 08:00 EDT


def test_finds_slot_a_full_week_ahead() -> None:
    prescription = make_prescription(schedules=[Schedule.new(time(8, 0), {Weekday.SUNDAY})])
    # Domingo 6 a las 21:00, ya pasó la toma -> próximo domingo 13
    result = next_occurrence(prescription, datetime(2026, 12, 6, 21, 0, tzinfo=GUAYAQUIL))
    assert result is not None
    assert result.scheduled_for == datetime(2026, 12, 13, 13, 0, tzinfo=UTC)


def test_iter_occurrences_yields_slots_in_chronological_order() -> None:
    morning, evening = Schedule.new(time(8, 0)), Schedule.new(time(20, 0))
    prescription = make_prescription(schedules=[morning, evening])
    after = datetime(2026, 12, 4, 10, 0, tzinfo=GUAYAQUIL)

    found = list(islice(iter_occurrences(prescription, after), 3))

    assert [(o.schedule_id, o.scheduled_for) for o in found] == [
        (evening.id, datetime(2026, 12, 5, 1, 0, tzinfo=UTC)),
        (morning.id, datetime(2026, 12, 5, 13, 0, tzinfo=UTC)),
        (evening.id, datetime(2026, 12, 6, 1, 0, tzinfo=UTC)),
    ]


def test_iter_occurrences_respects_the_end_date_and_the_horizon() -> None:
    after = datetime(2026, 12, 4, 10, 0, tzinfo=GUAYAQUIL)
    ending = make_prescription(end_date=date(2026, 12, 6))
    assert [o.scheduled_for for o in iter_occurrences(ending, after)] == [
        datetime(2026, 12, 5, 13, 0, tzinfo=UTC),
        datetime(2026, 12, 6, 13, 0, tzinfo=UTC),
    ]
    open_ended = make_prescription()
    # Días 4 (la toma ya pasó), 5 y 6: solo dos tomas dentro de un horizonte de 3 días
    assert len(list(iter_occurrences(open_ended, after, days=3))) == 2