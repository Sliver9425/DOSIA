import logging
from datetime import datetime
from typing import Protocol
from uuid import NAMESPACE_URL, uuid5

from app.contexts.prescription.domain.entities import DoseLog, Prescription
from app.contexts.prescription.domain.exceptions import (
    DoseAlreadyRegisteredError,
    DuplicateClientEventError,
)
from app.contexts.prescription.domain.next_dose import DoseOccurrence, iter_occurrences
from app.contexts.prescription.domain.repositories import (
    DoseLogRepository,
    PrescriptionRepository,
)
from app.contexts.prescription.domain.value_objects import (
    DOSE_GRACE_WINDOW,
    MISSED_LOOKBACK,
    ClientEventId,
    DoseSource,
    DoseStatus,
    PatientId,
    PrescriptionId,
)
from app.core.clock import Clock
from app.core.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)

# El mismo (receta, horario, hora) produce siempre el mismo client_event_id: la tarea es idempotente
MISSED_EVENT_NAMESPACE = uuid5(NAMESPACE_URL, "dosia:missed-dose")
SEARCH_DAYS = 4  # cubre MISSED_LOOKBACK (48 h) más el margen del día local


class MissedDoseNotifier(Protocol):
    async def dose_missed(
        self,
        *,
        patient_id: PatientId,
        prescription_id: PrescriptionId,
        medication: str,
        scheduled_for: datetime,
    ) -> None: ...


class MarkMissedDosesUseCase:
    """Registra como `missed` las franjas vencidas (pasada la gracia) que no tienen registro."""

    def __init__(
        self,
        prescriptions: PrescriptionRepository,
        dose_logs: DoseLogRepository,
        notifier: MissedDoseNotifier,
        uow: UnitOfWork,
        clock: Clock,
    ) -> None:
        self._prescriptions = prescriptions
        self._dose_logs = dose_logs
        self._notifier = notifier
        self._uow = uow
        self._clock = clock

    async def execute(self) -> int:
        now = self._clock.now()
        cutoff = now - DOSE_GRACE_WINDOW
        since = now - MISSED_LOOKBACK
        prescriptions = await self._prescriptions.list_active()
        if not prescriptions:
            return 0

        logged = await self._dose_logs.list_logged_slots(
            [prescription.id for prescription in prescriptions], since=since, until=cutoff
        )
        marked = 0
        for prescription in prescriptions:
            floor = max(since, prescription.tracking_start)
            for occurrence in iter_occurrences(prescription, floor, days=SEARCH_DAYS):
                if occurrence.scheduled_for >= cutoff:
                    break  # el generador es cronológico: el resto aún está dentro de la gracia
                slot = (occurrence.prescription_id, occurrence.schedule_id, occurrence.scheduled_for)
                if slot not in logged and await self._mark(prescription, occurrence, now):
                    marked += 1
        if marked:
            await self._uow.commit()
            logger.info("Marked %d missed doses", marked)
        return marked

    async def _mark(
        self, prescription: Prescription, occurrence: DoseOccurrence, now: datetime
    ) -> bool:
        event_key = f"{prescription.id}:{occurrence.schedule_id}:{occurrence.scheduled_for.isoformat()}"
        log = DoseLog.register(
            prescription_id=prescription.id,
            schedule_id=occurrence.schedule_id,
            client_event_id=ClientEventId(uuid5(MISSED_EVENT_NAMESPACE, event_key)),
            status=DoseStatus.MISSED,
            scheduled_for=occurrence.scheduled_for,
            recorded_at=now,
            source=DoseSource.SYSTEM,
        )
        try:
            await self._dose_logs.add(log)
        except (DoseAlreadyRegisteredError, DuplicateClientEventError):
            return False  # el paciente se adelantó o ya lo marcó otra ejecución
        await self._notifier.dose_missed(
            patient_id=prescription.patient_id,
            prescription_id=prescription.id,
            medication=prescription.medication.value,
            scheduled_for=occurrence.scheduled_for,
        )
        return True