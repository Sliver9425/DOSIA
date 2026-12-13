from dataclasses import dataclass
from datetime import datetime, timedelta

from app.contexts.prescription.domain.entities import DoseLog
from app.contexts.prescription.domain.exceptions import (
    DoseAlreadyRegisteredError,
    DuplicateClientEventError,
    FutureTimestampError,
    IdempotencyConflictError,
    InvalidOccurrenceError,
    PrescriptionNotFoundError,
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
from app.core.clock import Clock
from app.core.unit_of_work import UnitOfWork

CLOCK_SKEW_TOLERANCE = timedelta(minutes=5)


@dataclass(frozen=True, slots=True)
class RegisterDoseCommand:
    patient_id: PatientId
    prescription_id: PrescriptionId
    schedule_id: ScheduleId
    client_event_id: ClientEventId
    status: DoseStatus
    scheduled_for: datetime
    recorded_at: datetime
    source: DoseSource = DoseSource.APP


@dataclass(frozen=True, slots=True)
class RegisterDoseResult:
    dose_log: DoseLog
    created: bool  # False = reintento idempotente de un evento ya registrado


class RegisterDoseUseCase:
    def __init__(
        self,
        prescriptions: PrescriptionRepository,
        dose_logs: DoseLogRepository,
        uow: UnitOfWork,
        clock: Clock,
    ) -> None:
        self._prescriptions = prescriptions
        self._dose_logs = dose_logs
        self._uow = uow
        self._clock = clock

    async def execute(self, command: RegisterDoseCommand) -> RegisterDoseResult:
        # 1. Propiedad primero: así un client_event_id ajeno nunca revela datos
        prescription = await self._prescriptions.get(command.prescription_id)
        if prescription is None or prescription.patient_id != command.patient_id:
            raise PrescriptionNotFoundError("Prescription not found")

        candidate = DoseLog.register(
            prescription_id=command.prescription_id,
            schedule_id=command.schedule_id,
            client_event_id=command.client_event_id,
            status=command.status,
            scheduled_for=command.scheduled_for,
            recorded_at=command.recorded_at,
            source=command.source,
        )

        # 2. Idempotencia: un reintento no vuelve a validar ni a escribir
        existing = await self._dose_logs.get_by_client_event_id(command.client_event_id)
        if existing is not None:
            return self._replay(existing, candidate)

        # 3. Validaciones de negocio
        schedule = prescription.get_schedule(command.schedule_id)
        if not is_scheduled_occurrence(prescription, schedule, candidate.scheduled_for):
            raise InvalidOccurrenceError("scheduled_for does not match a real dose time")
        if candidate.recorded_at > self._clock.now() + CLOCK_SKEW_TOLERANCE:
            raise FutureTimestampError("recorded_at is in the future")
        slot_log = await self._dose_logs.get_by_slot(
            candidate.prescription_id, candidate.schedule_id, candidate.scheduled_for
        )
        if slot_log is not None:
            raise DoseAlreadyRegisteredError("This dose was already registered")

        # 4. Persistencia, tolerando la carrera entre dos peticiones idénticas
        try:
            await self._dose_logs.add(candidate)
        except DuplicateClientEventError:
            existing = await self._dose_logs.get_by_client_event_id(command.client_event_id)
            if existing is None:
                raise
            return self._replay(existing, candidate)
        await self._uow.commit()
        return RegisterDoseResult(dose_log=candidate, created=True)

    @staticmethod
    def _replay(existing: DoseLog, candidate: DoseLog) -> RegisterDoseResult:
        if not existing.same_event_as(candidate):
            raise IdempotencyConflictError("client_event_id was already used with other data")
        return RegisterDoseResult(dose_log=existing, created=False)