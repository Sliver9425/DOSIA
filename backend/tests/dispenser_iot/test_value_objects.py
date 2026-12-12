from datetime import UTC, datetime, timedelta, timezone

import pytest

from app.contexts.dispenser_iot.domain.entities import TelemetryReading
from app.contexts.dispenser_iot.domain.exceptions import InvalidDeviceDataError
from app.contexts.dispenser_iot.domain.value_objects import (
    LOW_BATTERY_THRESHOLD,
    BatteryLevel,
    DeviceId,
    OperationalState,
)


def test_device_id_accepts_serials_and_rejects_unsafe_values() -> None:
    assert str(DeviceId("dosia-001")) == "dosia-001"
    for bad in ("", "ab", "has space", "../etc", "-leading", "x" * 65):
        with pytest.raises(InvalidDeviceDataError):
            DeviceId(bad)


def test_battery_level_range_and_low_threshold() -> None:
    for bad in (-1, 101):
        with pytest.raises(InvalidDeviceDataError):
            BatteryLevel(bad)
    assert BatteryLevel(LOW_BATTERY_THRESHOLD).is_low
    assert not BatteryLevel(LOW_BATTERY_THRESHOLD + 1).is_low


def test_reading_requires_aware_timestamp_and_normalizes_to_utc() -> None:
    kwargs = {
        "device_id": DeviceId("dosia-001"),
        "battery": BatteryLevel(80),
        "state": OperationalState.IDLE,
    }
    with pytest.raises(InvalidDeviceDataError):
        TelemetryReading(recorded_at=datetime(2026, 12, 4, 8, 0), **kwargs)
    local = datetime(2026, 12, 4, 8, 0, tzinfo=timezone(timedelta(hours=-5)))
    reading = TelemetryReading(recorded_at=local, **kwargs)
    assert reading.recorded_at == datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
    assert reading.recorded_at.utcoffset() == timedelta(0)