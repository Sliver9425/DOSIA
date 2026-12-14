from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from app.contexts.prescription.domain.entities import DoseLog, Prescription
from app.contexts.prescription.domain.value_objects import (
    ClientEventId,
    PatientId,
    PrescriptionId,
    ScheduleId,
)

LoggedSlot = tuple[PrescriptionId, ScheduleId, datetime]

class PrescriptionRepository(Protocol):
    async def add(self, prescription: Prescription) -> None: ...

    async def get(self, prescription_id: PrescriptionId) -> Prescription | None: ...

    async def get_for_update(self, prescription_id: PrescriptionId) -> Prescription | None:
        """Como `get`, pero bloquea la receta hasta el commit (evita pérdida de actualizaciones)."""

    async def list_active_for_patient(self, patient_id: PatientId) -> list[Prescription]: ...

    async def list_for_patient(self, patient_id: PatientId) -> list[Prescription]:
        """Todas las recetas del paciente, activas e inactivas."""

    async def save(self, prescription: Prescription) -> None:
        """Lanza DuplicateScheduleError si se violan las restricciones de unicidad de horarios."""

    async def list_active(self) -> list[Prescription]:
        """Todas las recetas activas, de todos los pacientes (lo usa la tarea de tomas perdidas)."""


class DoseLogRepository(Protocol):
    async def add(self, dose_log: DoseLog) -> None:
        """Lanza DuplicateClientEventError o DoseAlreadyRegisteredError ante unicidad."""

    async def get_by_client_event_id(self, client_event_id: ClientEventId) -> DoseLog | None: ...

    async def get_by_slot(
        self, prescription_id: PrescriptionId, schedule_id: ScheduleId, scheduled_for: datetime
    ) -> DoseLog | None: ...

    async def list_logged_slots(
        self, prescription_ids: Sequence[PrescriptionId], *, since: datetime, until: datetime
    ) -> set[LoggedSlot]:
        """Franjas (receta, horario, hora programada) con algún registro entre `since` y `until`."""