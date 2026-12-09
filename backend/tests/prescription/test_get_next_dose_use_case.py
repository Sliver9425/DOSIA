from datetime import UTC, date, datetime, time
from uuid import uuid4

from app.contexts.prescription.application.get_next_dose import GetNextDoseUseCase
from app.contexts.prescription.domain.entities import Prescription, Schedule
from app.contexts.prescription.domain.value_objects import (
    Dosage,
    MedicationName,
    PatientId,
    PrescriptionId,
    parse_timezone,
)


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


class FixedClock:
    def __init__(self, instant: datetime) -> None:
        self._instant = instant

    def now(self) -> datetime:
        return self._instant


def make_prescription(patient_id: PatientId, name: str, at: time, pills: int = 1) -> Prescription:
    return Prescription.create(
        patient_id=patient_id,
        medication=MedicationName(name),
        dosage=Dosage(pills=pills),
        timezone=parse_timezone("America/Guayaquil"),
        start_date=date(2026, 12, 1),
        schedules=[Schedule.new(at)],
    )


async def test_returns_none_when_patient_has_no_prescriptions() -> None:
    use_case = GetNextDoseUseCase(
        InMemoryPrescriptionRepository([]), FixedClock(datetime(2026, 12, 4, 15, 0, tzinfo=UTC))
    )
    assert await use_case.execute(PatientId(uuid4())) is None


async def test_ignores_prescriptions_of_other_patients() -> None:
    other = make_prescription(PatientId(uuid4()), "Losartán 50 mg", time(8, 0))
    use_case = GetNextDoseUseCase(
        InMemoryPrescriptionRepository([other]),
        FixedClock(datetime(2026, 12, 4, 15, 0, tzinfo=UTC)),
    )
    assert await use_case.execute(PatientId(uuid4())) is None


async def test_returns_earliest_slot_across_prescriptions() -> None:
    patient = PatientId(uuid4())
    morning = make_prescription(patient, "Losartán 50 mg", time(8, 0))
    evening = make_prescription(patient, "Metformina 850 mg", time(20, 0), pills=2)
    use_case = GetNextDoseUseCase(
        InMemoryPrescriptionRepository([morning, evening]),
        FixedClock(datetime(2026, 12, 4, 15, 0, tzinfo=UTC)),  # 10:00 en Guayaquil
    )
    slot = await use_case.execute(patient)
    assert slot is not None
    assert slot.scheduled_for == datetime(2026, 12, 5, 1, 0, tzinfo=UTC)
    assert [item.medication for item in slot.items] == ["Metformina 850 mg"]
    assert slot.items[0].pills == 2


async def test_groups_medications_scheduled_at_the_same_instant() -> None:
    patient = PatientId(uuid4())
    losartan = make_prescription(patient, "Losartán 50 mg", time(8, 0))
    aspirin = make_prescription(patient, "Aspirina 100 mg", time(8, 0))
    use_case = GetNextDoseUseCase(
        InMemoryPrescriptionRepository([losartan, aspirin]),
        FixedClock(datetime(2026, 12, 4, 12, 0, tzinfo=UTC)),  # 07:00 en Guayaquil
    )
    slot = await use_case.execute(patient)
    assert slot is not None
    assert slot.scheduled_for == datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
    assert [item.medication for item in slot.items] == ["Aspirina 100 mg", "Losartán 50 mg"]