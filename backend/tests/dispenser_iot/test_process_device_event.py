from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.contexts.dispenser_iot.application.device_events import (
    DoseDispensedReported,
    DoseTakenReported,
    HeartbeatReceived,
    JamReported,
    ProcessDeviceEventUseCase,
)
from app.contexts.dispenser_iot.domain.value_objects import (
    BatteryLevel,
    DeviceId,
    DispenserStatus,
    OperationalState,
)
from app.contexts.dispenser_iot.infrastructure.state_store import InMemoryDispenserStateStore
from tests.dispenser_iot.fakes import FixedClock

DEVICE = DeviceId("dosia-001")
T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)


def make_use_case() -> tuple[InMemoryDispenserStateStore, ProcessDeviceEventUseCase]:
    store = InMemoryDispenserStateStore()
    return store, ProcessDeviceEventUseCase(store, FixedClock(T0))


async def test_heartbeat_creates_the_dispenser_and_updates_battery() -> None:
    store, use_case = make_use_case()
    await use_case.execute(DEVICE, HeartbeatReceived(battery_percent=15, state=OperationalState.IDLE))

    dispenser = await store.get(DEVICE)
    assert dispenser is not None
    assert dispenser.battery == BatteryLevel(15)
    assert dispenser.status_at(T0 + timedelta(seconds=10)) is DispenserStatus.LOW_BATTERY


async def test_dose_dispensed_returns_to_idle_even_without_a_known_dispense() -> None:
    store, use_case = make_use_case()
    await use_case.execute(DEVICE, HeartbeatReceived(80, OperationalState.IDLE))
    dispenser = await store.get(DEVICE)
    assert dispenser is not None
    dispenser.start_dispensing(T0 + timedelta(seconds=1))
    assert dispenser.state is OperationalState.DISPENSING

    await use_case.execute(DEVICE, DoseDispensedReported(dose_id=uuid4()))
    assert dispenser.state is OperationalState.IDLE

    # Tras un reinicio del servidor no hay estado previo: el dispositivo manda
    fresh_store, fresh_use_case = make_use_case()
    await fresh_use_case.execute(DEVICE, DoseDispensedReported(dose_id=uuid4()))
    restored = await fresh_store.get(DEVICE)
    assert restored is not None
    assert restored.state is OperationalState.IDLE
    assert restored.last_seen_at == T0


async def test_taken_counts_as_signal_and_jam_changes_the_state() -> None:
    store, use_case = make_use_case()
    await use_case.execute(DEVICE, DoseTakenReported(dose_id=uuid4()))
    dispenser = await store.get(DEVICE)
    assert dispenser is not None
    assert dispenser.last_seen_at == T0
    assert dispenser.state is OperationalState.IDLE

    await use_case.execute(DEVICE, JamReported(dose_id=None))
    assert dispenser.state is OperationalState.JAMMED