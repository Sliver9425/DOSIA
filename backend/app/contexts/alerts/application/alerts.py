from uuid import UUID

from app.contexts.alerts.domain.entities import Alert
from app.contexts.alerts.domain.exceptions import AlertNotFoundError
from app.contexts.alerts.domain.repositories import AlertRepository
from app.core.clock import Clock
from app.core.unit_of_work import UnitOfWork


class ListAlertsUseCase:
    def __init__(self, alerts: AlertRepository) -> None:
        self._alerts = alerts

    async def execute(
        self, patient_id: UUID, *, unacknowledged_only: bool = True, limit: int = 50
    ) -> list[Alert]:
        return await self._alerts.list_for_patient(
            patient_id, unacknowledged_only=unacknowledged_only, limit=limit
        )


class AcknowledgeAlertUseCase:
    def __init__(self, alerts: AlertRepository, uow: UnitOfWork, clock: Clock) -> None:
        self._alerts = alerts
        self._uow = uow
        self._clock = clock

    async def execute(self, patient_id: UUID, alert_id: UUID, actor_id: UUID) -> Alert:
        alert = await self._alerts.get_for_update(alert_id)
        if alert is None or alert.patient_id != patient_id:
            raise AlertNotFoundError("Alert not found")
        if alert.acknowledge(actor_id, self._clock.now()):
            await self._alerts.save(alert)
            await self._uow.commit()
        return alert