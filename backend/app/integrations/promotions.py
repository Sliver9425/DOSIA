from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.prescription.domain.repositories import PrescriptionRepository
from app.contexts.prescription.domain.value_objects import PatientId
from app.contexts.prescription.infrastructure.repositories import SqlAlchemyPrescriptionRepository
from app.contexts.promotions.domain.models import ActiveMedication
from app.core.clock import Clock


class ActiveMedicationsAdapter:
    """Implementa ActiveMedicationsPort (puerto de promotions) con las recetas vigentes."""

    def __init__(self, prescriptions: PrescriptionRepository, clock: Clock) -> None:
        self._prescriptions = prescriptions
        self._clock = clock

    async def list_active(self, patient_id: UUID) -> list[ActiveMedication]:
        now = self._clock.now()
        return [
            ActiveMedication(name=prescription.medication.value, display_name=prescription.display_name)
            for prescription in await self._prescriptions.list_active_for_patient(PatientId(patient_id))
            if prescription.is_active_on(now.astimezone(prescription.timezone).date())
        ]


def build_active_medications(session: AsyncSession, clock: Clock) -> ActiveMedicationsAdapter:
    return ActiveMedicationsAdapter(SqlAlchemyPrescriptionRepository(session), clock)