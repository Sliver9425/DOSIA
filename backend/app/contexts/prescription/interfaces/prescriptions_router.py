from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.contexts.prescription.application.prescriptions import (
    AddScheduleCommand,
    CreatePrescriptionCommand,
    RemoveScheduleCommand,
    ScheduleInput,
    UpdatePrescriptionCommand,
)
from app.contexts.prescription.domain.value_objects import PatientId, PrescriptionId, ScheduleId
from app.contexts.prescription.interfaces.dependencies import (
    PrescriptionUseCases,
    get_prescription_use_cases,
)
from app.contexts.prescription.interfaces.schemas import (
    CreatePrescriptionRequest,
    PrescriptionResponse,
    ScheduleRequest,
    UpdatePrescriptionRequest,
)
from app.core.schemas import ErrorResponse
from app.core.security import AuthenticatedUser, Role, require_roles

prescriptions_router = APIRouter(prefix="/prescriptions", tags=["prescriptions"])
patient_prescriptions_router = APIRouter(prefix="/patients", tags=["prescriptions"])

PatientUser = Annotated[AuthenticatedUser, Depends(require_roles(Role.PATIENT))]
UseCasesDep = Annotated[PrescriptionUseCases, Depends(get_prescription_use_cases)]

ERRORS = {
    404: {"model": ErrorResponse, "description": "prescription_not_found, schedule_not_found"},
    409: {
        "model": ErrorResponse,
        "description": "schedule_conflict, business_rule_violation",
    },
}


def ensure_own_patient(patient_id: UUID, user: AuthenticatedUser) -> None:
    if patient_id != user.user_id:
        raise HTTPException(status_code=403, detail="Cannot access another patient's data")


def to_schedule_input(schedule: ScheduleRequest) -> ScheduleInput:
    return ScheduleInput(dose_time=schedule.dose_time, days=frozenset(schedule.days))


@patient_prescriptions_router.post(
    "/{patient_id}/prescriptions",
    response_model=PrescriptionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear una receta",
    responses={409: ERRORS[409]},
)
async def create_prescription(
    patient_id: UUID, body: CreatePrescriptionRequest, user: PatientUser, use_cases: UseCasesDep
) -> PrescriptionResponse:
    ensure_own_patient(patient_id, user)
    prescription = await use_cases.create.execute(
        CreatePrescriptionCommand(
            patient_id=PatientId(patient_id),
            medication_name=body.medication_name,
            pills=body.pills,
            strength=body.strength,
            timezone=body.timezone,
            start_date=body.start_date,
            end_date=body.end_date,
            schedules=tuple(to_schedule_input(s) for s in body.schedules),
        )
    )
    return PrescriptionResponse.from_domain(prescription)


@patient_prescriptions_router.get(
    "/{patient_id}/prescriptions",
    response_model=list[PrescriptionResponse],
    summary="Listar las recetas del paciente",
)
async def list_prescriptions(
    patient_id: UUID, user: PatientUser, use_cases: UseCasesDep, active_only: bool = True
) -> list[PrescriptionResponse]:
    ensure_own_patient(patient_id, user)
    prescriptions = await use_cases.list_all.execute(
        PatientId(patient_id), active_only=active_only
    )
    return [PrescriptionResponse.from_domain(p) for p in prescriptions]


@prescriptions_router.get(
    "/{prescription_id}",
    response_model=PrescriptionResponse,
    summary="Ver una receta",
    responses={404: ERRORS[404]},
)
async def get_prescription(
    prescription_id: UUID, user: PatientUser, use_cases: UseCasesDep
) -> PrescriptionResponse:
    prescription = await use_cases.get.execute(
        PatientId(user.user_id), PrescriptionId(prescription_id)
    )
    return PrescriptionResponse.from_domain(prescription)


@prescriptions_router.patch(
    "/{prescription_id}",
    response_model=PrescriptionResponse,
    summary="Editar una receta",
    responses={404: ERRORS[404]},
)
async def update_prescription(
    prescription_id: UUID,
    body: UpdatePrescriptionRequest,
    user: PatientUser,
    use_cases: UseCasesDep,
) -> PrescriptionResponse:
    sent = body.model_fields_set
    prescription = await use_cases.update.execute(
        UpdatePrescriptionCommand(
            patient_id=PatientId(user.user_id),
            prescription_id=PrescriptionId(prescription_id),
            medication_name=body.medication_name,
            pills=body.pills,
            strength=body.strength,
            change_strength="strength" in sent,
            end_date=body.end_date,
            change_end_date="end_date" in sent,
        )
    )
    return PrescriptionResponse.from_domain(prescription)


@prescriptions_router.post(
    "/{prescription_id}/deactivate",
    response_model=PrescriptionResponse,
    summary="Desactivar una receta (idempotente)",
    responses={404: ERRORS[404]},
)
async def deactivate_prescription(
    prescription_id: UUID, user: PatientUser, use_cases: UseCasesDep
) -> PrescriptionResponse:
    prescription = await use_cases.deactivate.execute(
        PatientId(user.user_id), PrescriptionId(prescription_id)
    )
    return PrescriptionResponse.from_domain(prescription)


@prescriptions_router.post(
    "/{prescription_id}/schedules",
    response_model=PrescriptionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Añadir un horario a la receta",
    responses=ERRORS,
)
async def add_schedule(
    prescription_id: UUID, body: ScheduleRequest, user: PatientUser, use_cases: UseCasesDep
) -> PrescriptionResponse:
    prescription = await use_cases.add_schedule.execute(
        AddScheduleCommand(
            patient_id=PatientId(user.user_id),
            prescription_id=PrescriptionId(prescription_id),
            schedule=to_schedule_input(body),
        )
    )
    return PrescriptionResponse.from_domain(prescription)


@prescriptions_router.delete(
    "/{prescription_id}/schedules/{schedule_id}",
    response_model=PrescriptionResponse,
    summary="Quitar un horario de la receta",
    responses=ERRORS,
)
async def remove_schedule(
    prescription_id: UUID, schedule_id: UUID, user: PatientUser, use_cases: UseCasesDep
) -> PrescriptionResponse:
    prescription = await use_cases.remove_schedule.execute(
        RemoveScheduleCommand(
            patient_id=PatientId(user.user_id),
            prescription_id=PrescriptionId(prescription_id),
            schedule_id=ScheduleId(schedule_id),
        )
    )
    return PrescriptionResponse.from_domain(prescription)