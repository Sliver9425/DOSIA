from datetime import timedelta

from app.contexts.prescription.application.dto import NextDoseItem, NextDoseSlot
from app.contexts.prescription.domain.entities import Prescription
from app.contexts.prescription.domain.next_dose import DoseOccurrence, iter_occurrences
from app.contexts.prescription.domain.repositories import (
    DoseLogRepository,
    PrescriptionRepository,
)
from app.contexts.prescription.domain.value_objects import DOSE_GRACE_WINDOW, PatientId
from app.core.clock import Clock

# Días hacia delante en los que se busca la siguiente franja libre (puede haber varias ya registradas)
SEARCH_HORIZON_DAYS = 15


class GetNextDoseUseCase:
    def __init__(
        self,
        prescriptions: PrescriptionRepository,
        dose_logs: DoseLogRepository,
        clock: Clock,
    ) -> None:
        self._prescriptions = prescriptions
        self._dose_logs = dose_logs
        self._clock = clock

    async def execute(self, patient_id: PatientId) -> NextDoseSlot | None:
        now = self._clock.now()
        since = now - DOSE_GRACE_WINDOW  # una toma atrasada se sigue ofreciendo durante la gracia
        prescriptions = await self._prescriptions.list_active_for_patient(patient_id)
        if not prescriptions:
            return None

        logged = await self._dose_logs.list_logged_slots(
            [prescription.id for prescription in prescriptions],
            since=since,
            until=now + timedelta(days=SEARCH_HORIZON_DAYS + 2),
        )

        upcoming: list[tuple[DoseOccurrence, Prescription]] = []
        for prescription in prescriptions:
            floor = max(since, prescription.tracking_start)
            for occurrence in iter_occurrences(prescription, floor, days=SEARCH_HORIZON_DAYS):
                slot = (occurrence.prescription_id, occurrence.schedule_id, occurrence.scheduled_for)
                if slot not in logged:
                    upcoming.append((occurrence, prescription))
                    break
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
                    nickname=prescription.presentation.nickname,
                    purpose=prescription.presentation.purpose,
                    color=prescription.presentation.color,
                )
                for occurrence, prescription in upcoming
                if occurrence.scheduled_for == earliest
            ),
            key=lambda item: item.medication,
        )
        return NextDoseSlot(scheduled_for=earliest, items=tuple(items), is_overdue=earliest < now)