import re
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from typing import NewType
from uuid import UUID

from app.contexts.dispenser_iot.domain.exceptions import InvalidDeviceDataError

LOW_BATTERY_THRESHOLD = 20  # porcentaje; igual o inferior se considera batería baja
HEARTBEAT_TIMEOUT = timedelta(seconds=90)  # sin latido más tiempo que esto = desconectado
COMPARTMENT_COUNT = 6  # compartimentos del carrusel
MAX_PILLS_PER_DISPENSE = 5  # límite físico de la bandeja; mantener alineado con la receta
OwnerId = NewType("OwnerId", UUID)

MAX_DISPENSERS_PER_OWNER = 5
MAX_DISPENSER_NAME_LENGTH = 60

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


class DispenseRequestStatus(StrEnum):
    REQUESTED = "requested"  # orden enviada
    DISPENSED = "dispensed"  # la pastilla está en la bandeja
    TAKEN = "taken"  # el paciente la retiró
    JAMMED = "jammed"  # atasco
    FAILED = "failed"  # no se pudo enviar al dispositivo


# Ocupan la franja: JAMMED y FAILED permiten reintentar con una orden nueva
OPEN_DISPENSE_STATUSES = frozenset(
    {
        DispenseRequestStatus.REQUESTED,
        DispenseRequestStatus.DISPENSED,
        DispenseRequestStatus.TAKEN,
    }
)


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


@dataclass(frozen=True, slots=True)
class DispenseCommand:
    """Orden de dispensar. `dose_id` correlaciona las respuestas del dispositivo."""

    dose_id: UUID
    pills: int
    compartment: int | None = None  # None = el dispositivo decide

    def __post_init__(self) -> None:
        if not 1 <= self.pills <= MAX_PILLS_PER_DISPENSE:
            raise InvalidDeviceDataError(
                f"Pills per dispense must be between 1 and {MAX_PILLS_PER_DISPENSE}"
            )
        if self.compartment is not None and not 1 <= self.compartment <= COMPARTMENT_COUNT:
            raise InvalidDeviceDataError(f"Compartment must be between 1 and {COMPARTMENT_COUNT}")


@dataclass(frozen=True, slots=True)
class DispenserName:
    value: str

    def __post_init__(self) -> None:
        cleaned = " ".join(self.value.split())
        if not 1 <= len(cleaned) <= MAX_DISPENSER_NAME_LENGTH:
            raise InvalidDeviceDataError(
                f"Dispenser name must have between 1 and {MAX_DISPENSER_NAME_LENGTH} characters"
            )
        object.__setattr__(self, "value", cleaned)