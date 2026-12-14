from dataclasses import dataclass
from datetime import datetime

from app.contexts.prescription.domain.value_objects import PrescriptionId, ScheduleId


@dataclass(frozen=True, slots=True)
class NextDoseItem:
    prescription_id: PrescriptionId
    schedule_id: ScheduleId
    medication: str
    pills: int
    strength: str | None


@dataclass(frozen=True, slots=True)
class NextDoseSlot:
    """Todos los medicamentos que se toman en el mismo instante (UTC)."""

    scheduled_for: datetime
    items: tuple[NextDoseItem, ...]
    is_overdue: bool = False