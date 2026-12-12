import re
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum

from app.contexts.dispenser_iot.domain.exceptions import InvalidDeviceDataError

LOW_BATTERY_THRESHOLD = 20  # porcentaje; igual o inferior se considera batería baja
HEARTBEAT_TIMEOUT = timedelta(seconds=90)  # sin latido más tiempo que esto = desconectado

_DEVICE_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{2,63}")


class OperationalState(StrEnum):
    """Estado físico que reporta el dispositivo."""

    IDLE = "idle"
    DISPENSING = "dispensing"
    JAMMED = "jammed"


class DispenserStatus(StrEnum):
    """Estado efectivo (LED). Verde=idle, azul=dispensing, rojo=jammed,
    amarillo=low_battery, gris=disconnected."""

    IDLE = "idle"
    DISPENSING = "dispensing"
    JAMMED = "jammed"
    LOW_BATTERY = "low_battery"
    DISCONNECTED = "disconnected"


@dataclass(frozen=True, slots=True)
class DeviceId:
    value: str

    def __post_init__(self) -> None:
        if not _DEVICE_ID_PATTERN.fullmatch(self.value):
            raise InvalidDeviceDataError(
                "Device id must have 3 to 64 letters, digits, '-' or '_' and start alphanumeric"
            )

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class BatteryLevel:
    percent: int

    def __post_init__(self) -> None:
        if not 0 <= self.percent <= 100:
            raise InvalidDeviceDataError("Battery percent must be between 0 and 100")

    @property
    def is_low(self) -> bool:
        return self.percent <= LOW_BATTERY_THRESHOLD