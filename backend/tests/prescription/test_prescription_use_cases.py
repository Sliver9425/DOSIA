from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from typing import Any
from uuid import uuid4

import pytest

from app.contexts.prescription.application.prescriptions import (
    MAX_ACTIVE_PRESCRIPTIONS_PER_PATIENT,
    AddScheduleCommand,
    AddScheduleUseCase,
    CreatePrescriptionCommand,
    CreatePrescriptionUseCase,
    DeactivatePrescriptionUseCase,
    GetPrescriptionUseCase,
    ListPrescriptionsUseCase,
    RemoveScheduleCommand,
    RemoveScheduleUseCase,
    ScheduleInput,
    UpdatePrescriptionCommand,
    UpdatePrescriptionUseCase,
)
from app.contexts.prescription.domain.entities import Prescription, Schedule
from app.contexts.prescription.domain.exceptions import (
    BusinessRuleViolationError,
    InvalidValueError,
    PrescriptionNotFoundError,
    ScheduleConflictError,
)
from app.contexts.prescription.domain.value_objects import (
    EVERY_DAY,
    Dosage,
    MedicationName,
    PatientId,
    Weekday,
    parse_timezone,
)
from tests.prescription.in_memory import (
    FakeUnitOfWork,
    FixedClock,
    InMemoryPrescriptionRepository,
)

NOW = datetime(2026, 12, 5, 3, 0, tzinfo=UTC)  # 22:00 del 4 de diciembre en Guayaquil


@dataclass
class Ctx:
    repo: InMemoryPrescriptionRepository
    uow: FakeUnitOfWork
    create: CreatePrescriptionUseCase
    list_all: ListPrescriptionsUseCase
    get: GetPrescriptionUseCase
    update: UpdatePrescriptionUseCase
    deactivate: DeactivatePrescriptionUseCase
    add_schedule: AddScheduleUseCase
    remove_schedule: RemoveScheduleUseCase


def make_ctx(existing: list[Prescription] | None = None) -> Ctx:
    repo = InMemoryPrescriptionRepository(existing or [])
    uow = FakeUnitOfWork()
    return Ctx(
        repo=repo,
        uow=uow,
        create=CreatePrescriptionUseCase(repo, uow, FixedClock(NOW)),
        list_all=ListPrescriptionsUseCase(repo),
        get=GetPrescriptionUseCase(repo),
        update=UpdatePrescriptionUseCase(repo, uow),
        deactivate=DeactivatePrescriptionUseCase(repo, uow),
        remove_schedule=RemoveScheduleUseCase(repo, uow),
        add_schedule=AddScheduleUseCase(repo, uow, FixedClock(NOW)),
    )


def make_prescription(patient_id: PatientId, **overrides: Any) -> Prescription:
    params: dict[str, Any] = {
        "patient_id": patient_id,
        "medication": MedicationName("Losartán 50 mg"),
        "dosage": Dosage(pills=1, strength="50 mg"),
        "timezone": parse_timezone("America/Guayaquil"),
        "start_date": date(2026, 12, 1),
        "end_date": date(2026, 12, 31),
        "schedules": [Schedule.new(time(8, 0))],
    }
    params.update(overrides)
    return Prescription.create(**params)


def create_command(patient_id: PatientId, **overrides: Any) -> CreatePrescriptionCommand:
    params: dict[str, Any] = {
        "patient_id": patient_id,
        "medication_name": "Losartán 50 mg",
        "pills": 1,
        "timezone": "America/Guayaquil",
        "schedules": (ScheduleInput(time(8, 0), EVERY_DAY),),
    }
    params.update(overrides)
    return CreatePrescriptionCommand(**params)


async def test_create_commits_and_defaults_start_date_to_the_patients_local_day() -> None:
    patient = PatientId(uuid4())
    ctx = make_ctx()
    prescription = await ctx.create.execute(create_command(patient))
    assert prescription.start_date == date(2026, 12, 4)  # en UTC ya sería el día 5
    assert prescription.patient_id == patient
    assert ctx.uow.commits == 1
    assert await ctx.repo.get(prescription.id) == prescription


async def test_create_rejects_too_many_active_prescriptions() -> None:
    patient = PatientId(uuid4())
    existing = [make_prescription(patient) for _ in range(MAX_ACTIVE_PRESCRIPTIONS_PER_PATIENT)]
    ctx = make_ctx(existing)
    with pytest.raises(BusinessRuleViolationError):
        await ctx.create.execute(create_command(patient))
    assert ctx.uow.commits == 0


async def test_create_rejects_unknown_timezone() -> None:
    ctx = make_ctx()
    with pytest.raises(InvalidValueError):
        await ctx.create.execute(create_command(PatientId(uuid4()), timezone="Mars/Olympus"))


async def test_list_returns_only_own_prescriptions_and_filters_inactive() -> None:
    patient = PatientId(uuid4())
    active = make_prescription(patient)
    inactive = make_prescription(patient)
    inactive.deactivate()
    other = make_prescription(PatientId(uuid4()))
    ctx = make_ctx([active, inactive, other])
    assert await ctx.list_all.execute(patient) == [active]
    assert await ctx.list_all.execute(patient, active_only=False) == [active, inactive]


async def test_get_of_another_patients_prescription_is_not_found() -> None:
    prescription = make_prescription(PatientId(uuid4()))
    ctx = make_ctx([prescription])
    with pytest.raises(PrescriptionNotFoundError):
        await ctx.get.execute(PatientId(uuid4()), prescription.id)


async def test_update_applies_changes_and_can_clear_optional_fields() -> None:
    patient = PatientId(uuid4())
    prescription = make_prescription(patient)
    ctx = make_ctx([prescription])

    updated = await ctx.update.execute(
        UpdatePrescriptionCommand(
            patient_id=patient,
            prescription_id=prescription.id,
            medication_name="Enalapril 10 mg",
            pills=2,
        )
    )
    assert updated.medication.value == "Enalapril 10 mg"
    assert updated.dosage == Dosage(pills=2, strength="50 mg")  # strength no se tocó
    assert updated.end_date == date(2026, 12, 31)  # end_date no se tocó

    cleared = await ctx.update.execute(
        UpdatePrescriptionCommand(
            patient_id=patient,
            prescription_id=prescription.id,
            change_strength=True,
            strength=None,
            change_end_date=True,
            end_date=None,
        )
    )
    assert cleared.dosage == Dosage(pills=2, strength=None)
    assert cleared.end_date is None
    assert ctx.uow.commits == 2


async def test_mutations_on_another_patients_prescription_are_not_found() -> None:
    owner, intruder = PatientId(uuid4()), PatientId(uuid4())
    prescription = make_prescription(owner)
    ctx = make_ctx([prescription])
    attempts = (
        ctx.update.execute(
            UpdatePrescriptionCommand(patient_id=intruder, prescription_id=prescription.id, pills=2)
        ),
        ctx.deactivate.execute(intruder, prescription.id),
        ctx.add_schedule.execute(
            AddScheduleCommand(intruder, prescription.id, ScheduleInput(time(12, 0), EVERY_DAY))
        ),
        ctx.remove_schedule.execute(
            RemoveScheduleCommand(intruder, prescription.id, prescription.schedules[0].id)
        ),
    )
    for attempt in attempts:
        with pytest.raises(PrescriptionNotFoundError):
            await attempt
    assert ctx.uow.commits == 0


async def test_deactivate_commits_and_is_idempotent() -> None:
    patient = PatientId(uuid4())
    prescription = make_prescription(patient)
    ctx = make_ctx([prescription])
    await ctx.deactivate.execute(patient, prescription.id)
    again = await ctx.deactivate.execute(patient, prescription.id)
    assert again.active is False
    assert ctx.uow.commits == 2


async def test_add_schedule_commits_on_success_and_not_on_conflict() -> None:
    patient = PatientId(uuid4())
    prescription = make_prescription(patient)
    ctx = make_ctx([prescription])

    added = await ctx.add_schedule.execute(
        AddScheduleCommand(patient, prescription.id, ScheduleInput(time(12, 0), EVERY_DAY))
    )
    assert len(added.schedules) == 2
    assert added.monitored_since == NOW
    assert ctx.uow.commits == 1

    with pytest.raises(ScheduleConflictError):
        await ctx.add_schedule.execute(
            AddScheduleCommand(
                patient, prescription.id, ScheduleInput(time(8, 0), frozenset({Weekday.MONDAY}))
            )
        )
    assert ctx.uow.commits == 1


async def test_remove_last_schedule_is_rejected() -> None:
    patient = PatientId(uuid4())
    prescription = make_prescription(patient)
    ctx = make_ctx([prescription])
    with pytest.raises(BusinessRuleViolationError):
        await ctx.remove_schedule.execute(
            RemoveScheduleCommand(patient, prescription.id, prescription.schedules[0].id)
        )
    assert ctx.uow.commits == 0