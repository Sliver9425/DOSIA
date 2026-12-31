from dataclasses import dataclass
from datetime import timedelta
from enum import IntEnum, StrEnum
from typing import NewType
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.contexts.prescription.domain.exceptions import InvalidValueError

PrescriptionId = NewType("PrescriptionId", UUID)
ScheduleId = NewType("ScheduleId", UUID)
DoseLogId = NewType("DoseLogId", UUID)
PatientId = NewType("PatientId", UUID)
ClientEventId = NewType("ClientEventId", UUID)

MAX_PILLS_PER_DOSE = 5  # ajustable según el hardware del pastillero
MAX_SCHEDULES_PER_PRESCRIPTION = 12
DOSE_GRACE_WINDOW = timedelta(hours=2)  # se puede tomar hasta 2 h tarde; después se da por perdida
MISSED_LOOKBACK = timedelta(hours=48)  # hasta dónde se revisan las perdidas tras una caída
MAX_NICKNAME_CHARS = 40
MAX_PURPOSE_CHARS = 80


class Weekday(IntEnum):
    """Mismos valores que date.weekday() de Python: lunes=0 ... domingo=6."""

    MONDAY = 0
    TUESDAY = 1
    WEDNESDAY = 2
    THURSDAY = 3
    FRIDAY = 4
    SATURDAY = 5
    SUNDAY = 6


EVERY_DAY = frozenset(Weekday)


class DoseStatus(StrEnum):
    TAKEN = "taken"
    SKIPPED = "skipped"
    MISSED = "missed"


class DoseSource(StrEnum):
    APP = "app"
    DISPENSER = "dispenser"
    SYSTEM = "system"


@dataclass(frozen=True, slots=True)
class MedicationName:
    value: str

    def __post_init__(self) -> None:
        cleaned = " ".join(self.value.split())
        if not 2 <= len(cleaned) <= 120:
            raise InvalidValueError("Medication name must have between 2 and 120 characters")
        object.__setattr__(self, "value", cleaned)


@dataclass(frozen=True, slots=True)
class Dosage:
    pills: int
    strength: str | None = None

    def __post_init__(self) -> None:
        if not 1 <= self.pills <= MAX_PILLS_PER_DOSE:
            raise InvalidValueError(f"Pills per dose must be between 1 and {MAX_PILLS_PER_DOSE}")
        if self.strength is not None:
            cleaned = " ".join(self.strength.split())
            if len(cleaned) > 40:
                raise InvalidValueError("Strength cannot exceed 40 characters")
            object.__setattr__(self, "strength", cleaned or None)


class PillColor(StrEnum):
    """Paleta cerrada. La app debe acompañar el color con un icono o una forma."""

    WHITE = "white"
    YELLOW = "yellow"
    ORANGE = "orange"
    RED = "red"
    PINK = "pink"
    PURPLE = "purple"
    BLUE = "blue"
    GREEN = "green"
    BROWN = "brown"
    GRAY = "gray"


def _clean_label(value: str | None, field_name: str, max_chars: int) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(value.split())
    if not cleaned:
        return None
    if len(cleaned) > max_chars:
        raise InvalidValueError(f"{field_name} cannot exceed {max_chars} characters")
    if not cleaned.isprintable():
        raise InvalidValueError(f"{field_name} contains invalid characters")
    return cleaned


@dataclass(frozen=True, slots=True)
class Presentation:
    """Cómo se muestra el medicamento a la persona. Lo escribe una persona: nunca la IA."""

    nickname: str | None = None  # "La pastilla de la presión"
    purpose: str | None = None  # "Para la presión"
    color: PillColor | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "nickname", _clean_label(self.nickname, "Nickname", MAX_NICKNAME_CHARS)
        )
        object.__setattr__(
            self, "purpose", _clean_label(self.purpose, "Purpose", MAX_PURPOSE_CHARS)
        )


def parse_timezone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError) as exc:
        raise InvalidValueError(f"Unknown IANA timezone: {name}") from exc