"""Adaptadores entre `dispenser_iot` y `prescription`.

Es el único lugar autorizado a conocer ambos contextos: cada uno declara el puerto que
necesita y aquí se implementa con el otro.
"""

import logging
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.dispenser_iot.application.device_events import (
    DeviceEvent,
    DoseDispensedReported,
    DoseTakenReported,
    JamReported,
)
from app.contexts.dispenser_iot.application.dispensing import (
    DispenseTracker,
    TrackDispenseUseCase,
)
from app.contexts.dispenser_iot.domain.entities import DispenseRequest
from app.contexts.dispenser_iot.domain.exceptions import (
    DoseAlreadyCompletedError,
    DoseRecordingFailedError,
    PlannedDoseNotFoundError,
)
from app.contexts.dispenser_iot.domain.ports import PlannedDose
from app.contexts.dispenser_iot.domain.value_objects import DeviceId, OwnerId
from app.contexts.dispenser_iot.infrastructure.dispense_repository import (
    SqlAlchemyDispenseRequestRepository,
)
from app.contexts.prescription.application.register_dose import (
    RegisterDoseCommand,
    RegisterDoseUseCase,
)
from app.contexts.prescription.domain.exceptions import (
    DoseAlreadyRegisteredError,
    ScheduleNotFoundError,
)
from app.contexts.prescription.domain.next_dose import is_scheduled_occurrence
from app.contexts.prescription.domain.repositories import (
    DoseLogRepository,
    PrescriptionRepository,
)
from app.contexts.prescription.domain.value_objects import (
    ClientEventId,
    DoseSource,
    DoseStatus,
    PatientId,
    PrescriptionId,
    ScheduleId,
)
from app.contexts.prescription.infrastructure.repositories import (
    SqlAlchemyDoseLogRepository,
    SqlAlchemyPrescriptionRepository,
)
from app.core.clock import SystemClock
from app.core.database import SqlAlchemyUnitOfWork, get_session_factory
from app.core.errors import DomainError

logger = logging.getLogger(__name__)

# El mismo dose_id produce siempre el mismo client_event_id: DOSE_TAKEN repetido no duplica
DISPENSER_EVENT_NAMESPACE = uuid5(NAMESPACE_URL, "dosia:dispenser-dose")


class PrescriptionDosePlan:
    """Implementa DosePlanPort consultando el contexto de recetas."""

    def __init__(self, prescriptions: PrescriptionRepository, dose_logs: DoseLogRepository) -> None:
        self._prescriptions = prescriptions
        self._dose_logs = dose_logs

    async def plan(
        self,
        *,
        owner_id: OwnerId,
        prescription_id: UUID,
        schedule_id: UUID,
        scheduled_for: datetime,
    ) -> PlannedDose:
        scheduled_utc = scheduled_for.astimezone(UTC)
        prescription = await self._prescriptions.get(PrescriptionId(prescription_id))
        if prescription is None or prescription.patient_id != owner_id or not prescription.active:
            raise PlannedDoseNotFoundError("Planned dose not found")
        try:
            schedule = prescription.get_schedule(ScheduleId(schedule_id))
        except ScheduleNotFoundError as exc:
            raise PlannedDoseNotFoundError("Planned dose not found") from exc
        if not is_scheduled_occurrence(prescription, schedule, scheduled_utc):
            raise PlannedDoseNotFoundError("Planned dose not found")
        existing = await self._dose_logs.get_by_slot(prescription.id, schedule.id, scheduled_utc)
        if existing is not None:
            raise DoseAlreadyCompletedError("This dose was already registered")
        return PlannedDose(
            prescription_id=prescription_id,
            schedule_id=schedule_id,
            scheduled_for=scheduled_utc,
            pills=prescription.dosage.pills,
        )


class PrescriptionDoseRecorder:
    """Implementa DoseRecorderPort registrando un DoseLog con origen `dispenser`."""

    def __init__(self, register_dose: RegisterDoseUseCase) -> None:
        self._register_dose = register_dose

    async def record_taken(self, request: DispenseRequest, taken_at: datetime) -> None:
        command = RegisterDoseCommand(
            patient_id=PatientId(request.owner_id),
            prescription_id=PrescriptionId(request.prescription_id),
            schedule_id=ScheduleId(request.schedule_id),
            client_event_id=ClientEventId(uuid5(DISPENSER_EVENT_NAMESPACE, str(request.id))),
            status=DoseStatus.TAKEN,
            scheduled_for=request.scheduled_for,
            recorded_at=taken_at,
            source=DoseSource.DISPENSER,
        )
        try:
            await self._register_dose.execute(command)
        except DoseAlreadyRegisteredError:
            logger.info("Dose %s was already registered (confirmed in the app?)", request.id)
        except DomainError as exc:
            raise DoseRecordingFailedError(str(exc)) from exc

        

def build_dose_plan(session: AsyncSession) -> PrescriptionDosePlan:
    return PrescriptionDosePlan(
        SqlAlchemyPrescriptionRepository(session), SqlAlchemyDoseLogRepository(session)
    )


def build_dispense_tracker() -> DispenseTracker:
    """Seguimiento de órdenes con una sesión de BD corta por evento (los latidos no la usan)."""

    async def track(device_id: DeviceId, event: DeviceEvent) -> None:
        if isinstance(event, JamReported) and event.dose_id is None:
            return
        if not isinstance(event, DoseDispensedReported | DoseTakenReported | JamReported):
            return
        clock = SystemClock()
        async with get_session_factory()() as session:
            uow = SqlAlchemyUnitOfWork(session)
            register_dose = RegisterDoseUseCase(
                SqlAlchemyPrescriptionRepository(session),
                SqlAlchemyDoseLogRepository(session),
                uow,
                clock,
            )
            use_case = TrackDispenseUseCase(
                SqlAlchemyDispenseRequestRepository(session),
                PrescriptionDoseRecorder(register_dose),
                uow,
                clock,
            )
            await use_case.execute(device_id, event)

    return track