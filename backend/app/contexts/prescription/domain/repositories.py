from typing import Protocol

from app.contexts.prescription.domain.entities import Prescription
from app.contexts.prescription.domain.value_objects import PatientId, PrescriptionId


class PrescriptionRepository(Protocol):
    async def add(self, prescription: Prescription) -> None: ...

    async def get(self, prescription_id: PrescriptionId) -> Prescription | None: ...

    async def list_active_for_patient(self, patient_id: PatientId) -> list[Prescription]: ...

    async def save(self, prescription: Prescription) -> None: ...