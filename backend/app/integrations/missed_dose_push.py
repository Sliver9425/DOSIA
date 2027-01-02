import logging
from collections import defaultdict
from collections.abc import Sequence
from uuid import UUID

from app.contexts.alerts.domain.entities import Alert
from app.contexts.caregiving.domain.repositories import CareLinkRepository
from app.contexts.caregiving.domain.value_objects import PatientId
from app.contexts.caregiving.infrastructure.repositories import SqlAlchemyCareLinkRepository
from app.contexts.notifications.application.notify import NotifyUsersUseCase
from app.contexts.notifications.interfaces.dependencies import build_notify_users
from app.core.database import get_session_factory

logger = logging.getLogger(__name__)

TITLE = "Toma sin registrar"


class CaregiverPushDispatcher:
    """Avisa a los cuidadores vinculados. El texto NO lleva el medicamento ni la hora: las
    notificaciones se ven con el teléfono bloqueado; los detalles van en `data` para abrir la app."""

    def __init__(self, links: CareLinkRepository, notify: NotifyUsersUseCase) -> None:
        self._links = links
        self._notify = notify

    async def dose_missed(self, alerts: Sequence[Alert]) -> None:
        by_patient: dict[UUID, list[Alert]] = defaultdict(list)
        for alert in alerts:
            by_patient[alert.patient_id].append(alert)
        for patient_id, patient_alerts in by_patient.items():
            count = len(patient_alerts)
            for link in await self._links.list_for_patient(PatientId(patient_id)):
                name = link.patient_name.value
                body = (
                    f"{name} no registró una toma. Abre Dosia para ver los detalles."
                    if count == 1
                    else f"{name} tiene {count} tomas sin registrar. Abre Dosia para ver los detalles."
                )
                await self._notify.execute(
                    user_ids=[link.caregiver_id],
                    title=TITLE,
                    body=body,
                    data={
                        "type": "dose_missed",
                        "patient_id": str(patient_id),
                        "alert_id": str(patient_alerts[0].id),
                        "count": str(count),
                    },
                )


async def notify_caregivers_of_missed_doses(alerts: Sequence[Alert]) -> None:
    """Se llama DESPUÉS de confirmar la transacción. Mejor esfuerzo: nunca rompe la tarea."""
    if not alerts:
        return
    try:
        async with get_session_factory()() as session:
            dispatcher = CaregiverPushDispatcher(
                SqlAlchemyCareLinkRepository(session), build_notify_users(session)
            )
            await dispatcher.dose_missed(alerts)
    except Exception:
        logger.exception("Could not send the missed-dose push notifications")