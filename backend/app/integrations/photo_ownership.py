from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.prescription.domain.repositories import PrescriptionRepository
from app.contexts.prescription.domain.value_objects import PrescriptionId
from app.contexts.prescription.infrastructure.repositories import SqlAlchemyPrescriptionRepository


class PrescriptionPhotoOwnership:
    """Implementa PrescriptionOwnershipPort (puerto de photos) consultando recetas."""

    def __init__(self, prescriptions: PrescriptionRepository) -> None:
        self._prescriptions = prescriptions

    async def belongs_to(self, patient_id: UUID, prescription_id: UUID) -> bool:
        prescription = await self._prescriptions.get(PrescriptionId(prescription_id))
        return prescription is not None and prescription.patient_id == patient_id


def build_prescription_ownership(session: AsyncSession) -> PrescriptionPhotoOwnership:
    return PrescriptionPhotoOwnership(SqlAlchemyPrescriptionRepository(session))