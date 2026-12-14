from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.contexts.dispenser_iot.application.status import GetDispenserStatusUseCase
from app.contexts.dispenser_iot.domain.entities import (
    Dispenser,
    DispenserRegistration,
    TelemetryReading,
)
from app.contexts.dispenser_iot.domain.exceptions import DispenserNotFoundError
from app.contexts.dispenser_iot.domain.value_objects import (
    BatteryLevel,
    DispenserName,
    DispenserStatus,
    OperationalState,
    OwnerId,
)
from app.contexts.dispenser_iot.infrastructure.state_store import InMemoryDispenserStateStore
from tests.dispenser_iot.fakes import (
    FixedClock,
    InMemoryRegistrationRepository,
    InMemoryTelemetryRepository,
)

T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
NOW = T0 + timedelta(days=2, seconds=30)


class Setup:
    def __init__(self) -> None:
        self.owner = OwnerId(uuid4())
        self.registration, _ = DispenserRegistration.register(
            owner_id=self.owner, name=DispenserName("Sala"), registered_at=T0
        )
        registrations = InMemoryRegistrationRepository()
        registrations.items[self.registration.id] = self.registration
        self.states = InMemoryDispenserStateStore()
        self.samples = InMemoryTelemetryRepository()
        self.use_case = GetDispenserStatusUseCase(
            registrations, self.states, self.samples, FixedClock(NOW)
        )

    def reading(self, at: datetime, battery: int) -> TelemetryReading:
        return TelemetryReading(
            device_id=self.registration.id,
            battery=BatteryLevel(battery),
            state=OperationalState.IDLE,
            recorded_at=at,
        )

    async def add_discharge_history(self) -> None:
        """100 % -> 90 % -> 80 % en dos días: 10 puntos por día."""
        for days, percent in ((0, 100), (1, 90), (2, 80)):
            await self.samples.add(self.reading(T0 + timedelta(days=days), percent))


async def test_live_state_and_battery_forecast() -> None:
    setup = Setup()
    await setup.add_discharge_history()
    dispenser = Dispenser(id=setup.registration.id)
    seen_at = NOW - timedelta(seconds=10)
    dispenser.record_heartbeat(setup.reading(seen_at, 80))
    await setup.states.save(dispenser)

    view = await setup.use_case.execute(setup.owner, setup.registration.id)

    assert view.status is DispenserStatus.IDLE
    assert view.battery_percent == 80
    assert view.battery_days_remaining == pytest.approx(8.0)
    assert view.last_seen_at == seen_at
    assert view.name == "Sala"


async def test_after_a_server_restart_the_last_sample_fills_the_gaps() -> None:
    setup = Setup()
    await setup.add_discharge_history()  # no hay estado en vivo

    view = await setup.use_case.execute(setup.owner, setup.registration.id)

    assert view.status is DispenserStatus.DISCONNECTED
    assert view.battery_percent == 80
    assert view.last_seen_at == T0 + timedelta(days=2)
    assert view.battery_days_remaining == pytest.approx(8.0)


async def test_without_any_data_everything_is_unknown() -> None:
    setup = Setup()
    view = await setup.use_case.execute(setup.owner, setup.registration.id)
    assert view.status is DispenserStatus.DISCONNECTED
    assert view.battery_percent is None
    assert view.battery_days_remaining is None
    assert view.last_seen_at is None


async def test_only_the_active_owner_can_read_the_status() -> None:
    setup = Setup()
    with pytest.raises(DispenserNotFoundError):
        await setup.use_case.execute(OwnerId(uuid4()), setup.registration.id)
    setup.registration.revoke(T0)
    with pytest.raises(DispenserNotFoundError):
        await setup.use_case.execute(setup.owner, setup.registration.id)