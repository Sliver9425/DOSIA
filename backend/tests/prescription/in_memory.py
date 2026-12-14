from collections.abc import Sequence
from datetime import datetime

from app.contexts.prescription.domain.entities import DoseLog, Prescription
from app.contexts.prescription.domain.exceptions import (
    DoseAlreadyRegisteredError,
    DuplicateClientEventError,
)
from app.contexts.prescription.domain.value_objects import (
    ClientEventId,
    PatientId,
    PrescriptionId,
    ScheduleId,
)


class FixedClock:
    def __init__(self, instant: datetime) -> None:
        self._instant = instant

    def now(self) -> datetime:
        return self._instant


class InMemoryPrescriptionRepository:
    def __init__(self, prescriptions: list[Prescription]) -> None:
        self._items = list(prescriptions)

    async def add(self, prescription: Prescription) -> None:
        self._items.append(prescription)

    async def get(self, prescription_id: PrescriptionId) -> Prescription | None:
        return next((p for p in self._items if p.id == prescription_id), None)

    async def list_active_for_patient(self, patient_id: PatientId) -> list[Prescription]:
        return [p for p in self._items if p.patient_id == patient_id and p.active]

    async def save(self, prescription: Prescription) -> None:
        return None
    
    async def get_for_update(self, prescription_id: PrescriptionId) -> Prescription | None:
        return await self.get(prescription_id)

    async def list_for_patient(self, patient_id: PatientId) -> list[Prescription]:
        return [p for p in self._items if p.patient_id == patient_id]

    async def list_active(self) -> list[Prescription]:
        return [p for p in self._items if p.active]


class InMemoryDoseLogRepository:
    def __init__(self) -> None:
        self.items: list[DoseLog] = []

    async def add(self, dose_log: DoseLog) -> None:
        if any(item.client_event_id == dose_log.client_event_id for item in self.items):
            raise DuplicateClientEventError("client_event_id already exists")
        if await self.get_by_slot(
            dose_log.prescription_id, dose_log.schedule_id, dose_log.scheduled_for
        ):
            raise DoseAlreadyRegisteredError("slot already registered")
        self.items.append(dose_log)

    async def get_by_client_event_id(self, client_event_id: ClientEventId) -> DoseLog | None:
        return next((i for i in self.items if i.client_event_id == client_event_id), None)

    async def get_by_slot(
        self, prescription_id: PrescriptionId, schedule_id: ScheduleId, scheduled_for: datetime
    ) -> DoseLog | None:
        return next(
            (
                i
                for i in self.items
                if i.prescription_id == prescription_id
                and i.schedule_id == schedule_id
                and i.scheduled_for == scheduled_for
            ),
            None,
        )

    async def list_logged_slots(
        self, prescription_ids: Sequence[PrescriptionId], *, since: datetime, until: datetime
    ) -> set[tuple[PrescriptionId, ScheduleId, datetime]]:
        wanted = set(prescription_ids)
        return {
            (log.prescription_id, log.schedule_id, log.scheduled_for)
            for log in self.items
            if log.prescription_id in wanted and since <= log.scheduled_for <= until
        }

    
class FakeUnitOfWork:
    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1    