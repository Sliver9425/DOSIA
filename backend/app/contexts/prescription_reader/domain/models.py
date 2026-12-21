from dataclasses import dataclass
from datetime import time
from enum import StrEnum


class Confidence(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True, slots=True)
class PhotoImage:
    data: bytes
    kind: str  # "prescription" o "box"


@dataclass(frozen=True, slots=True)
class VisionAnswer:
    text: str
    provider: str


@dataclass(frozen=True, slots=True)
class DraftMedication:
    name: str
    strength: str | None
    pills: int | None  # None en las cajas: la pauta no aparece en una caja
    times: tuple[time, ...]  # horas leídas o propuestas
    days: tuple[int, ...]  # 0 = lunes ... 6 = domingo; todos los días si no se leyó
    duration_days: int | None
    confidence: Confidence
    notes: tuple[str, ...]  # avisos escritos por el código (nunca por el modelo)


@dataclass(frozen=True, slots=True)
class PrescriptionDraft:
    medications: tuple[DraftMedication, ...]
    provider_used: str