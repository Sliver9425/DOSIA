from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.contexts.dispenser_iot.application.device_events import (
    DoseTakenReported,
    HeartbeatReceived,
)
from app.contexts.dispenser_iot.application.telemetry import TelemetrySampler
from app.contexts.dispenser_iot.domain.entities import TelemetryReading
from app.contexts.dispenser_iot.domain.telemetry_policy import (
    SAMPLE_INTERVAL,
    should_store_sample,
)
from app.contexts.dispenser_iot.domain.value_objects import (
    BatteryLevel,
    DeviceId,
    OperationalState,
)
from tests.dispenser_iot.fakes import MutableClock

DEVICE = DeviceId("dosia-001")
T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
MINUTE = timedelta(minutes=1)


def reading(at: datetime, state: OperationalState = OperationalState.IDLE) -> TelemetryReading:
    return TelemetryReading(
        device_id=DEVICE, battery=BatteryLevel(80), state=state, recorded_at=at
    )


class RecordingStore:
    def __init__(self) -> None:
        self.stored: list[TelemetryReading] = []
        self.fail = False

    async def __call__(self, reading: TelemetryReading) -> None:
        if self.fail:
            raise RuntimeError("database down")
        self.stored.append(reading)


def test_policy_stores_the_first_state_changes_and_one_per_interval() -> None:
    first = reading(T0)
    assert should_store_sample(None, first)
    assert not should_store_sample(first, reading(T0 + SAMPLE_INTERVAL - timedelta(seconds=1)))
    assert should_store_sample(first, reading(T0 + SAMPLE_INTERVAL))
    assert should_store_sample(first, reading(T0 + MINUTE, OperationalState.JAMMED))


async def test_sampler_stores_the_first_heartbeat_and_then_samples() -> None:
    clock, store = MutableClock(T0), RecordingStore()
    sampler = TelemetrySampler(store, clock)
    idle = HeartbeatReceived(80, OperationalState.IDLE)

    await sampler.on_event(DEVICE, idle)  # primero: se guarda
    clock.instant = T0 + MINUTE
    await sampler.on_event(DEVICE, idle)  # dentro del intervalo: no
    clock.instant = T0 + 2 * MINUTE
    await sampler.on_event(DEVICE, HeartbeatReceived(79, OperationalState.JAMMED))  # cambio: sí
    clock.instant = T0 + 20 * MINUTE
    await sampler.on_event(DEVICE, HeartbeatReceived(78, OperationalState.JAMMED))  # intervalo: sí

    assert [(r.recorded_at, r.state) for r in store.stored] == [
        (T0, OperationalState.IDLE),
        (T0 + 2 * MINUTE, OperationalState.JAMMED),
        (T0 + 20 * MINUTE, OperationalState.JAMMED),
    ]


async def test_sampler_ignores_events_that_are_not_heartbeats() -> None:
    store = RecordingStore()
    sampler = TelemetrySampler(store, MutableClock(T0))
    await sampler.on_event(DEVICE, DoseTakenReported(dose_id=uuid4()))
    assert store.stored == []


async def test_a_failing_store_is_retried_on_the_next_heartbeat() -> None:
    clock, store = MutableClock(T0), RecordingStore()
    sampler = TelemetrySampler(store, clock)
    idle = HeartbeatReceived(80, OperationalState.IDLE)

    store.fail = True
    await sampler.on_event(DEVICE, idle)  # falla en silencio: no lanza
    assert store.stored == []

    store.fail = False
    clock.instant = T0 + MINUTE  # dentro del intervalo, pero la anterior nunca se guardó
    await sampler.on_event(DEVICE, idle)
    assert len(store.stored) == 1