from datetime import UTC, datetime, timedelta

from app.contexts.dispenser_iot.application.telemetry import (
    PurgeTelemetryUseCase,
    RecordTelemetryUseCase,
)
from app.contexts.dispenser_iot.domain.entities import TelemetryReading
from app.contexts.dispenser_iot.domain.value_objects import (
    BatteryLevel,
    DeviceId,
    OperationalState,
)
from tests.dispenser_iot.fakes import FakeUnitOfWork, FixedClock, InMemoryTelemetryRepository

DEVICE = DeviceId("dosia-001")
NOW = datetime(2026, 12, 20, 13, 0, tzinfo=UTC)


def reading(at: datetime) -> TelemetryReading:
    return TelemetryReading(
        device_id=DEVICE, battery=BatteryLevel(80), state=OperationalState.IDLE, recorded_at=at
    )


async def test_record_stores_the_sample_and_commits() -> None:
    repo, uow = InMemoryTelemetryRepository(), FakeUnitOfWork()
    await RecordTelemetryUseCase(repo, uow).execute(reading(NOW))
    assert repo.items == [reading(NOW)]
    assert uow.commits == 1


async def test_purge_removes_samples_older_than_the_retention() -> None:
    repo, uow = InMemoryTelemetryRepository(), FakeUnitOfWork()
    for days_ago in (20, 15, 1):
        await repo.add(reading(NOW - timedelta(days=days_ago)))
    use_case = PurgeTelemetryUseCase(repo, uow, FixedClock(NOW), timedelta(days=14))

    deleted = await use_case.execute()

    assert deleted == 2
    assert [r.recorded_at for r in repo.items] == [NOW - timedelta(days=1)]
    assert uow.commits == 1