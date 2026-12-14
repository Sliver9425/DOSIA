from datetime import UTC, datetime
from uuid import uuid4

from app.contexts.alerts.domain.entities import AlertKind
from app.contexts.prescription.domain.value_objects import PatientId, PrescriptionId
from app.integrations.missed_doses import AlertingMissedDoseNotifier
from tests.alerts.in_memory import InMemoryAlertRepository
from tests.prescription.in_memory import FixedClock

NOW = datetime(2026, 12, 5, 4, 0, tzinfo=UTC)


async def test_notifier_creates_a_structured_dose_missed_alert() -> None:
    repo = InMemoryAlertRepository()
    patient, prescription = PatientId(uuid4()), PrescriptionId(uuid4())

    await AlertingMissedDoseNotifier(repo, FixedClock(NOW)).dose_missed(
        patient_id=patient,
        prescription_id=prescription,
        medication="Losartán 50 mg",
        scheduled_for=datetime(2026, 12, 4, 13, 0, tzinfo=UTC),
    )

    [alert] = repo.items.values()
    assert alert.kind is AlertKind.DOSE_MISSED
    assert alert.patient_id == patient
    assert alert.created_at == NOW
    assert alert.data == {
        "prescription_id": str(prescription),
        "medication": "Losartán 50 mg",
        "scheduled_for": "2026-12-04T13:00:00Z",
    }