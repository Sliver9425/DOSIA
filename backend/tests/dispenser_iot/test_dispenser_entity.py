from datetime import UTC, datetime, timedelta

import pytest

from app.contexts.dispenser_iot.domain.entities import Dispenser, TelemetryReading
from app.contexts.dispenser_iot.domain.exceptions import (
    DispenserUnavailableError,
    InvalidDeviceDataError,
    InvalidStateTransitionError,
)
from app.contexts.dispenser_iot.domain.value_objects import (
    BatteryLevel,
    DeviceId,
    DispenserStatus,
    OperationalState,
)

DEVICE = DeviceId("dosia-001")
T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
SECOND = timedelta(seconds=1)


def reading(
    battery: int = 80,
    state: OperationalState = OperationalState.IDLE,
    at: datetime = T0,
    device: DeviceId = DEVICE,
) -> TelemetryReading:
    return TelemetryReading(
        device_id=device, battery=BatteryLevel(battery), state=state, recorded_at=at
    )


def seen(battery: int = 80, state: OperationalState = OperationalState.IDLE) -> Dispenser:
    dispenser = Dispenser(id=DEVICE)
    dispenser.record_heartbeat(reading(battery=battery, state=state))
    return dispenser


def test_dispenser_never_seen_is_disconnected() -> None:
    assert Dispenser(id=DEVICE).status_at(T0) is DispenserStatus.DISCONNECTED


def test_status_priority_when_connected() -> None:
    now = T0 + 30 * SECOND
    assert seen(battery=80).status_at(now) is DispenserStatus.IDLE
    assert seen(battery=20).status_at(now) is DispenserStatus.LOW_BATTERY
    assert (
        seen(battery=10, state=OperationalState.DISPENSING).status_at(now)
        is DispenserStatus.DISPENSING
    )
    assert (
        seen(battery=10, state=OperationalState.JAMMED).status_at(now) is DispenserStatus.JAMMED
    )


def test_stale_heartbeat_means_disconnected() -> None:
    dispenser = seen(state=OperationalState.JAMMED)
    assert dispenser.status_at(T0 + 90 * SECOND) is DispenserStatus.JAMMED  # límite exacto
    assert dispenser.status_at(T0 + 91 * SECOND) is DispenserStatus.DISCONNECTED


def test_heartbeat_updates_ignores_stale_and_rejects_other_devices() -> None:
    dispenser = Dispenser(id=DEVICE)
    assert dispenser.record_heartbeat(reading(battery=80, at=T0)) is True
    later = T0 + timedelta(minutes=1)
    assert dispenser.record_heartbeat(reading(battery=70, at=later)) is True
    assert dispenser.battery == BatteryLevel(70)

    assert dispenser.record_heartbeat(reading(battery=99, at=T0)) is False  # llegó desordenado
    assert dispenser.battery == BatteryLevel(70)
    assert dispenser.last_seen_at == later

    with pytest.raises(InvalidDeviceDataError):
        dispenser.record_heartbeat(reading(device=DeviceId("other-device")))


def test_start_dispensing_rules() -> None:
    now = T0 + 30 * SECOND
    idle = seen()
    idle.start_dispensing(now)
    assert idle.state is OperationalState.DISPENSING

    low_battery = seen(battery=10)
    low_battery.start_dispensing(now)  # con batería baja todavía puede dispensar
    assert low_battery.state is OperationalState.DISPENSING

    blocked = (
        (seen(state=OperationalState.JAMMED), now),
        (seen(state=OperationalState.DISPENSING), now),
        (Dispenser(id=DEVICE), now),  # nunca visto
        (seen(), T0 + timedelta(minutes=5)),  # sin señal reciente
    )
    for dispenser, instant in blocked:
        with pytest.raises(DispenserUnavailableError):
            dispenser.start_dispensing(instant)


def test_state_transitions() -> None:
    dispenser = seen()
    dispenser.start_dispensing(T0 + 10 * SECOND)
    dispenser.confirm_dispensed(T0 + 20 * SECOND)
    assert dispenser.state is OperationalState.IDLE
    with pytest.raises(InvalidStateTransitionError):
        dispenser.confirm_dispensed(T0 + 30 * SECOND)

    dispenser.report_jam(T0 + 40 * SECOND)
    assert dispenser.state is OperationalState.JAMMED
    dispenser.clear_jam(T0 + 50 * SECOND)
    assert dispenser.state is OperationalState.IDLE
    with pytest.raises(InvalidStateTransitionError):
        dispenser.clear_jam(T0 + 60 * SECOND)


def test_device_events_refresh_last_seen() -> None:
    dispenser = seen()
    event_time = T0 + timedelta(minutes=5)
    dispenser.report_jam(event_time)
    assert dispenser.last_seen_at == event_time
    assert dispenser.status_at(event_time + 10 * SECOND) is DispenserStatus.JAMMED


def test_mark_seen_refreshes_liveness_without_changing_state() -> None:
    dispenser = seen(state=OperationalState.JAMMED)
    later = T0 + timedelta(minutes=5)
    dispenser.mark_seen(later)
    assert dispenser.last_seen_at == later
    assert dispenser.state is OperationalState.JAMMED
    assert dispenser.status_at(later + 10 * SECOND) is DispenserStatus.JAMMED


def test_cancel_dispensing_only_undoes_an_ongoing_dispense() -> None:
    dispenser = seen()
    dispenser.start_dispensing(T0 + 10 * SECOND)
    dispenser.cancel_dispensing()
    assert dispenser.state is OperationalState.IDLE

    jammed = seen(state=OperationalState.JAMMED)
    jammed.cancel_dispensing()  # sin efecto: no estaba dispensando
    assert jammed.state is OperationalState.JAMMED