from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import uuid4

from app.contexts.prescription.application.missed_doses import MarkMissedDosesUseCase
from app.contexts.prescription.domain.entities import DoseLog, Prescription, Schedule
from app.contexts.prescription.domain.value_objects import (
    ClientEventId,
    Dosage,
    DoseSource,
    DoseStatus,
    MedicationName,
    PatientId,
    parse_timezone,
)
from tests.prescription.in_memory import (
    FakeUnitOfWork,
    FixedClock,
    InMemoryDoseLogRepository,
    InMemoryPrescriptionRepository,
)

NOW = datetime(2026, 12, 5, 4, 0, tzinfo=UTC)  # 23:00 del 4 de diciembre en Guayaquil
MORNING = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)  # 08:00 local
EVENING = datetime(2026, 12, 5, 1, 0, tzinfo=UTC)  # 20:00 local


@dataclass
class RecordingNotifier:
    calls: list[dict[str, Any]] = field(default_factory=list)

    async def dose_missed(self, **kwargs: Any) -> None:
        self.calls.append(kwargs)


def make_prescription(**overrides: Any) -> Prescription:
    params: dict[str, Any] = {
        "patient_id": PatientId(uuid4()),
        "medication": MedicationName("Losartán 50 mg"),
        "dosage": Dosage(pills=1),
        "timezone": parse_timezone("America/Guayaquil"),
        "start_date": date(2026, 12, 1),
        "monitored_since": datetime(2026, 12, 4, 5, 0, tzinfo=UTC),  # 00:00 local del día 4
        "schedules": [Schedule.new(time(8, 0)), Schedule.new(time(20, 0))],
    }
    params.update(overrides)
    return Prescription.create(**params)


def make_use_case(
    prescription: Prescription, now: datetime = NOW, dose_logs: InMemoryDoseLogRepository | None = None
) -> tuple[MarkMissedDosesUseCase, InMemoryDoseLogRepository, RecordingNotifier, FakeUnitOfWork]:
    logs = dose_logs or InMemoryDoseLogRepository()
    notifier, uow = RecordingNotifier(), FakeUnitOfWork()
    use_case = MarkMissedDosesUseCase(
        InMemoryPrescriptionRepository([prescription]), logs, notifier, uow, FixedClock(now)
    )
    return use_case, logs, notifier, uow


async def test_unregistered_slots_past_the_grace_window_become_missed_once() -> None:
    prescription = make_prescription()
    use_case, logs, notifier, uow = make_use_case(prescription)

    assert await use_case.execute() == 2

    assert {log.scheduled_for for log in logs.items} == {MORNING, EVENING}
    assert all(log.status is DoseStatus.MISSED for log in logs.items)
    assert all(log.source is DoseSource.SYSTEM for log in logs.items)
    assert all(log.recorded_at == NOW for log in logs.items)
    assert [call["medication"] for call in notifier.calls] == ["Losartán 50 mg"] * 2
    assert uow.commits == 1

    assert await use_case.execute() == 0  # idempotente: ni registros ni alertas nuevas
    assert len(logs.items) == 2
    assert len(notifier.calls) == 2


async def test_slots_that_must_not_be_marked() -> None:
    # Dentro de la gracia: a las 21:00 locales la toma de las 20:00 solo lleva 1 h de retraso
    inside_grace, logs, _, _ = make_use_case(make_prescription(), NOW - timedelta(hours=2))
    assert await inside_grace.execute() == 1
    assert {log.scheduled_for for log in logs.items} == {MORNING}

    # Ya registrada por el paciente
    prescription = make_prescription()
    registered = InMemoryDoseLogRepository()
    await registered.add(
        DoseLog.register(
            prescription_id=prescription.id,
            schedule_id=prescription.schedules[0].id,
            client_event_id=ClientEventId(uuid4()),
            status=DoseStatus.TAKEN,
            scheduled_for=MORNING,
            recorded_at=MORNING,
        )
    )
    use_case, logs, _, _ = make_use_case(prescription, dose_logs=registered)
    assert await use_case.execute() == 1
    assert EVENING in {log.scheduled_for for log in logs.items}

    # Receta inactiva
    inactive = make_prescription()
    inactive.deactivate()
    use_case, logs, notifier, _ = make_use_case(inactive)
    assert await use_case.execute() == 0
    assert notifier.calls == []


async def test_only_the_lookback_window_and_monitored_period_are_reviewed() -> None:
    prescription = make_prescription(monitored_since=None)  # vigilada desde el 1 de diciembre
    use_case, logs, _, _ = make_use_case(prescription)

    # Ventana de 48 h: 3 y 4 de diciembre, dos tomas por día
    assert await use_case.execute() == 4
    assert min(log.scheduled_for for log in logs.items) >= NOW - timedelta(hours=48)