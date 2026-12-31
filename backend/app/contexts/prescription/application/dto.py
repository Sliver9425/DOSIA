from dataclasses import dataclass
from datetime import datetime

from app.contexts.prescription.domain.value_objects import PillColor, PrescriptionId, ScheduleId


@dataclass(frozen=True, slots=True)
class NextDoseItem:
    prescription_id: PrescriptionId
    schedule_id: ScheduleId
    medication: str
    pills: int
    strength: str | None
    nickname: str | None = None
    purpose: str | None = None
    color: PillColor | None = None

    @property
    def display_name(self) -> str:
        return self.nickname or self.medication


@dataclass(frozen=True, slots=True)
class NextDoseSlot:
    """Todos los medicamentos que se toman en el mismo instante (UTC)."""

    scheduled_for: datetime
    items: tuple[NextDoseItem, ...]
    is_overdue: bool = False