from datetime import UTC, datetime, timedelta

import pytest

from app.contexts.dispenser_iot.domain.battery_forecast import estimate_battery_days
from app.contexts.dispenser_iot.domain.entities import TelemetryReading
from app.contexts.dispenser_iot.domain.exceptions import InvalidDeviceDataError
from app.contexts.dispenser_iot.domain.value_objects import (
    BatteryLevel,
    DeviceId,
    OperationalState,
)

START = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)


def reading_at(days: float, percent: int, device: str = "dosia-001") -> TelemetryReading:
    return TelemetryReading(
        device_id=DeviceId(device),
        battery=BatteryLevel(percent),
        state=OperationalState.IDLE,
        recorded_at=START + timedelta(days=days),
    )


def test_returns_none_without_enough_data() -> None:
    assert estimate_battery_days([]) is None
    assert estimate_battery_days([reading_at(0, 80)]) is None
    assert estimate_battery_days([reading_at(0, 80), reading_at(0.25, 70)]) is None  # 6 h
    assert estimate_battery_days([reading_at(0, 80), reading_at(2, 79)]) is None  # baja 1 punto
    assert estimate_battery_days([reading_at(0, 70), reading_at(2, 80)]) is None  # está cargando


def test_linear_discharge_gives_remaining_days() -> None:
    readings = [reading_at(0, 100), reading_at(1, 90), reading_at(2, 80)]  # 10 puntos por día
    assert estimate_battery_days(readings) == pytest.approx(8.0)
    assert estimate_battery_days(list(reversed(readings))) == pytest.approx(8.0)


def test_recharge_resets_the_discharge_curve() -> None:
    readings = [reading_at(0, 100), reading_at(4, 90), reading_at(5, 100), reading_at(6, 90)]
    # Solo cuenta el tramo posterior a la recarga: 10 puntos por día
    assert estimate_battery_days(readings) == pytest.approx(9.0)


def test_small_fluctuations_are_not_treated_as_recharge() -> None:
    readings = [reading_at(0, 100), reading_at(1, 95), reading_at(1.5, 96), reading_at(2, 90)]
    assert estimate_battery_days(readings) == pytest.approx(18.0)  # 5 puntos por día


def test_readings_from_different_devices_are_rejected() -> None:
    with pytest.raises(InvalidDeviceDataError):
        estimate_battery_days([reading_at(0, 90), reading_at(1, 80, device="other-device")])