from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import uuid4

import pytest

from app.contexts.prescription.application.register_dose import (
    RegisterDoseCommand,
    RegisterDoseUseCase,
)
from app.contexts.prescription.domain.entities import DoseLog, Prescription, Schedule
from app.contexts.prescription.domain.exceptions import (
    DoseAlreadyRegisteredError,
    DuplicateClientEventError,
    FutureTimestampError,
    IdempotencyConflictError,
    InvalidOccurrenceError,
    PrescriptionNotFoundError,
    ScheduleNotFoundError,
)
from app.contexts.prescription.domain.value_objects import (
    ClientEventId,
    Dosage,
    DoseSource,
    DoseStatus,
    MedicationName,
    PatientId,
    ScheduleId,
    parse_timezone,
)
from tests.prescription.in_memory import (
    FakeUnitOfWork,
    FixedClock,
    InMemoryDoseLogRepository,
    InMemoryPrescriptionRepository,
)

SCHEDULED_FOR = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)  # 08:00 en Guayaquil
NOW = datetime(2026, 12, 4, 13, 10, tzinfo=UTC)


@dataclass
class Context:
    patient_id: PatientId
    prescription: Prescription
    schedule: Schedule
    dose_logs: InMemoryDoseLogRepository
    uow: FakeUnitOfWork
    use_case: RegisterDoseUseCase

    def command(self, **overrides: Any) -> RegisterDoseCommand:
        params: dict[str, Any] = {
            "patient_id": self.patient_id,
            "prescription_id": self.prescription.id,
            "schedule_id": self.schedule.id,
            "client_event_id": ClientEventId(uuid4()),
            "status": DoseStatus.TAKEN,
            "scheduled_for": SCHEDULED_FOR,
            "recorded_at": NOW - timedelta(minutes=5),
        }
        params.update(overrides)
        return RegisterDoseCommand(**params)


def make_context(
    *, dose_logs: InMemoryDoseLogRepository | None = None, now: datetime = NOW
) -> Context:
    patient_id = PatientId(uuid4())
    schedule = Schedule.new(time(8, 0))
    prescription = Prescription.create(
        patient_id=patient_id,
        medication=MedicationName("Losartán 50 mg"),
        dosage=Dosage(pills=1),
        timezone=parse_timezone("America/Guayaquil"),
        start_date=date(2026, 12, 1),
        schedules=[schedule],
    )
    repo = dose_logs or InMemoryDoseLogRepository()
    uow = FakeUnitOfWork()
    use_case = RegisterDoseUseCase(
        InMemoryPrescriptionRepository([prescription]), repo, uow, FixedClock(now)
    )
    return Context(patient_id, prescription, schedule, repo, uow, use_case)


class RacyDoseLogRepository(InMemoryDoseLogRepository):
    """Simula que otra petición insertó el mismo evento entre la consulta y el INSERT."""

    def __init__(self) -> None:
        super().__init__()
        self.winner: DoseLog | None = None
        self._first_lookup = True

    async def get_by_client_event_id(self, client_event_id: ClientEventId) -> DoseLog | None:
        if self._first_lookup:
            self._first_lookup = False
            return None
        return await super().get_by_client_event_id(client_event_id)

    async def add(self, dose_log: DoseLog) -> None:
        assert self.winner is not None
        self.items.append(self.winner)
        raise DuplicateClientEventError("concurrent insert")


async def test_creates_a_dose_log() -> None:
    ctx = make_context()
    result = await ctx.use_case.execute(ctx.command())
    assert result.created is True
    assert result.dose_log.status is DoseStatus.TAKEN
    assert result.dose_log.source is DoseSource.APP
    assert len(ctx.dose_logs.items) == 1
    assert ctx.uow.commits == 1



async def test_retry_with_same_payload_is_idempotent() -> None:
    ctx = make_context()
    command = ctx.command()
    first = await ctx.use_case.execute(command)
    second = await ctx.use_case.execute(command)
    assert second.created is False
    assert second.dose_log.id == first.dose_log.id
    assert len(ctx.dose_logs.items) == 1
    assert ctx.uow.commits == 1


async def test_same_event_id_with_different_payload_conflicts() -> None:
    ctx = make_context()
    event_id = ClientEventId(uuid4())
    await ctx.use_case.execute(ctx.command(client_event_id=event_id))
    with pytest.raises(IdempotencyConflictError):
        await ctx.use_case.execute(
            ctx.command(client_event_id=event_id, status=DoseStatus.SKIPPED)
        )


async def test_prescription_of_another_patient_is_not_found() -> None:
    ctx = make_context()
    with pytest.raises(PrescriptionNotFoundError):
        await ctx.use_case.execute(ctx.command(patient_id=PatientId(uuid4())))


async def test_unknown_schedule_is_rejected() -> None:
    ctx = make_context()
    with pytest.raises(ScheduleNotFoundError):
        await ctx.use_case.execute(ctx.command(schedule_id=ScheduleId(uuid4())))


async def test_scheduled_for_must_match_a_real_slot() -> None:
    ctx = make_context()
    with pytest.raises(InvalidOccurrenceError):
        await ctx.use_case.execute(ctx.command(scheduled_for=SCHEDULED_FOR + timedelta(minutes=1)))


async def test_recorded_at_in_the_future_is_rejected() -> None:
    ctx = make_context()
    with pytest.raises(FutureTimestampError):
        await ctx.use_case.execute(ctx.command(recorded_at=NOW + timedelta(minutes=10)))


async def test_old_recorded_at_from_offline_sync_is_accepted() -> None:
    ctx = make_context(now=NOW + timedelta(days=3))
    result = await ctx.use_case.execute(
        ctx.command(recorded_at=datetime(2026, 12, 4, 13, 5, tzinfo=UTC))
    )
    assert result.created is True


async def test_second_event_for_the_same_slot_is_rejected() -> None:
    ctx = make_context()
    await ctx.use_case.execute(ctx.command())
    with pytest.raises(DoseAlreadyRegisteredError):
        await ctx.use_case.execute(ctx.command())


async def test_concurrent_duplicate_insert_is_resolved_as_replay() -> None:
    racy = RacyDoseLogRepository()
    ctx = make_context(dose_logs=racy)
    command = ctx.command()
    racy.winner = DoseLog.register(
        prescription_id=command.prescription_id,
        schedule_id=command.schedule_id,
        client_event_id=command.client_event_id,
        status=command.status,
        scheduled_for=command.scheduled_for,
        recorded_at=command.recorded_at,
    )
    result = await ctx.use_case.execute(command)
    assert result.created is False
    assert result.dose_log.id == racy.winner.id
    assert ctx.uow.commits == 0