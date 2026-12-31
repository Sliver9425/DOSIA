from dataclasses import dataclass
from datetime import date, time

from app.contexts.prescription.domain.entities import Prescription, Schedule
from app.contexts.prescription.domain.exceptions import (
    BusinessRuleViolationError,
    PrescriptionNotFoundError,
)
from app.contexts.prescription.domain.repositories import PrescriptionRepository
from app.contexts.prescription.domain.value_objects import (
    Dosage,
    MedicationName,
    PatientId,
    PillColor,
    PrescriptionId,
    Presentation,
    ScheduleId,
    Weekday,
    parse_timezone,
)
from app.core.clock import Clock
from app.core.unit_of_work import UnitOfWork

MAX_ACTIVE_PRESCRIPTIONS_PER_PATIENT = 50


@dataclass(frozen=True, slots=True)
class ScheduleInput:
    dose_time: time
    days: frozenset[Weekday]


@dataclass(frozen=True, slots=True)
class CreatePrescriptionCommand:
    patient_id: PatientId
    medication_name: str
    pills: int
    timezone: str
    schedules: tuple[ScheduleInput, ...]
    strength: str | None = None
    start_date: date | None = None  # por defecto, hoy en la zona del paciente
    end_date: date | None = None
    nickname: str | None = None
    purpose: str | None = None
    color: PillColor | None = None


@dataclass(frozen=True, slots=True)
class UpdatePrescriptionCommand:
    patient_id: PatientId
    prescription_id: PrescriptionId
    medication_name: str | None = None
    pills: int | None = None
    strength: str | None = None
    change_strength: bool = False  # True permite dejar strength en None
    end_date: date | None = None
    change_end_date: bool = False  # True permite dejar end_date en None
    nickname: str | None = None
    change_nickname: bool = False  # True permite dejar nickname en None
    purpose: str | None = None
    change_purpose: bool = False
    color: PillColor | None = None
    change_color: bool = False


@dataclass(frozen=True, slots=True)
class AddScheduleCommand:
    patient_id: PatientId
    prescription_id: PrescriptionId
    schedule: ScheduleInput


@dataclass(frozen=True, slots=True)
class RemoveScheduleCommand:
    patient_id: PatientId
    prescription_id: PrescriptionId
    schedule_id: ScheduleId


async def _load_owned(
    prescriptions: PrescriptionRepository,
    prescription_id: PrescriptionId,
    patient_id: PatientId,
    *,
    for_update: bool = False,
) -> Prescription:
    if for_update:
        prescription = await prescriptions.get_for_update(prescription_id)
    else:
        prescription = await prescriptions.get(prescription_id)
    # Receta ajena y receta inexistente son indistinguibles para el cliente
    if prescription is None or prescription.patient_id != patient_id:
        raise PrescriptionNotFoundError("Prescription not found")
    return prescription


class CreatePrescriptionUseCase:
    def __init__(self, prescriptions: PrescriptionRepository, uow: UnitOfWork, clock: Clock) -> None:
        self._prescriptions = prescriptions
        self._uow = uow
        self._clock = clock

    async def execute(self, command: CreatePrescriptionCommand) -> Prescription:
        active = await self._prescriptions.list_active_for_patient(command.patient_id)
        if len(active) >= MAX_ACTIVE_PRESCRIPTIONS_PER_PATIENT:
            raise BusinessRuleViolationError(
                f"A patient cannot have more than {MAX_ACTIVE_PRESCRIPTIONS_PER_PATIENT} "
                "active prescriptions"
            )
        zone = parse_timezone(command.timezone)
        prescription = Prescription.create(
            patient_id=command.patient_id,
            medication=MedicationName(command.medication_name),
            dosage=Dosage(pills=command.pills, strength=command.strength),
            timezone=zone,
            start_date=command.start_date or self._clock.now().astimezone(zone).date(),
            end_date=command.end_date,
            schedules=[Schedule.new(s.dose_time, s.days) for s in command.schedules],
            monitored_since=self._clock.now(),
            presentation=Presentation(
                nickname=command.nickname, purpose=command.purpose, color=command.color
            ),
        )
        await self._prescriptions.add(prescription)
        await self._uow.commit()
        return prescription


class ListPrescriptionsUseCase:
    def __init__(self, prescriptions: PrescriptionRepository) -> None:
        self._prescriptions = prescriptions

    async def execute(
        self, patient_id: PatientId, *, active_only: bool = True
    ) -> list[Prescription]:
        prescriptions = await self._prescriptions.list_for_patient(patient_id)
        return [p for p in prescriptions if p.active or not active_only]


class GetPrescriptionUseCase:
    def __init__(self, prescriptions: PrescriptionRepository) -> None:
        self._prescriptions = prescriptions

    async def execute(self, patient_id: PatientId, prescription_id: PrescriptionId) -> Prescription:
        return await _load_owned(self._prescriptions, prescription_id, patient_id)


class UpdatePrescriptionUseCase:
    def __init__(self, prescriptions: PrescriptionRepository, uow: UnitOfWork) -> None:
        self._prescriptions = prescriptions
        self._uow = uow

    async def execute(self, command: UpdatePrescriptionCommand) -> Prescription:
        prescription = await _load_owned(
            self._prescriptions, command.prescription_id, command.patient_id, for_update=True
        )
        if command.medication_name is not None:
            prescription.rename_medication(MedicationName(command.medication_name))
        if command.pills is not None or command.change_strength:
            prescription.change_dosage(
                Dosage(
                    pills=command.pills if command.pills is not None else prescription.dosage.pills,
                    strength=(
                        command.strength if command.change_strength else prescription.dosage.strength
                    ),
                )
            )
        if command.change_nickname or command.change_purpose or command.change_color:
            current = prescription.presentation
            prescription.change_presentation(
                Presentation(
                    nickname=command.nickname if command.change_nickname else current.nickname,
                    purpose=command.purpose if command.change_purpose else current.purpose,
                    color=command.color if command.change_color else current.color,
                )
            )
        if command.change_end_date:
            prescription.set_end_date(command.end_date)
        await self._prescriptions.save(prescription)
        await self._uow.commit()
        return prescription


class DeactivatePrescriptionUseCase:
    def __init__(self, prescriptions: PrescriptionRepository, uow: UnitOfWork) -> None:
        self._prescriptions = prescriptions
        self._uow = uow

    async def execute(self, patient_id: PatientId, prescription_id: PrescriptionId) -> Prescription:
        prescription = await _load_owned(
            self._prescriptions, prescription_id, patient_id, for_update=True
        )
        prescription.deactivate()
        await self._prescriptions.save(prescription)
        await self._uow.commit()
        return prescription


class AddScheduleUseCase:
    def __init__(self, prescriptions: PrescriptionRepository, uow: UnitOfWork, clock: Clock) -> None:
        self._prescriptions = prescriptions
        self._uow = uow
        self._clock = clock

    async def execute(self, command: AddScheduleCommand) -> Prescription:
        prescription = await _load_owned(
            self._prescriptions, command.prescription_id, command.patient_id, for_update=True
        )
        prescription.add_schedule(Schedule.new(command.schedule.dose_time, command.schedule.days))
        prescription.monitored_since = self._clock.now()
        await self._prescriptions.save(prescription)
        await self._uow.commit()
        return prescription


class RemoveScheduleUseCase:
    def __init__(self, prescriptions: PrescriptionRepository, uow: UnitOfWork) -> None:
        self._prescriptions = prescriptions
        self._uow = uow

    async def execute(self, command: RemoveScheduleCommand) -> Prescription:
        prescription = await _load_owned(
            self._prescriptions, command.prescription_id, command.patient_id, for_update=True
        )
        prescription.remove_schedule(command.schedule_id)
        await self._prescriptions.save(prescription)
        await self._uow.commit()
        return prescription