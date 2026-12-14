from datetime import UTC, date, datetime, time
from uuid import uuid4

from app.contexts.prescription.application.get_next_dose import GetNextDoseUseCase
from app.contexts.prescription.domain.entities import DoseLog, Prescription, Schedule
from app.contexts.prescription.domain.value_objects import (
    ClientEventId,
    Dosage,
    DoseStatus,
    MedicationName,
    PatientId,
    PrescriptionId,
    parse_timezone,
)
from tests.prescription.in_memory import InMemoryDoseLogRepository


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
        InMemoryPrescriptionRepository([]),InMemoryDoseLogRepository(), FixedClock(datetime(2026, 12, 4, 15, 0, tzinfo=UTC))
    )
    assert await use_case.execute(PatientId(uuid4())) is None


async def test_ignores_prescriptions_of_other_patients() -> None:
    other = make_prescription(PatientId(uuid4()), "Losartán 50 mg", time(8, 0))
    use_case = GetNextDoseUseCase(
        InMemoryPrescriptionRepository([other]),
        InMemoryDoseLogRepository(),
        FixedClock(datetime(2026, 12, 4, 15, 0, tzinfo=UTC)),
    )
    assert await use_case.execute(PatientId(uuid4())) is None


async def test_returns_earliest_slot_across_prescriptions() -> None:
    patient = PatientId(uuid4())
    morning = make_prescription(patient, "Losartán 50 mg", time(8, 0))
    evening = make_prescription(patient, "Metformina 850 mg", time(20, 0), pills=2)
    use_case = GetNextDoseUseCase(
        InMemoryPrescriptionRepository([morning, evening]),InMemoryDoseLogRepository(),
        FixedClock(datetime(2026, 12, 4, 16, 0, tzinfo=UTC)),  # 10:00 en Guayaquil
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
        InMemoryDoseLogRepository(),
        FixedClock(datetime(2026, 12, 4, 12, 0, tzinfo=UTC)),  # 07:00 en Guayaquil
    )
    slot = await use_case.execute(patient)
    assert slot is not None
    assert slot.scheduled_for == datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
    assert [item.medication for item in slot.items] == ["Aspirina 100 mg", "Losartán 50 mg"]


def make_log(prescription: Prescription, status: DoseStatus, scheduled_for: datetime) -> DoseLog:
    return DoseLog.register(
        prescription_id=prescription.id,
        schedule_id=prescription.schedules[0].id,
        client_event_id=ClientEventId(uuid4()),
        status=status,
        scheduled_for=scheduled_for,
        recorded_at=scheduled_for,
    )


async def test_skips_slots_already_taken_or_skipped() -> None:
    for status in (DoseStatus.TAKEN, DoseStatus.SKIPPED):
        patient = PatientId(uuid4())
        prescription = make_prescription(patient, "Losartán 50 mg", time(8, 0))
        dose_logs = InMemoryDoseLogRepository()
        await dose_logs.add(make_log(prescription, status, datetime(2026, 12, 4, 13, 0, tzinfo=UTC)))
        use_case = GetNextDoseUseCase(
            InMemoryPrescriptionRepository([prescription]),
            dose_logs,
            FixedClock(datetime(2026, 12, 4, 12, 0, tzinfo=UTC)),  # 07:00 en Guayaquil
        )

        slot = await use_case.execute(patient)

        assert slot is not None
        assert slot.scheduled_for == datetime(2026, 12, 5, 13, 0, tzinfo=UTC)


async def test_other_medications_of_the_same_slot_remain() -> None:
    patient = PatientId(uuid4())
    losartan = make_prescription(patient, "Losartán 50 mg", time(8, 0))
    aspirin = make_prescription(patient, "Aspirina 100 mg", time(8, 0))
    dose_logs = InMemoryDoseLogRepository()
    await dose_logs.add(make_log(losartan, DoseStatus.TAKEN, datetime(2026, 12, 4, 13, 0, tzinfo=UTC)))
    use_case = GetNextDoseUseCase(
        InMemoryPrescriptionRepository([losartan, aspirin]),
        dose_logs,
        FixedClock(datetime(2026, 12, 4, 12, 0, tzinfo=UTC)),
    )

    slot = await use_case.execute(patient)

    assert slot is not None
    assert slot.scheduled_for == datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
    assert [item.medication for item in slot.items] == ["Aspirina 100 mg"]


async def test_skips_several_consecutive_registered_slots() -> None:
    patient = PatientId(uuid4())
    prescription = make_prescription(patient, "Losartán 50 mg", time(8, 0))
    dose_logs = InMemoryDoseLogRepository()
    for day in (4, 5, 6):
        slot_time = datetime(2026, 12, day, 13, 0, tzinfo=UTC)
        await dose_logs.add(make_log(prescription, DoseStatus.TAKEN, slot_time))
    use_case = GetNextDoseUseCase(
        InMemoryPrescriptionRepository([prescription]),
        dose_logs,
        FixedClock(datetime(2026, 12, 4, 12, 0, tzinfo=UTC)),
    )

    slot = await use_case.execute(patient)

    assert slot is not None
    assert slot.scheduled_for == datetime(2026, 12, 7, 13, 0, tzinfo=UTC)


async def test_returns_none_when_every_remaining_slot_is_registered() -> None:
    patient = PatientId(uuid4())
    prescription = Prescription.create(
        patient_id=patient,
        medication=MedicationName("Losartán 50 mg"),
        dosage=Dosage(pills=1),
        timezone=parse_timezone("America/Guayaquil"),
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 4),
        schedules=[Schedule.new(time(8, 0))],
    )
    dose_logs = InMemoryDoseLogRepository()
    await dose_logs.add(make_log(prescription, DoseStatus.TAKEN, datetime(2026, 12, 4, 13, 0, tzinfo=UTC)))
    use_case = GetNextDoseUseCase(
        InMemoryPrescriptionRepository([prescription]),
        dose_logs,
        FixedClock(datetime(2026, 12, 4, 12, 0, tzinfo=UTC)),
    )

    assert await use_case.execute(patient) is None


async def test_an_overdue_slot_within_the_grace_window_is_returned_and_flagged() -> None:
    patient = PatientId(uuid4())
    prescription = make_prescription(patient, "Losartán 50 mg", time(8, 0))
    use_case = GetNextDoseUseCase(
        InMemoryPrescriptionRepository([prescription]),
        InMemoryDoseLogRepository(),
        FixedClock(datetime(2026, 12, 4, 14, 0, tzinfo=UTC)),  # 09:00 local: 1 h de retraso
    )
    slot = await use_case.execute(patient)
    assert slot is not None
    assert slot.scheduled_for == datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
    assert slot.is_overdue is True


async def test_slots_beyond_the_grace_window_are_not_offered() -> None:
    patient = PatientId(uuid4())
    prescription = make_prescription(patient, "Losartán 50 mg", time(8, 0))
    use_case = GetNextDoseUseCase(
        InMemoryPrescriptionRepository([prescription]),
        InMemoryDoseLogRepository(),
        FixedClock(datetime(2026, 12, 4, 16, 0, tzinfo=UTC)),  # 11:00 local: 3 h de retraso
    )
    slot = await use_case.execute(patient)
    assert slot is not None
    assert slot.scheduled_for == datetime(2026, 12, 5, 13, 0, tzinfo=UTC)
    assert slot.is_overdue is False


async def test_slots_before_monitoring_started_are_not_overdue() -> None:
    patient = PatientId(uuid4())
    prescription = Prescription.create(
        patient_id=patient,
        medication=MedicationName("Losartán 50 mg"),
        dosage=Dosage(pills=1),
        timezone=parse_timezone("America/Guayaquil"),
        start_date=date(2026, 12, 4),
        schedules=[Schedule.new(time(8, 0))],
        monitored_since=datetime(2026, 12, 4, 13, 30, tzinfo=UTC),  # creada después de las 08:00
    )
    use_case = GetNextDoseUseCase(
        InMemoryPrescriptionRepository([prescription]),
        InMemoryDoseLogRepository(),
        FixedClock(datetime(2026, 12, 4, 14, 0, tzinfo=UTC)),
    )
    slot = await use_case.execute(patient)
    assert slot is not None
    assert slot.scheduled_for == datetime(2026, 12, 5, 13, 0, tzinfo=UTC)