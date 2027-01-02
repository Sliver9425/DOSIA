from datetime import UTC, date, datetime, time
from uuid import uuid4

from app.contexts.prescription.domain.entities import Prescription, Schedule
from app.contexts.prescription.domain.value_objects import (
    Dosage,
    MedicationName,
    PatientId,
    Presentation,
    parse_timezone,
)
from app.contexts.promotions.domain.models import ActiveMedication
from app.integrations.promotions import ActiveMedicationsAdapter
from tests.prescription.in_memory import FixedClock, InMemoryPrescriptionRepository

NOW = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)


def make(name: str, patient: PatientId, *, nickname: str | None = None, end_date: date | None = None):  # noqa: ANN201
    return Prescription.create(
        patient_id=patient,
        medication=MedicationName(name),
        dosage=Dosage(pills=1),
        timezone=parse_timezone("America/Guayaquil"),
        start_date=date(2026, 12, 1),
        end_date=end_date,
        schedules=[Schedule.new(time(8, 0))],
        presentation=Presentation(nickname=nickname),
    )


async def test_only_current_active_prescriptions_of_the_patient_count_with_their_own_names() -> None:
    patient = PatientId(uuid4())
    current = make("Losartán 50 mg", patient, nickname="La de la presión")
    ended = make("Enalapril 10 mg", patient, end_date=date(2026, 12, 10))
    inactive = make("Metformina 850 mg", patient)
    inactive.active = False
    stranger = make("Atorvastatina 20 mg", PatientId(uuid4()))
    repository = InMemoryPrescriptionRepository([current, ended, inactive, stranger])

    adapter = ActiveMedicationsAdapter(repository, FixedClock(NOW))

    assert await adapter.list_active(patient) == [ActiveMedication("Losartán 50 mg", "La de la presión")]