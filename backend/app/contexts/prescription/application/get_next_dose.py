from app.contexts.prescription.application.dto import NextDoseItem, NextDoseSlot
from app.contexts.prescription.domain.entities import Prescription
from app.contexts.prescription.domain.next_dose import DoseOccurrence, next_occurrence
from app.contexts.prescription.domain.repositories import PrescriptionRepository
from app.contexts.prescription.domain.value_objects import PatientId
from app.core.clock import Clock


class GetNextDoseUseCase:
    def __init__(self, prescriptions: PrescriptionRepository, clock: Clock) -> None:
        self._prescriptions = prescriptions
        self._clock = clock

    async def execute(self, patient_id: PatientId) -> NextDoseSlot | None:
        now = self._clock.now()
        upcoming: list[tuple[DoseOccurrence, Prescription]] = []
        for prescription in await self._prescriptions.list_active_for_patient(patient_id):
            occurrence = next_occurrence(prescription, now)
            if occurrence is not None:
                upcoming.append((occurrence, prescription))
        if not upcoming:
            return None

        earliest = min(occurrence.scheduled_for for occurrence, _ in upcoming)
        items = sorted(
            (
                NextDoseItem(
                    prescription_id=prescription.id,
                    schedule_id=occurrence.schedule_id,
                    medication=prescription.medication.value,
                    pills=prescription.dosage.pills,
                    strength=prescription.dosage.strength,
                )
                for occurrence, prescription in upcoming
                if occurrence.scheduled_for == earliest
            ),
            key=lambda item: item.medication,
        )
        return NextDoseSlot(scheduled_for=earliest, items=tuple(items))