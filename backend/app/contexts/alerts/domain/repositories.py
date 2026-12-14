from typing import Protocol
from uuid import UUID

from app.contexts.alerts.domain.entities import Alert


class AlertRepository(Protocol):
    async def add(self, alert: Alert) -> None: ...

    async def get_for_update(self, alert_id: UUID) -> Alert | None: ...

    async def list_for_patient(
        self, patient_id: UUID, *, unacknowledged_only: bool, limit: int
    ) -> list[Alert]:
        """Más recientes primero."""

    async def save(self, alert: Alert) -> None: ...