from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.dispenser_iot.domain.entities import DispenserRegistration, TelemetryReading
from app.contexts.dispenser_iot.domain.value_objects import (
    BatteryLevel,
    DeviceId,
    DispenserName,
    OperationalState,
    OwnerId,
)
from app.contexts.dispenser_iot.infrastructure.repositories import (
    SqlAlchemyDispenserRegistrationRepository,
)
from app.contexts.dispenser_iot.infrastructure.telemetry_repository import (
    SqlAlchemyTelemetryRepository,
)

# Fechas de 2001: la purga es global, y así solo afecta a las filas de este test
OLD = datetime(2001, 1, 1, 12, 0, tzinfo=UTC)


async def register_device(session: AsyncSession) -> DispenserRegistration:
    registration, _ = DispenserRegistration.register(
        owner_id=OwnerId(uuid4()), name=DispenserName("Sala"), registered_at=OLD
    )
    await SqlAlchemyDispenserRegistrationRepository(session).add(registration)
    return registration


def reading(device_id: DeviceId, at: datetime, battery: int = 80) -> TelemetryReading:
    return TelemetryReading(
        device_id=device_id,
        battery=BatteryLevel(battery),
        state=OperationalState.IDLE,
        recorded_at=at,
    )


async def test_samples_are_idempotent_ordered_and_windowed(db_session: AsyncSession) -> None:
    registration = await register_device(db_session)
    repo = SqlAlchemyTelemetryRepository(db_session)
    hours = (2, 0, 1)  # insertadas desordenadas
    samples = [reading(registration.id, OLD + timedelta(hours=h), 100 - h) for h in hours]
    for sample in samples:
        await repo.add(sample)
    await repo.add(samples[0])  # duplicado: se ignora sin error

    stored = await repo.list_since(registration.id, OLD)
    assert [r.recorded_at for r in stored] == [OLD + timedelta(hours=h) for h in (0, 1, 2)]
    assert [r.battery.percent for r in stored] == [100, 99, 98]

    recent = await repo.list_since(registration.id, OLD + timedelta(minutes=90))
    assert [r.recorded_at for r in recent] == [OLD + timedelta(hours=2)]


async def test_purge_deletes_only_older_samples(db_session: AsyncSession) -> None:
    registration = await register_device(db_session)
    repo = SqlAlchemyTelemetryRepository(db_session)
    for days in (0, 1, 19):
        await repo.add(reading(registration.id, OLD + timedelta(days=days)))

    deleted = await repo.purge_before(OLD + timedelta(days=10))

    assert deleted == 2
    remaining = await repo.list_since(registration.id, OLD)
    assert [r.recorded_at for r in remaining] == [OLD + timedelta(days=19)]