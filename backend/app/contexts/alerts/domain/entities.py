from datetime import UTC, datetime
from enum import StrEnum
from typing import Self
from uuid import UUID, uuid4


class AlertKind(StrEnum):
    DOSE_MISSED = "dose_missed"


class Alert:
    """Aviso para el paciente y sus cuidadores. `data` es estructurado: la app redacta el texto."""

    def __init__(
        self,
        *,
        id: UUID,
        patient_id: UUID,
        kind: AlertKind,
        data: dict[str, str],
        created_at: datetime,
        acknowledged_at: datetime | None = None,
        acknowledged_by: UUID | None = None,
    ) -> None:
        self.id = id
        self.patient_id = patient_id
        self.kind = kind
        self.data = data
        self.created_at = created_at.astimezone(UTC)
        self.acknowledged_at = acknowledged_at.astimezone(UTC) if acknowledged_at else None
        self.acknowledged_by = acknowledged_by

    @classmethod
    def create(
        cls, *, patient_id: UUID, kind: AlertKind, data: dict[str, str], now: datetime
    ) -> Self:
        return cls(id=uuid4(), patient_id=patient_id, kind=kind, data=data, created_at=now)

    def acknowledge(self, by: UUID, at: datetime) -> bool:
        """Devuelve True si cambió. Atendida una vez, lo está para todos (gana el primero)."""
        if self.acknowledged_at is not None:
            return False
        self.acknowledged_at = at.astimezone(UTC)
        self.acknowledged_by = by
        return True