from uuid import UUID

from app.contexts.prescription.domain.entities import DoseLog, Prescription, Schedule
from app.contexts.prescription.domain.value_objects import (
    ClientEventId,
    Dosage,
    DoseLogId,
    DoseSource,
    DoseStatus,
    MedicationName,
    PatientId,
    PillColor,
    PrescriptionId,
    Presentation,
    ScheduleId,
    Weekday,
    parse_timezone,
)
from app.contexts.prescription.infrastructure.models import (
    DoseLogRow,
    PrescriptionRow,
    ScheduleRow,
)


def days_to_mask(days: frozenset[Weekday]) -> int:
    return sum(1 << int(day) for day in days)


def mask_to_days(mask: int) -> frozenset[Weekday]:
    return frozenset(Weekday(bit) for bit in range(7) if mask & (1 << bit))


def schedule_to_row(schedule: Schedule, prescription_id: UUID) -> ScheduleRow:
    return ScheduleRow(
        id=schedule.id,
        prescription_id=prescription_id,
        dose_time=schedule.dose_time,
        days_mask=days_to_mask(schedule.days),
    )


def schedule_to_domain(row: ScheduleRow) -> Schedule:
    return Schedule(
        id=ScheduleId(row.id), dose_time=row.dose_time, days=mask_to_days(row.days_mask)
    )


def prescription_to_row(prescription: Prescription) -> PrescriptionRow:
    return PrescriptionRow(
        id=prescription.id,
        patient_id=prescription.patient_id,
        medication_name=prescription.medication.value,
        pills_per_dose=prescription.dosage.pills,
        strength=prescription.dosage.strength,
        timezone=prescription.timezone.key,
        start_date=prescription.start_date,
        end_date=prescription.end_date,
        active=prescription.active,
        nickname=prescription.presentation.nickname,
        purpose=prescription.presentation.purpose,
        color=prescription.presentation.color.value if prescription.presentation.color else None,
        monitored_since=prescription.monitored_since,
        schedules=[schedule_to_row(s, prescription.id) for s in prescription.schedules],
    )


def prescription_to_domain(row: PrescriptionRow) -> Prescription:
    return Prescription(
        id=PrescriptionId(row.id),
        patient_id=PatientId(row.patient_id),
        medication=MedicationName(row.medication_name),
        dosage=Dosage(pills=row.pills_per_dose, strength=row.strength),
        timezone=parse_timezone(row.timezone),
        start_date=row.start_date,
        end_date=row.end_date,
        schedules=[schedule_to_domain(s) for s in row.schedules],
        active=row.active,
        monitored_since=row.monitored_since,
        presentation=Presentation(
            nickname=row.nickname,
            purpose=row.purpose,
            color=PillColor(row.color) if row.color else None,
        ),
    )


def apply_prescription(row: PrescriptionRow, prescription: Prescription) -> None:
    """Copia el estado del agregado a una fila existente, sincronizando los horarios."""
    row.patient_id = prescription.patient_id
    row.medication_name = prescription.medication.value
    row.pills_per_dose = prescription.dosage.pills
    row.strength = prescription.dosage.strength
    row.timezone = prescription.timezone.key
    row.start_date = prescription.start_date
    row.end_date = prescription.end_date
    row.active = prescription.active
    row.nickname = prescription.presentation.nickname
    row.purpose = prescription.presentation.purpose
    row.color = prescription.presentation.color.value if prescription.presentation.color else None
    row.monitored_since = prescription.monitored_since

    existing = {schedule.id: schedule for schedule in row.schedules}
    wanted = {schedule.id: schedule for schedule in prescription.schedules}
    for schedule_id, schedule_row in existing.items():
        if schedule_id not in wanted:
            row.schedules.remove(schedule_row)
    for schedule_id, schedule in wanted.items():
        if schedule_id in existing:
            existing[schedule_id].dose_time = schedule.dose_time
            existing[schedule_id].days_mask = days_to_mask(schedule.days)
        else:
            row.schedules.append(schedule_to_row(schedule, prescription.id))


def dose_log_to_row(dose_log: DoseLog) -> DoseLogRow:
    return DoseLogRow(
        id=dose_log.id,
        prescription_id=dose_log.prescription_id,
        schedule_id=dose_log.schedule_id,
        client_event_id=dose_log.client_event_id,
        status=dose_log.status.value,
        source=dose_log.source.value,
        scheduled_for=dose_log.scheduled_for,
        recorded_at=dose_log.recorded_at,
    )


def dose_log_to_domain(row: DoseLogRow) -> DoseLog:
    return DoseLog(
        id=DoseLogId(row.id),
        prescription_id=PrescriptionId(row.prescription_id),
        schedule_id=ScheduleId(row.schedule_id),
        client_event_id=ClientEventId(row.client_event_id),
        status=DoseStatus(row.status),
        scheduled_for=row.scheduled_for,
        recorded_at=row.recorded_at,
        source=DoseSource(row.source),
    )