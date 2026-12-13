from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import uuid4

import pytest

from app.contexts.dispenser_iot.domain.entities import DispenseRequest
from app.contexts.dispenser_iot.domain.exceptions import (
    DoseAlreadyCompletedError,
    DoseRecordingFailedError,
    PlannedDoseNotFoundError,
)
from app.contexts.dispenser_iot.domain.ports import PlannedDose
from app.contexts.dispenser_iot.domain.value_objects import DeviceId, OwnerId
from app.contexts.prescription.application.register_dose import (
    RegisterDoseCommand,
    RegisterDoseUseCase,
)
from app.contexts.prescription.domain.entities import DoseLog, Prescription, Schedule
from app.contexts.prescription.domain.value_objects import (
    ClientEventId,
    Dosage,
    DoseSource,
    DoseStatus,
    MedicationName,
    PatientId,
    ScheduleId,
    parse_timezone,
)
from app.integrations.dispensing import PrescriptionDosePlan, PrescriptionDoseRecorder
from tests.prescription.in_memory import (
    FakeUnitOfWork,
    FixedClock,
    InMemoryDoseLogRepository,
    InMemoryPrescriptionRepository,
)

SLOT = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)  # 08:00 en Guayaquil
NOW = SLOT + timedelta(minutes=10)
TAKEN_AT = SLOT + timedelta(minutes=5)


@dataclass
class Setup:
    owner: OwnerId
    prescription: Prescription
    dose_logs: InMemoryDoseLogRepository
    register_dose: RegisterDoseUseCase
    plan: PrescriptionDosePlan
    recorder: PrescriptionDoseRecorder

    @property
    def schedule_id(self) -> ScheduleId:
        return self.prescription.schedules[0].id

    def request(self, **overrides: Any) -> DispenseRequest:
        params: dict[str, Any] = {
            "device_id": DeviceId("dosia-001"),
            "owner_id": self.owner,
            "prescription_id": self.prescription.id,
            "schedule_id": self.schedule_id,
            "scheduled_for": SLOT,
            "pills": 2,
            "compartment": None,
            "requested_at": SLOT,
        }
        params.update(overrides)
        return DispenseRequest.create(**params)


def make_setup() -> Setup:
    owner = OwnerId(uuid4())
    prescription = Prescription.create(
        patient_id=PatientId(owner),
        medication=MedicationName("Losartán 50 mg"),
        dosage=Dosage(pills=2),
        timezone=parse_timezone("America/Guayaquil"),
        start_date=date(2026, 12, 1),
        schedules=[Schedule.new(time(8, 0))],
    )
    prescriptions = InMemoryPrescriptionRepository([prescription])
    dose_logs = InMemoryDoseLogRepository()
    register_dose = RegisterDoseUseCase(prescriptions, dose_logs, FakeUnitOfWork(), FixedClock(NOW))
    return Setup(
        owner=owner,
        prescription=prescription,
        dose_logs=dose_logs,
        register_dose=register_dose,
        plan=PrescriptionDosePlan(prescriptions, dose_logs),
        recorder=PrescriptionDoseRecorder(register_dose),
    )


async def test_plan_returns_the_pills_of_a_pending_slot() -> None:
    setup = make_setup()
    planned = await setup.plan.plan(
        owner_id=setup.owner,
        prescription_id=setup.prescription.id,
        schedule_id=setup.schedule_id,
        scheduled_for=SLOT,
    )
    assert planned == PlannedDose(
        prescription_id=setup.prescription.id,
        schedule_id=setup.schedule_id,
        scheduled_for=SLOT,
        pills=2,
    )


async def test_plan_rejects_foreign_unknown_wrong_time_and_inactive_slots() -> None:
    setup = make_setup()
    base: dict[str, Any] = {
        "owner_id": setup.owner,
        "prescription_id": setup.prescription.id,
        "schedule_id": setup.schedule_id,
        "scheduled_for": SLOT,
    }
    rejected = (
        {**base, "owner_id": OwnerId(uuid4())},
        {**base, "prescription_id": uuid4()},
        {**base, "schedule_id": uuid4()},
        {**base, "scheduled_for": SLOT + timedelta(minutes=1)},
    )
    for kwargs in rejected:
        with pytest.raises(PlannedDoseNotFoundError):
            await setup.plan.plan(**kwargs)

    setup.prescription.deactivate()
    with pytest.raises(PlannedDoseNotFoundError):
        await setup.plan.plan(**base)


async def test_plan_rejects_a_slot_that_already_has_a_dose_log() -> None:
    setup = make_setup()
    await setup.dose_logs.add(
        DoseLog.register(
            prescription_id=setup.prescription.id,
            schedule_id=setup.schedule_id,
            client_event_id=ClientEventId(uuid4()),
            status=DoseStatus.TAKEN,
            scheduled_for=SLOT,
            recorded_at=TAKEN_AT,
        )
    )
    with pytest.raises(DoseAlreadyCompletedError):
        await setup.plan.plan(
            owner_id=setup.owner,
            prescription_id=setup.prescription.id,
            schedule_id=setup.schedule_id,
            scheduled_for=SLOT,
        )


async def test_recorder_registers_a_dispenser_dose_log_idempotently() -> None:
    setup = make_setup()
    request = setup.request()

    await setup.recorder.record_taken(request, TAKEN_AT)
    [log] = setup.dose_logs.items
    assert log.source is DoseSource.DISPENSER
    assert log.status is DoseStatus.TAKEN
    assert log.scheduled_for == SLOT
    assert log.recorded_at == TAKEN_AT

    await setup.recorder.record_taken(request, TAKEN_AT)  # reintento: mismo client_event_id
    assert len(setup.dose_logs.items) == 1


async def test_recorder_tolerates_a_dose_already_confirmed_in_the_app() -> None:
    setup = make_setup()
    await setup.register_dose.execute(
        RegisterDoseCommand(
            patient_id=PatientId(setup.owner),
            prescription_id=setup.prescription.id,
            schedule_id=setup.schedule_id,
            client_event_id=ClientEventId(uuid4()),
            status=DoseStatus.TAKEN,
            scheduled_for=SLOT,
            recorded_at=TAKEN_AT,
        )
    )

    await setup.recorder.record_taken(setup.request(), TAKEN_AT)  # no lanza

    [log] = setup.dose_logs.items
    assert log.source is DoseSource.APP


async def test_recorder_wraps_other_domain_errors() -> None:
    setup = make_setup()
    wrong_slot = setup.request(scheduled_for=SLOT + timedelta(minutes=1))
    with pytest.raises(DoseRecordingFailedError):
        await setup.recorder.record_taken(wrong_slot, TAKEN_AT)
    assert setup.dose_logs.items == []