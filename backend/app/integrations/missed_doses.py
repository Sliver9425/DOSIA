from datetime import datetime

from app.contexts.alerts.domain.entities import Alert, AlertKind
from app.contexts.alerts.domain.repositories import AlertRepository
from app.contexts.alerts.infrastructure.repositories import SqlAlchemyAlertRepository
from app.contexts.prescription.application.missed_doses import MarkMissedDosesUseCase
from app.contexts.prescription.domain.value_objects import PatientId, PrescriptionId
from app.contexts.prescription.infrastructure.repositories import (
    SqlAlchemyDoseLogRepository,
    SqlAlchemyPrescriptionRepository,
)
from app.core.clock import Clock, SystemClock
from app.core.database import SqlAlchemyUnitOfWork, get_session_factory


class AlertingMissedDoseNotifier:
    """Implementa MissedDoseNotifier (puerto de prescription) creando alertas."""

    def __init__(self, alerts: AlertRepository, clock: Clock) -> None:
        self._alerts = alerts
        self._clock = clock

    async def dose_missed(
        self,
        *,
        patient_id: PatientId,
        prescription_id: PrescriptionId,
        medication: str,
        scheduled_for: datetime,
    ) -> None:
        alert = Alert.create(
            patient_id=patient_id,
            kind=AlertKind.DOSE_MISSED,
            data={
                "prescription_id": str(prescription_id),
                "medication": medication,
                "scheduled_for": scheduled_for.isoformat().replace("+00:00", "Z"),
            },
            now=self._clock.now(),
        )
        await self._alerts.add(alert)


async def check_missed_doses() -> None:
    """Tarea periódica: una sesión por ejecución, con registro y alerta en la misma transacción."""
    clock = SystemClock()
    async with get_session_factory()() as session:
        use_case = MarkMissedDosesUseCase(
            SqlAlchemyPrescriptionRepository(session),
            SqlAlchemyDoseLogRepository(session),
            AlertingMissedDoseNotifier(SqlAlchemyAlertRepository(session), clock),
            SqlAlchemyUnitOfWork(session),
            clock,
        )
        await use_case.execute()