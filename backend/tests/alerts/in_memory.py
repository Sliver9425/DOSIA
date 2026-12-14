from uuid import UUID

from app.contexts.alerts.domain.entities import Alert


class InMemoryAlertRepository:
    def __init__(self) -> None:
        self.items: dict[UUID, Alert] = {}

    async def add(self, alert: Alert) -> None:
        self.items[alert.id] = alert

    async def get_for_update(self, alert_id: UUID) -> Alert | None:
        return self.items.get(alert_id)

    async def list_for_patient(
        self, patient_id: UUID, *, unacknowledged_only: bool, limit: int
    ) -> list[Alert]:
        found = [
            a
            for a in self.items.values()
            if a.patient_id == patient_id and (not unacknowledged_only or a.acknowledged_at is None)
        ]
        return sorted(found, key=lambda alert: alert.created_at, reverse=True)[:limit]

    async def save(self, alert: Alert) -> None:
        self.items[alert.id] = alert