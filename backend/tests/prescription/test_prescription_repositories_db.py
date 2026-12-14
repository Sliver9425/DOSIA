import os
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.contexts.prescription.application.register_dose import (
    RegisterDoseCommand,
    RegisterDoseUseCase,
)
from app.contexts.prescription.domain.entities import DoseLog, Prescription, Schedule
from app.contexts.prescription.domain.exceptions import (
    DoseAlreadyRegisteredError,
    DuplicateClientEventError,
)
from app.contexts.prescription.domain.value_objects import (
    ClientEventId,
    Dosage,
    DoseStatus,
    MedicationName,
    PatientId,
    PrescriptionId,
    Weekday,
    parse_timezone,
)
from app.contexts.prescription.infrastructure.repositories import (
    SqlAlchemyDoseLogRepository,
    SqlAlchemyPrescriptionRepository,
)
from app.core.database import SqlAlchemyUnitOfWork
from tests.prescription.in_memory import FixedClock

SCHEDULED_FOR = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)  # 08:00 en Guayaquil


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    """Sesión sobre una transacción externa que siempre se revierte (no deja datos)."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Define TEST_DATABASE_URL para ejecutar los tests de base de datos")
    engine = create_async_engine(
        url, poolclass=NullPool, connect_args={"statement_cache_size": 0}
    )
    async with engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(
            bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
        )
        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()
    await engine.dispose()


def make_prescription(patient_id: PatientId | None = None) -> Prescription:
    return Prescription.create(
        patient_id=patient_id or PatientId(uuid4()),
        medication=MedicationName("Losartán 50 mg"),
        dosage=Dosage(pills=1, strength="50 mg"),
        timezone=parse_timezone("America/Guayaquil"),
        start_date=date(2026, 12, 1),
        schedules=[Schedule.new(time(8, 0)), Schedule.new(time(20, 0))],
    )


def new_log(
    prescription: Prescription,
    *,
    client_event_id: ClientEventId | None = None,
    scheduled_for: datetime = SCHEDULED_FOR,
) -> DoseLog:
    return DoseLog.register(
        prescription_id=prescription.id,
        schedule_id=prescription.schedules[0].id,
        client_event_id=client_event_id or ClientEventId(uuid4()),
        status=DoseStatus.TAKEN,
        scheduled_for=scheduled_for,
        recorded_at=SCHEDULED_FOR + timedelta(minutes=5),
    )


async def test_add_and_get_prescription(db_session: AsyncSession) -> None:
    repo = SqlAlchemyPrescriptionRepository(db_session)
    prescription = make_prescription()
    await repo.add(prescription)
    loaded = await repo.get(prescription.id)
    assert loaded is not None
    assert loaded.schedules == prescription.schedules
    assert loaded.medication == prescription.medication
    assert loaded.dosage == prescription.dosage
    assert loaded.timezone.key == "America/Guayaquil"


async def test_save_syncs_schedules_and_active_flag(db_session: AsyncSession) -> None:
    repo = SqlAlchemyPrescriptionRepository(db_session)
    prescription = make_prescription()
    await repo.add(prescription)

    prescription.remove_schedule(prescription.schedules[0].id)
    prescription.add_schedule(Schedule.new(time(12, 0), {Weekday.SATURDAY}))
    prescription.deactivate()
    await repo.save(prescription)

    loaded = await repo.get(prescription.id)
    assert loaded is not None
    assert loaded.schedules == prescription.schedules
    assert loaded.active is False
    assert await repo.list_active_for_patient(prescription.patient_id) == []


async def test_dose_log_add_and_lookups(db_session: AsyncSession) -> None:
    prescription = make_prescription()
    await SqlAlchemyPrescriptionRepository(db_session).add(prescription)
    dose_logs = SqlAlchemyDoseLogRepository(db_session)
    log = new_log(prescription)
    await dose_logs.add(log)

    assert await dose_logs.get_by_client_event_id(log.client_event_id) == log
    assert (
        await dose_logs.get_by_slot(log.prescription_id, log.schedule_id, log.scheduled_for)
        == log
    )


async def test_duplicate_client_event_is_mapped_to_domain_error(db_session: AsyncSession) -> None:
    prescription = make_prescription()
    await SqlAlchemyPrescriptionRepository(db_session).add(prescription)
    dose_logs = SqlAlchemyDoseLogRepository(db_session)
    first = new_log(prescription)
    await dose_logs.add(first)

    same_event_other_slot = new_log(
        prescription,
        client_event_id=first.client_event_id,
        scheduled_for=SCHEDULED_FOR + timedelta(days=1),
    )
    with pytest.raises(DuplicateClientEventError):
        await dose_logs.add(same_event_other_slot)


async def test_duplicate_slot_is_mapped_and_session_stays_usable(db_session: AsyncSession) -> None:
    prescription = make_prescription()
    await SqlAlchemyPrescriptionRepository(db_session).add(prescription)
    dose_logs = SqlAlchemyDoseLogRepository(db_session)
    first = new_log(prescription)
    await dose_logs.add(first)

    with pytest.raises(DoseAlreadyRegisteredError):
        await dose_logs.add(new_log(prescription))
    assert await dose_logs.get_by_client_event_id(first.client_event_id) is not None


async def test_register_dose_flow_with_real_repositories(db_session: AsyncSession) -> None:
    prescriptions = SqlAlchemyPrescriptionRepository(db_session)
    prescription = make_prescription()
    await prescriptions.add(prescription)
    use_case = RegisterDoseUseCase(
        prescriptions,
        SqlAlchemyDoseLogRepository(db_session),
        SqlAlchemyUnitOfWork(db_session),
        FixedClock(SCHEDULED_FOR + timedelta(minutes=10)),
    )
    command = RegisterDoseCommand(
        patient_id=prescription.patient_id,
        prescription_id=prescription.id,
        schedule_id=prescription.schedules[0].id,
        client_event_id=ClientEventId(uuid4()),
        status=DoseStatus.TAKEN,
        scheduled_for=SCHEDULED_FOR,
        recorded_at=SCHEDULED_FOR + timedelta(minutes=5),
    )
    first = await use_case.execute(command)
    second = await use_case.execute(command)
    assert first.created is True
    assert second.created is False
    assert second.dose_log.id == first.dose_log.id


async def test_list_for_patient_includes_inactive_prescriptions(db_session: AsyncSession) -> None:
    repo = SqlAlchemyPrescriptionRepository(db_session)
    patient_id = PatientId(uuid4())
    active, inactive = make_prescription(patient_id), make_prescription(patient_id)
    await repo.add(active)
    await repo.add(inactive)
    inactive.deactivate()
    await repo.save(inactive)

    assert {p.id for p in await repo.list_for_patient(patient_id)} == {active.id, inactive.id}
    assert [p.id for p in await repo.list_active_for_patient(patient_id)] == [active.id]


async def test_get_for_update_returns_the_aggregate(db_session: AsyncSession) -> None:
    repo = SqlAlchemyPrescriptionRepository(db_session)
    prescription = make_prescription()
    await repo.add(prescription)

    loaded = await repo.get_for_update(prescription.id)
    assert loaded is not None
    assert loaded.schedules == prescription.schedules
    assert await repo.get_for_update(PrescriptionId(uuid4())) is None


async def test_list_logged_slots_returns_only_the_requested_window(
    db_session: AsyncSession,
) -> None:
    prescriptions = SqlAlchemyPrescriptionRepository(db_session)
    mine, other = make_prescription(), make_prescription()
    await prescriptions.add(mine)
    await prescriptions.add(other)
    dose_logs = SqlAlchemyDoseLogRepository(db_session)
    schedule_id = mine.schedules[0].id
    next_day = SCHEDULED_FOR + timedelta(days=1)
    for log in (
        new_log(mine),  # el inicio de la ventana es inclusivo
        new_log(mine, scheduled_for=next_day),
        new_log(mine, scheduled_for=SCHEDULED_FOR + timedelta(days=30)),  # fuera de la ventana
        new_log(other, scheduled_for=next_day),  # de otra receta
    ):
        await dose_logs.add(log)

    slots = await dose_logs.list_logged_slots(
        [mine.id], since=SCHEDULED_FOR, until=SCHEDULED_FOR + timedelta(days=10)
    )

    assert slots == {(mine.id, schedule_id, SCHEDULED_FOR), (mine.id, schedule_id, next_day)}
    assert await dose_logs.list_logged_slots([], since=SCHEDULED_FOR, until=next_day) == set()


async def test_monitored_since_active_listing_and_system_source_roundtrip(
    db_session: AsyncSession,
) -> None:
    from app.contexts.prescription.domain.value_objects import DoseSource

    repo = SqlAlchemyPrescriptionRepository(db_session)
    since = datetime(2026, 12, 4, 10, 0, tzinfo=UTC)
    prescription = Prescription.create(
        patient_id=PatientId(uuid4()),
        medication=MedicationName("Losartán 50 mg"),
        dosage=Dosage(pills=1),
        timezone=parse_timezone("America/Guayaquil"),
        start_date=date(2026, 12, 1),
        schedules=[Schedule.new(time(8, 0))],
        monitored_since=since,
    )
    await repo.add(prescription)

    loaded = await repo.get(prescription.id)
    assert loaded is not None
    assert loaded.monitored_since == since
    assert prescription.id in {p.id for p in await repo.list_active()}

    dose_logs = SqlAlchemyDoseLogRepository(db_session)
    missed = DoseLog.register(
        prescription_id=prescription.id,
        schedule_id=prescription.schedules[0].id,
        client_event_id=ClientEventId(uuid4()),
        status=DoseStatus.MISSED,
        scheduled_for=SCHEDULED_FOR,
        recorded_at=SCHEDULED_FOR + timedelta(hours=3),
        source=DoseSource.SYSTEM,
    )
    await dose_logs.add(missed)
    stored = await dose_logs.get_by_client_event_id(missed.client_event_id)
    assert stored is not None
    assert stored.source is DoseSource.SYSTEM